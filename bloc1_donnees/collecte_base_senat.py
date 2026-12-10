"""Bloc 1 — La troisième source : la base complète du Sénat (PostgreSQL).

Lancement :  uv run --env-file .env python -m bloc1_donnees.collecte_base_senat

Le Sénat publie toute sa base des questions sous la forme d'un dump
PostgreSQL : la copie complète de la base, écrite dans un fichier. Restauré
dans une base à part, « senat_source », il apporte ce que
le fichier CSV n'a pas : le texte complet de chaque question, le texte de la
réponse du ministre, et les années depuis 2017. Le modèle apprend alors sur le titre et le texte, avec seize fois
plus d'exemples.

Trois étapes :
1. se connecter aux deux bases : la base du Sénat (variable SENAT_SOURCE_URL),
   qu'on lit seulement, et la base de ParlIA (DATABASE_URL), où l'on range ;
2. lire les questions écrites depuis 2017, avec la requête écrite dans
   requete_base_senat.sql, par lots de 5 000 ;
3. nettoyer et ranger chaque lot avec les fonctions de collecte.py, les mêmes
   que pour le fichier CSV : une seule règle de nettoyage pour les deux sources.

Pourquoi des lots : la requête rend plus de 50 000 questions avec leur texte.
Un curseur nommé laisse le résultat dans PostgreSQL et n'en rapporte qu'un
lot à la fois : la mémoire reste petite, quelle que soit la taille de la base.
"""

import logging
import os
import sys
from pathlib import Path

import pandas as pd
import psycopg

from bloc1_donnees.collecte import charger, nettoyer_les_lignes
from commun.journal import configurer_le_journal

log = logging.getLogger("collecte_base_senat")

FICHIER_REQUETE = Path(__file__).parent / "requete_base_senat.sql"
TAILLE_DU_LOT = 5000
# Les colonnes rendues par la requête, dans l'ordre du SELECT.
COLONNES = [
    "reference",
    "titre",
    "texte",
    "nature",
    "date_publication",
    "ministere_depot",
    "ministere_reponse",
    "reference_rappelee",
    "texte_reponse",
    "date_reponse",
]


def lire_la_requete() -> str:
    """Lit la requête SQL dans son fichier, où chaque choix est expliqué."""
    return FICHIER_REQUETE.read_text(encoding="utf-8")


def collecter(url_source: str) -> int:
    """Lit la base du Sénat lot par lot, et range chaque lot. Rend le nombre de questions."""
    total = 0
    with psycopg.connect(url_source) as source:
        # Lecture seule : PostgreSQL refuse toute écriture dans la base du Sénat.
        source.read_only = True
        # Un curseur qui a un nom est tenu par PostgreSQL : seul le lot demandé voyage.
        with source.cursor(name="questions_depuis_2017") as curseur:
            curseur.execute(lire_la_requete())
            while lot := curseur.fetchmany(TAILLE_DU_LOT):
                tableau = nettoyer_les_lignes(pd.DataFrame(lot, columns=COLONNES))
                total += charger(tableau)
                log.info("%s questions rangées", total)
    return total


def main() -> None:
    """Lance la collecte, et écrit un journal de ce qui s'est passé."""
    configurer_le_journal()
    for variable in ["SENAT_SOURCE_URL", "DATABASE_URL"]:
        if not os.environ.get(variable):
            log.error("La variable %s manque : voir le README, « Créer le fichier .env »", variable)
            sys.exit(1)
    try:
        total = collecter(os.environ["SENAT_SOURCE_URL"])
    except psycopg.OperationalError as erreur:
        # La base ne répond pas, ou le mot de passe est faux.
        # Le type seul : le message peut contenir un morceau de l'adresse, donc du mot de passe.
        log.error(
            "Connexion impossible (%s) : vérifier SENAT_SOURCE_URL et DATABASE_URL",
            type(erreur).__name__,
        )
        sys.exit(1)
    except psycopg.errors.UndefinedTable as erreur:
        # Côté Sénat : le dump n'est pas restauré. Côté ParlIA : schema.sql n'a pas tourné.
        log.error("Une table manque (%s) : dump restauré ? schema.sql joué ?", erreur)
        sys.exit(1)
    log.info("Terminé : %s questions de la base du Sénat rangées dans ParlIA", total)


if __name__ == "__main__":
    main()
