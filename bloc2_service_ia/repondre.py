"""Bloc 2 — Répondre à une question à partir des réponses déjà publiées par les ministres.

Lancement :  uv run --env-file .env python -m bloc2_service_ia.repondre "ma question"

Le Sénat a déjà posé des dizaines de milliers de questions écrites au
Gouvernement, et les ministres y ont répondu. Cette commande s'en sert pour
répondre à une question tapée par une personne, en trois temps :
1. chercher dans la base de ParlIA les questions écrites les plus proches,
   parmi celles qui ont reçu une réponse (recherche en texte intégral de
   PostgreSQL) ;
2. si aucune n'est assez proche, dire qu'on ne sait pas, sans appeler Mistral ;
3. sinon, envoyer à Mistral la question et des extraits de ces questions et de
   leurs réponses, avec une consigne qui lui demande de répondre seulement à
   partir d'eux et de citer la référence de chaque question utilisée.

La commande affiche la réponse, puis la liste des sources, pour que la personne
puisse vérifier chaque phrase. Une question, une réponse : rien n'est gardé
d'une question à l'autre.

Ce qui part chez Mistral : la question tapée, et pour chaque source le titre,
le début du texte de la question sans le nom de son auteur, et le début de la
réponse du ministre. Le journal ne garde ni la question tapée ni la réponse.
"""

import logging
import os
import sys
from dataclasses import dataclass
from datetime import date

import psycopg

from bloc2_service_ia import configuration
from bloc2_service_ia.client_mistral import ErreurServiceIA, demander_un_texte, preparer_le_message
from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("repondre")

# La recherche des questions proches, en SQL écrit à la main.
#
# La colonne question.recherche (schema.sql) range les mots de chaque question
# sous leur forme racine (« apiculteurs » devient « apiculteur ») : le titre
# avec le poids A, le texte avec le poids D. Un mot du titre compte donc dix
# fois plus qu'un mot du texte, car le titre résume la question.
#
# question_tapee est un tableau d'une ligne, calculé une fois au début (WITH) :
# les mots de la question tapée.
#
# plainto_tsquery découpe la question tapée de la même façon, en enlevant les
# mots vides de la liste « french » (« de », « la »), mais relie les
# mots par « et » (&) : une question devrait alors contenir tous les mots, et on
# ne trouverait presque jamais rien. On remplace donc « et » par « ou » (|) :
# une question qui partage au moins un mot est candidate.
#
# ts_rank classe les candidates : plus elles partagent de mots, surtout dans le
# titre, plus le score monte. L'option 1 divise le score par 1 + le logarithme
# de la longueur du texte, pour qu'un long texte ne gagne pas seulement parce
# qu'il contient beaucoup de mots.
#
# La jointure avec reponse garde les questions qui ont reçu une réponse.
REQUETE_QUESTIONS_PROCHES = """
    WITH question_tapee AS (
        SELECT replace(plainto_tsquery('french', %(question)s)::text, ' & ', ' | ')::tsquery
               AS mots
    )
    SELECT question.reference, question.titre, question.date_publication, question.url,
           question.texte, reponse.date_publication, reponse.texte,
           ts_rank(question.recherche, question_tapee.mots, 1) AS score
    FROM question
    JOIN reponse ON reponse.reference = question.reference
    CROSS JOIN question_tapee
    WHERE question.recherche @@ question_tapee.mots
    ORDER BY score DESC, question.reference
    LIMIT %(nombre)s
"""

# Ce que la commande affiche quand aucune question n'est assez proche.
REPONSE_SANS_SOURCE = (
    "Je ne sais pas : aucune question écrite du Sénat ayant reçu une réponse "
    "n'est assez proche de la vôtre."
)


class QuestionVide(ValueError):
    """La question tapée est vide, ou faite seulement d'espaces."""


@dataclass
class Source:
    """Une question écrite proche, avec la réponse du ministre."""

    reference: str
    titre: str
    date_question: date | None
    url: str | None  # l'adresse de la page du Sénat, connue pour l'année du fichier CSV
    texte_question: str | None
    date_reponse: date | None
    texte_reponse: str
    score: float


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


def chercher_les_questions_proches(
    question: str,
    nombre: int = configuration.NOMBRE_DE_SOURCES,
    seuil: float = configuration.SEUIL_DE_PROXIMITE,
) -> list[Source]:
    """Les questions répondues les plus proches, de la plus proche à la moins proche.

    Une question dont le score est sous le seuil n'est pas gardée : elle partage
    seulement des mots courants avec la question tapée.
    """
    with connexion() as conn:
        lignes = conn.execute(
            REQUETE_QUESTIONS_PROCHES, {"question": question, "nombre": nombre}
        ).fetchall()
    sources = [Source(*ligne) for ligne in lignes]
    return [source for source in sources if source.score >= seuil]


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

    Sans question assez proche, rend REPONSE_SANS_SOURCE sans appeler le service.
    Lève QuestionVide pour une question vide, et ErreurServiceIA si le service
    ne répond pas ou rend un texte vide.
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
