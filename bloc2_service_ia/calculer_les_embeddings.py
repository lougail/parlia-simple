"""Bloc 2 — Calculer une fois le vecteur (embedding) de chaque question qui a une réponse.

Lancement :  uv run --env-file .env python -m bloc2_service_ia.calculer_les_embeddings
Pour un premier passage court :  ... calculer_les_embeddings --nombre 100

La commande repondre.py cherche les questions proches par le sens. Pour cela,
chaque question qui a reçu une réponse a besoin de son vecteur : 1 024 nombres
calculés par Mistral à partir de son titre et du début de son texte. On les
calcule une fois, et on les range dans la table embedding_question.

La commande prend les questions répondues qui n'ont pas encore de vecteur pour
le modèle d'aujourd'hui, les envoie à Mistral par lots de 16, et range chaque
lot aussitôt. Si elle s'arrête en route (réseau coupé, trop de requêtes), les
lots déjà rangés restent : la relancer continue là où elle s'est arrêtée.
La collecte du vendredi la lance en dernier (planification/collecte.sh) : elle
ne calcule alors que les questions nouvellement répondues.

Ce qui part chez Mistral : le titre et le début du texte de chaque question,
sans la formule d'ouverture ni le nom de l'auteur, comme pour les périmètres.
"""

import argparse
import logging
import os
import sys

import numpy as np
import psycopg

from bloc2_service_ia import configuration
from bloc2_service_ia.client_mistral import (
    ErreurServiceIA,
    demander_des_vecteurs,
    preparer_le_message,
)
from bloc2_service_ia.repondre import tronquer
from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("calculer_les_embeddings")

# Les questions qui ont une réponse, et pas encore de vecteur pour ce modèle.
# LIMIT NULL veut dire « sans limite » : c'est le cas sans --nombre.
REQUETE_A_CALCULER = """
    SELECT question.reference, question.titre, question.texte
    FROM question
    JOIN reponse ON reponse.reference = question.reference
    LEFT JOIN embedding_question
           ON embedding_question.reference = question.reference
          AND embedding_question.modele = %(modele)s
    WHERE embedding_question.reference IS NULL
    ORDER BY question.reference
    LIMIT %(nombre)s
"""

# Une question déjà là (un vecteur d'un ancien modèle) prend le nouveau vecteur.
REQUETE_RANGER = """
    INSERT INTO embedding_question (reference, modele, vecteur)
    VALUES (%s, %s, %s)
    ON CONFLICT (reference) DO UPDATE
    SET modele = EXCLUDED.modele, vecteur = EXCLUDED.vecteur
"""


def lire_les_questions_a_calculer(nombre: int | None) -> list[tuple[str, str, str | None]]:
    """Référence, titre et texte des questions répondues sans vecteur, au plus « nombre »."""
    with connexion() as conn:
        return conn.execute(
            REQUETE_A_CALCULER, {"modele": configuration.MODELE_D_EMBEDDINGS, "nombre": nombre}
        ).fetchall()


def texte_pour_le_vecteur(titre: str, texte: str | None) -> str:
    """Le texte envoyé pour une question : titre et texte sans l'auteur, coupés à une longueur fixe."""
    return tronquer(
        preparer_le_message(titre, texte), configuration.LONGUEUR_MAX_DU_TEXTE_POUR_LE_VECTEUR
    )


def ranger_les_vecteurs(references: list[str], vecteurs: np.ndarray) -> None:
    """Range chaque vecteur en octets (float32), avec le nom du modèle."""
    with connexion() as conn:
        for reference, vecteur in zip(references, vecteurs, strict=True):
            conn.execute(
                REQUETE_RANGER,
                (
                    reference,
                    configuration.MODELE_D_EMBEDDINGS,
                    vecteur.astype(np.float32).tobytes(),
                ),
            )


def calculer(nombre: int | None = None) -> int:
    """Calcule et range les vecteurs manquants, lot par lot. Rend le nombre de vecteurs rangés."""
    questions = lire_les_questions_a_calculer(nombre)
    log.info("%s question(s) sans vecteur", len(questions))
    ranges = 0
    for debut in range(0, len(questions), configuration.TAILLE_D_UN_LOT):
        lot = questions[debut : debut + configuration.TAILLE_D_UN_LOT]
        textes = [texte_pour_le_vecteur(titre, texte) for _, titre, texte in lot]
        vecteurs = demander_des_vecteurs(textes, "calculer_les_embeddings")
        ranger_les_vecteurs([reference for reference, _, _ in lot], vecteurs)
        ranges += len(lot)
        log.info("%s vecteurs rangés sur %s", ranges, len(questions))
    return ranges


def main() -> None:
    """Lance le calcul ; en cas d'échec, dit combien de vecteurs sont rangés et comment reprendre."""
    configurer_le_journal()
    lecteur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    lecteur.add_argument("--nombre", type=int, default=None, help="au plus ce nombre de questions")
    arguments = lecteur.parse_args()
    if arguments.nombre is not None and arguments.nombre < 1:
        lecteur.error("--nombre doit être au moins 1")
    if not os.environ.get("DATABASE_URL"):
        log.error("La variable DATABASE_URL manque : voir le README, « Créer le fichier .env »")
        sys.exit(1)
    try:
        total = calculer(arguments.nombre)
    except ErreurServiceIA as erreur:
        log.error("%s. Les lots déjà rangés restent : relancer la commande pour continuer.", erreur)
        sys.exit(1)
    except psycopg.Error as erreur:
        # Le type seul : le message peut contenir un morceau de l'adresse, donc du mot de passe.
        log.error("Erreur de la base (%s) : vérifier DATABASE_URL", type(erreur).__name__)
        sys.exit(1)
    log.info("Terminé : %s vecteurs rangés", total)


if __name__ == "__main__":
    main()
