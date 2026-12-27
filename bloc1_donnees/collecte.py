"""Bloc 1 — La collecte : du site du Sénat jusqu'à la base PostgreSQL.

Lancement :  uv run --env-file .env python -m bloc1_donnees.collecte

Quatre étapes, dans l'ordre :
1. demander à l'API de data.gouv.fr l'adresse du fichier des questions ;
2. télécharger ce fichier CSV sur le site du Sénat ;
3. le nettoyer avec pandas ;
4. ranger les questions dans PostgreSQL.

Deux sources de nature différente : une API REST (data.gouv.fr) et un
fichier de données (le CSV du Sénat). La troisième source, la base complète
du Sénat, a son propre script (collecte_base_senat.py) : il réutilise le
nettoyage et le rangement écrits ici. Le script peut se relancer sans
risque : une question déjà en base est mise à jour, jamais copiée deux fois.
"""

import io
import logging
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import psycopg
import requests

from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("collecte")

URL_API_DATAGOUV = "https://www.data.gouv.fr/api/1/datasets/questions-du-senat/"
NOM_DU_FICHIER = "questions-depuis-un-an.csv"
FICHIER_PERIMETRES = Path(__file__).parent / "perimetres.csv"

# Les colonnes lues, et leur nouveau nom. Le nom et le prénom du sénateur
# ne sont pas gardés : le projet n'en a pas besoin (RGPD, minimisation).
COLONNES = {
    "Référence": "reference",
    "Titre": "titre",
    "Nature": "nature",
    "Date de publication JO": "date_publication",
    "Ministère de dépôt": "ministere_depot",
    "Ministère de réponse": "ministere_reponse",
    "URL Question": "url",
    # Remplie seulement pour une question de rappel : elle sert à l'écarter (nettoyer_les_lignes).
    "Référence de la question rappelée": "reference_rappelee",
}


def trouver_url_du_fichier(nom_du_fichier: str) -> str:
    """Étape 1 : l'API de data.gouv.fr donne la liste des fichiers du jeu de données.

    La mise à jour de la base complète s'en sert aussi, pour son archive.
    """
    reponse = requests.get(URL_API_DATAGOUV, timeout=30)
    reponse.raise_for_status()
    for ressource in reponse.json()["resources"]:
        if ressource["url"].endswith(nom_du_fichier):
            return ressource["url"]
    raise ValueError(f"Le fichier {nom_du_fichier} n'est plus dans le jeu de données")


def telecharger(url: str) -> pd.DataFrame:
    """Étape 2 : télécharger le CSV et le lire dans un tableau pandas.

    Deux pièges : le Sénat écrit ses fichiers en Windows-1252 (pas en UTF-8),
    et sépare les colonnes par des points-virgules.
    """
    reponse = requests.get(url, timeout=60)
    reponse.raise_for_status()
    texte = reponse.content.decode("cp1252")
    return pd.read_csv(io.StringIO(texte), sep=";", dtype=str)


def nettoyer(tableau: pd.DataFrame) -> pd.DataFrame:
    """Étape 3 : garder les colonnes utiles, leur donner leur nom, puis nettoyer les lignes."""
    return nettoyer_les_lignes(tableau[list(COLONNES)].rename(columns=COLONNES))


def nettoyer_les_lignes(tableau: pd.DataFrame) -> pd.DataFrame:
    """Les règles de nettoyage, les mêmes pour le fichier CSV et pour la base du Sénat.

    - enlever les espaces en trop au début et à la fin des textes : la base du
      Sénat écrit parfois « Intérieur » avec une espace à la fin, ce qui en
      ferait un autre ministère ;
    - une case vide ou faite seulement d'espaces devient None (NULL en base) ;
    - une ligne sans référence ou sans titre part : rien à ranger ni à apprendre ;
    - une question de rappel part : un sénateur relance une question restée
      sans réponse, avec le même titre et un texte qui renvoie à la première
      (« rappelle les termes de sa question n° … »). Elle n'apporte rien de
      neuf au modèle, et en ferait un doublon entre l'apprentissage et le test.
      Les deux sources la reconnaissent de la même façon : la référence de la
      question rappelée est remplie. La colonne part ensuite, elle n'a plus de
      raison d'être ;
    - une référence en double ne garde que sa première ligne.
    """
    colonnes_de_texte = [
        "titre",
        "texte",
        "ministere_depot",
        "ministere_reponse",
        "reference_rappelee",
        "texte_reponse",
    ]
    for colonne in colonnes_de_texte:
        if colonne in tableau.columns:  # le fichier CSV n'a ni texte ni réponse
            tableau[colonne] = tableau[colonne].str.strip()
    tableau = tableau.replace({"": None})
    tableau = tableau.dropna(subset=["reference", "titre"])
    if "reference_rappelee" in tableau.columns:
        tableau = tableau[tableau["reference_rappelee"].isna()]
        tableau = tableau.drop(columns="reference_rappelee")
    return tableau.drop_duplicates(subset="reference")


def lire_les_perimetres() -> dict[str, str]:
    """Lit perimetres.csv : chaque nom de ministère et son périmètre stable.

    Les noms changent à chaque gouvernement (« Ville et Logement » devient
    « Logement »). Le périmètre, lui, reste le même : c'est ce que le
    modèle apprendra à proposer.
    """
    table = pd.read_csv(FICHIER_PERIMETRES, sep=";")
    return dict(zip(table["ministere"], table["perimetre"]))


def id_du_ministere(
    conn: psycopg.Connection, nom: str | None, perimetres: dict[str, str]
) -> int | None:
    """Ajoute le ministère s'il est nouveau, met à jour son périmètre, et rend son identifiant.

    La mise à jour sert après un remaniement : on ajoute le nouveau nom dans
    perimetres.csv, on relance la collecte, et le périmètre se remplit.
    """
    if nom is None:
        return None
    ligne = conn.execute(
        """
        INSERT INTO ministere (nom, perimetre) VALUES (%s, %s)
        ON CONFLICT (nom) DO UPDATE SET perimetre = EXCLUDED.perimetre
        RETURNING id
        """,
        (nom, perimetres.get(nom)),
    ).fetchone()
    return ligne[0]


def ministeres_inconnus(tableau: pd.DataFrame, perimetres: dict[str, str]) -> list[str]:
    """Les noms de ministère du tableau absents de perimetres.csv, une fois chacun, triés.

    Après un remaniement, un nouveau nom arrive avant qu'on l'ait rangé dans un
    périmètre. Ses questions seraient ignorées par l'entraînement : il faut le dire.
    """
    noms = set(tableau["ministere_depot"].dropna()) | set(tableau["ministere_reponse"].dropna())
    return sorted(nom for nom in noms if nom not in perimetres)


def ranger_la_reponse(
    conn: psycopg.Connection, reference: str, date_reponse: date | None, texte: str
) -> None:
    """Range la réponse du ministre à une question, ou la met à jour si elle est déjà là.

    Une question écrite depuis 2017 a au plus une réponse (mesuré le 10 décembre
    2026 sur la base du Sénat) : la référence de la question est aussi la clé de
    la réponse. Relancer la collecte ne crée donc pas de doublon (ON CONFLICT).
    Comme pour les questions, une date vide n'efface pas une date déjà là.
    """
    conn.execute(
        """
        INSERT INTO reponse (reference, date_publication, texte)
        VALUES (%s, %s, %s)
        ON CONFLICT (reference) DO UPDATE
        SET date_publication = COALESCE(EXCLUDED.date_publication,
                                        reponse.date_publication),
            texte = EXCLUDED.texte
        """,
        (reference, date_reponse, texte),
    )


def charger(tableau: pd.DataFrame) -> int:
    """Étape 4 : ranger chaque question dans la base. Rend le nombre de questions.

    Une question déjà en base n'est pas copiée une deuxième fois (ON CONFLICT) :
    on met à jour trois colonnes, le ministère qui a répondu, le texte et
    l'adresse de la page. Les autres (titre, nature, date, ministère de dépôt)
    gardent la valeur de la première collecte. La règle : une valeur vide
    n'efface jamais une valeur déjà là (COALESCE). Le fichier CSV, qui n'a pas
    de texte, n'efface donc pas celui venu de la base du Sénat. La base du
    Sénat, qui n'a ni l'adresse ni une réponse arrivée après sa copie, ne les
    efface pas non plus. Quand la base du Sénat donne le texte de la réponse,
    il va dans la table reponse (ranger_la_reponse).
    """
    perimetres = lire_les_perimetres()
    with connexion() as conn:
        # pandas marque une case vide par NaN ; PostgreSQL attend None, qu'il range en NULL.
        tableau = tableau.astype(object).where(tableau.notna(), None)
        for ligne in tableau.to_dict("records"):
            conn.execute(
                """
                INSERT INTO question (reference, titre, nature, date_publication,
                                      ministere_depot_id, ministere_reponse_id, url, texte)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (reference) DO UPDATE
                SET ministere_reponse_id = COALESCE(EXCLUDED.ministere_reponse_id,
                                                    question.ministere_reponse_id),
                    texte = COALESCE(EXCLUDED.texte, question.texte),
                    url = COALESCE(EXCLUDED.url, question.url)
                """,
                (
                    ligne["reference"],
                    ligne["titre"],
                    ligne["nature"],
                    ligne["date_publication"],
                    id_du_ministere(conn, ligne["ministere_depot"], perimetres),
                    id_du_ministere(conn, ligne["ministere_reponse"], perimetres),
                    ligne.get("url"),  # la base du Sénat ne donne pas l'adresse
                    ligne.get("texte"),  # le fichier CSV ne donne pas le texte
                ),
            )
            if ligne.get("texte_reponse"):  # seule la base du Sénat donne la réponse
                ranger_la_reponse(
                    conn, ligne["reference"], ligne.get("date_reponse"), ligne["texte_reponse"]
                )
    inconnus = ministeres_inconnus(tableau, perimetres)
    if inconnus:
        # Incident du remaniement (ticket #4) : avant, ces noms passaient en silence.
        log.warning(
            "%s ministère(s) sans périmètre, à ajouter dans perimetres.csv : %s",
            len(inconnus),
            " ; ".join(inconnus),
        )
    return len(tableau)


def main() -> None:
    """Lance les quatre étapes, et écrit un journal de ce qui s'est passé."""
    configurer_le_journal()
    try:
        url = trouver_url_du_fichier(NOM_DU_FICHIER)
        log.info("Fichier trouvé par l'API data.gouv.fr : %s", url)
        tableau = nettoyer(telecharger(url))
        log.info("%s questions après nettoyage", len(tableau))
        log.info("%s questions rangées dans la base", charger(tableau))
    except requests.RequestException as erreur:
        log.error("Le réseau ne répond pas : %s", erreur)
        sys.exit(1)


if __name__ == "__main__":
    main()
