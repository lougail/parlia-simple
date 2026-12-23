"""Bloc 2 — Répondre à une question à partir des réponses déjà publiées par les ministres.

Lancement :  uv run --env-file .env python -m bloc2_service_ia.repondre "ma question"

Le Sénat a déjà posé des dizaines de milliers de questions écrites au
Gouvernement, et les ministres y ont répondu. Cette commande s'en sert pour
répondre à une question tapée par une personne, en trois temps :
1. chercher dans la base de ParlIA les questions écrites les plus proches,
   parmi celles qui ont reçu une réponse : celles dont le vecteur (embedding)
   ressemble le plus à celui de la question tapée, c'est-à-dire par le sens ;
2. si aucune n'est assez proche, dire qu'on ne sait pas, sans demander de
   réponse à Mistral (la question tapée lui est déjà partie pour son vecteur) ;
3. sinon, envoyer à Mistral la question et des extraits de ces questions et de
   leurs réponses, avec une consigne qui lui demande de répondre seulement à
   partir d'eux et de citer la référence de chaque question utilisée.

La commande affiche la réponse, puis la liste des sources, pour que la personne
puisse vérifier chaque phrase. Une question, une réponse : rien n'est gardé
d'une question à l'autre.

Ce qui part chez Mistral : la question tapée, deux fois (pour son vecteur,
puis avec les extraits), et pour chaque source le titre,
le début du texte de la question sans le nom de son auteur, et le début de la
réponse du ministre. Le journal ne garde ni la question tapée ni la réponse.
"""

import logging
import os
import re
import sys
from dataclasses import dataclass
from datetime import date

import numpy as np
import psycopg

from bloc2_service_ia import configuration
from bloc2_service_ia.client_mistral import (
    ErreurServiceIA,
    demander_des_vecteurs,
    demander_un_texte,
    preparer_le_message,
)
from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("repondre")

# Les vecteurs de toutes les questions répondues, calculés par
# calculer_les_embeddings.py avec le modèle d'aujourd'hui.
REQUETE_LIRE_LES_VECTEURS = """
    SELECT reference, vecteur FROM embedding_question
    WHERE modele = %s AND length(vecteur) = 4096  -- 1 024 nombres de 4 octets
    ORDER BY reference
"""

# Les questions choisies, avec leur réponse.
REQUETE_LIRE_LES_SOURCES = """
    SELECT question.reference, question.titre, question.date_publication, question.url,
           question.texte, reponse.date_publication, reponse.texte
    FROM question
    JOIN reponse ON reponse.reference = question.reference
    WHERE question.reference = ANY(%s)
"""

# Ce que la commande affiche quand aucune question n'est assez proche.
REPONSE_SANS_SOURCE = (
    "Je ne sais pas : aucune question écrite du Sénat ayant reçu une réponse "
    "n'est assez proche de la vôtre."
)


class QuestionVide(ValueError):
    """La question tapée est vide, ou faite seulement d'espaces."""


class AucunVecteur(Exception):
    """La base n'a encore aucun vecteur : calculer_les_embeddings n'a pas tourné."""


@dataclass
class Source:
    """Une question écrite proche, avec la réponse du ministre."""

    reference: str
    titre: str
    date_question: date | None
    url: str | None  # l'adresse de la page du Sénat, rendue par adresse_au_senat
    texte_question: str | None
    date_reponse: date | None
    texte_reponse: str
    score: float  # la similarité avec la question tapée, de -1 à 1


@dataclass
class Resultat:
    """Ce que la commande rend : le texte de la réponse, et les sources envoyées au service."""

    texte: str
    sources: list[Source]


def tronquer(texte: str | None, longueur: int) -> str:
    """Coupe le texte à la longueur donnée, et le marque d'un « … » s'il a été coupé."""
    texte = (texte or "").strip()
    if len(texte) <= longueur:
        return texte
    return texte[:longueur].rstrip() + " …"


def adresse_au_senat(reference: str, url_de_la_base: str | None) -> str | None:
    """L'adresse de la page d'une question sur le site du Sénat.

    La base ne connaît l'adresse que des questions du fichier CSV, celles de l'année
    en cours : on la garde si c'est une adresse web. Sinon, l'adresse se déduit de la
    référence : SEQ190309589 est de 2019, et sa page est dans le dossier 2019 du site.
    Une référence d'une autre forme rend None, plutôt qu'une adresse inventée.
    """
    if url_de_la_base and url_de_la_base.startswith(("https://", "http://")):
        return url_de_la_base
    if not re.fullmatch(r"SEQ[0-9]{9}", reference):
        return None
    annee = f"20{reference[3:5]}"
    return f"https://www.senat.fr/questions/base/{annee}/q{reference}.html"


def lire_les_vecteurs() -> tuple[list[str], np.ndarray]:
    """Les références et les vecteurs de la base, dans un tableau numpy d'une ligne par question.

    Les octets de toutes les questions sont mis bout à bout, puis np.frombuffer
    les relit comme des nombres float32, rangés par lignes de DIMENSION nombres.
    """
    with connexion() as conn:
        lignes = conn.execute(
            REQUETE_LIRE_LES_VECTEURS, (configuration.MODELE_D_EMBEDDINGS,)
        ).fetchall()
    references = [reference for reference, _ in lignes]
    octets = b"".join(bytes(vecteur) for _, vecteur in lignes)
    vecteurs = np.frombuffer(octets, dtype=np.float32).reshape(-1, configuration.DIMENSION)
    return references, vecteurs


def lire_les_sources(similarites: dict[str, float]) -> list[Source]:
    """Les questions choisies et leurs réponses, de la plus proche à la moins proche."""
    with connexion() as conn:
        lignes = conn.execute(REQUETE_LIRE_LES_SOURCES, (list(similarites),)).fetchall()
    sources = [
        Source(
            reference,
            titre,
            date_q,
            adresse_au_senat(reference, url),
            texte_q,
            date_r,
            texte_r,
            similarites[reference],
        )
        for reference, titre, date_q, url, texte_q, date_r, texte_r in lignes
    ]
    return sorted(sources, key=lambda source: source.score, reverse=True)


def chercher_les_questions_proches(
    question: str,
    nombre: int = configuration.NOMBRE_DE_SOURCES,
    seuil: float = configuration.SEUIL_DE_PROXIMITE,
) -> list[Source]:
    """Les questions répondues les plus proches par le sens, de la plus proche à la moins proche.

    1. lire les vecteurs de la base (sans vecteur : AucunVecteur, et Mistral
       n'est pas appelé) ;
    2. demander à Mistral le vecteur de la question tapée ;
    3. multiplier : vecteurs @ vecteur_de_la_question donne, d'un coup, la
       similarité de chaque question avec la question tapée ;
    4. garder les « nombre » plus grandes, au-dessus du seuil.
    """
    references, vecteurs = lire_les_vecteurs()
    if not references:
        raise AucunVecteur(
            "Aucune question n'a encore de vecteur : lancer d'abord "
            "python -m bloc2_service_ia.calculer_les_embeddings"
        )
    vecteur_de_la_question = demander_des_vecteurs([question], "repondre")[0]
    similarites = vecteurs @ vecteur_de_la_question
    # argsort range les indices de la plus petite à la plus grande valeur : le signe moins
    # inverse l'ordre, et on garde les « nombre » premiers.
    meilleures = np.argsort(-similarites)[:nombre]
    gardees = {references[i]: float(similarites[i]) for i in meilleures if similarites[i] >= seuil}
    for reference, similarite in gardees.items():
        log.info("Source %s : similarité %.3f", reference, similarite)
    if not gardees:
        return []
    return lire_les_sources(gardees)


def preparer_les_extraits(question: str, sources: list[Source]) -> str:
    """Le message envoyé au service : la question, puis un extrait de chaque source.

    Le texte de chaque question passe par preparer_le_message (client_mistral.py),
    qui retire la formule d'ouverture et le nom de son auteur, puis chaque
    extrait est coupé à LONGUEUR_MAX_D_UN_EXTRAIT caractères.
    """
    longueur = configuration.LONGUEUR_MAX_D_UN_EXTRAIT
    morceaux = [f"Question : {question}", "", "Extraits :"]
    for source in sources:
        morceaux += [
            "",
            f"[{source.reference}] question publiée le {source.date_question or 'date inconnue'}",
            tronquer(preparer_le_message(source.titre, source.texte_question), longueur),
            f"Réponse du ministre, publiée le {source.date_reponse or 'date inconnue'} :",
            tronquer(source.texte_reponse, longueur) or "(pas de texte)",
        ]
    return "\n".join(morceaux)


def repondre(question: str) -> Resultat:
    """Cherche les questions proches, puis demande au service une réponse tirée d'elles.

    Sans question assez proche, rend REPONSE_SANS_SOURCE sans demander de réponse au service.
    Lève QuestionVide pour une question vide, AucunVecteur si les vecteurs ne
    sont pas encore calculés, et ErreurServiceIA si le service ne répond pas ou
    rend un texte vide.
    """
    question = tronquer(question, configuration.LONGUEUR_MAX_DE_LA_QUESTION)
    if not question:
        raise QuestionVide("La question est vide")
    sources = chercher_les_questions_proches(question)
    log.info("%s question(s) proche(s) trouvée(s)", len(sources))
    if not sources:
        return Resultat(REPONSE_SANS_SOURCE, [])
    reponse = demander_un_texte(
        configuration.lire_la_consigne(configuration.FICHIER_CONSIGNE_REPONSE),
        preparer_les_extraits(question, sources),
        configuration.VERSION_CONSIGNE_REPONSE,
    )
    if reponse.statut == "vide":
        raise ErreurServiceIA("Service d'IA : la réponse est vide")
    return Resultat(reponse.brut, sources)


def mettre_en_forme(resultat: Resultat) -> str:
    """Le texte affiché : la réponse, puis une ligne par source, avec ses deux dates."""
    lignes = [resultat.texte]
    if resultat.sources:
        lignes += ["", "Sources :"]
    for source in resultat.sources:
        ligne = (
            f"- {source.reference} · {source.titre}"
            f" · question du {source.date_question or 'date inconnue'}"
            f", réponse du {source.date_reponse or 'date inconnue'}"
        )
        if source.url:
            ligne += f" · {source.url}"
        lignes.append(ligne)
    return "\n".join(lignes)


def main() -> None:
    """Lit la question sur la ligne de commande, affiche la réponse et ses sources."""
    configurer_le_journal()
    if not os.environ.get("DATABASE_URL"):
        log.error("La variable DATABASE_URL manque : voir le README, « Créer le fichier .env »")
        sys.exit(1)
    try:
        resultat = repondre(" ".join(sys.argv[1:]))
    except QuestionVide:
        log.error('Il manque la question : python -m bloc2_service_ia.repondre "ma question"')
        sys.exit(1)
    except AucunVecteur as erreur:
        log.error("%s", erreur)
        sys.exit(1)
    except psycopg.Error as erreur:
        # Le type seul : le message peut contenir un morceau de l'adresse, donc du mot de passe.
        log.error("Erreur de la base (%s) : vérifier DATABASE_URL", type(erreur).__name__)
        sys.exit(1)
    except ErreurServiceIA as erreur:
        log.error("%s", erreur)
        sys.exit(1)
    print(mettre_en_forme(resultat))  # la réponse, pour la personne au terminal, pas un journal


if __name__ == "__main__":
    main()
