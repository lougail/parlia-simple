"""Bloc 2 — Contrôler les données avant d'entraîner le modèle.

Lancement :  uv run --env-file .env python -m bloc2_modele.verifier_les_donnees

La chaîne du modèle (.github/workflows/modele.yml) lance ce contrôle entre la
collecte et l'entraînement. Un modèle appris sur de mauvaises données serait
mauvais sans que personne le voie : mieux vaut s'arrêter avant.

Quatre contrôles, chacun avec son seuil et son origine :
1. assez d'exemples (questions écrites avec une réponse rattachée) ;
2. aucun titre vide ;
3. chaque ministère de la base est rattaché à un portefeuille ;
4. assez de portefeuilles ont assez d'exemples pour être appris.

Si un contrôle échoue, le script écrit chaque problème dans le journal et
s'arrête avec le code 1 : la chaîne s'arrête, et le modèle n'est pas entraîné.
"""

import logging
import sys

from bloc2_modele.entrainer import MINIMUM_PAR_PERIMETRE
from commun.base_de_donnees import connexion

log = logging.getLogger("verifier_les_donnees")

# Le fichier CSV d'un an donne environ 2 000 exemples (1 983 le 8 décembre 2026),
# la base complète du Sénat environ 36 000. Sous 1 000, la collecte a mal tourné.
MINIMUM_EXEMPLES = 1000
# Avec le fichier CSV d'un an, 22 portefeuilles sur 24 ont au moins
# MINIMUM_PAR_PERIMETRE exemples ; avec la base complète, les 24.
# Sous 20, le modèle ne saurait plus proposer une partie des ministères.
MINIMUM_PORTEFEUILLES = 20

# Les exemples du modèle, par portefeuille : la même sélection que l'entraînement.
REQUETE_EXEMPLES_PAR_PERIMETRE = """
    SELECT m.perimetre, count(*)
    FROM question AS q
    JOIN ministere AS m ON m.id = q.ministere_reponse_id
    WHERE q.nature = 'QE' AND m.perimetre IS NOT NULL
    GROUP BY m.perimetre
"""
REQUETE_TITRES_VIDES = "SELECT count(*) FROM question WHERE trim(titre) = ''"
REQUETE_MINISTERES_SANS_PERIMETRE = "SELECT nom FROM ministere WHERE perimetre IS NULL ORDER BY nom"


def lire_les_mesures() -> dict:
    """Lit dans la base ce qu'il faut pour les quatre contrôles.

    Rend un dictionnaire : le nombre d'exemples par portefeuille
    (dict[str, int]), le nombre de titres vides (int), et les noms des
    ministères sans portefeuille (list[str]).
    """
    with connexion() as conn:
        lignes = conn.execute(REQUETE_EXEMPLES_PAR_PERIMETRE).fetchall()
        par_perimetre: dict[str, int] = {perimetre: nombre for perimetre, nombre in lignes}
        (titres_vides,) = conn.execute(REQUETE_TITRES_VIDES).fetchall()[0]
        sans_perimetre = [nom for (nom,) in conn.execute(REQUETE_MINISTERES_SANS_PERIMETRE)]
    return {
        "exemples_par_perimetre": par_perimetre,
        "titres_vides": titres_vides,
        "ministeres_sans_perimetre": sans_perimetre,
    }


def trouver_les_problemes(mesures: dict) -> list[str]:
    """Rend la liste des problèmes trouvés ; une liste vide veut dire que tout va bien."""
    problemes = []
    par_perimetre = mesures["exemples_par_perimetre"]

    exemples = sum(par_perimetre.values())
    if exemples < MINIMUM_EXEMPLES:
        problemes.append(f"{exemples} exemples, il en faut au moins {MINIMUM_EXEMPLES}")

    if mesures["titres_vides"] > 0:
        problemes.append(f"{mesures['titres_vides']} questions ont un titre vide")

    for nom in mesures["ministeres_sans_perimetre"]:
        problemes.append(f"le ministère « {nom} » n'a pas de portefeuille (perimetres.csv)")

    assez = [p for p, nombre in par_perimetre.items() if nombre >= MINIMUM_PAR_PERIMETRE]
    if len(assez) < MINIMUM_PORTEFEUILLES:
        problemes.append(
            f"{len(assez)} portefeuilles ont au moins {MINIMUM_PAR_PERIMETRE} exemples, "
            f"il en faut au moins {MINIMUM_PORTEFEUILLES}"
        )
    return problemes


def main() -> None:
    """Lance les contrôles, écrit le résultat dans le journal, et s'arrête en erreur si besoin."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    mesures = lire_les_mesures()
    par_perimetre = mesures["exemples_par_perimetre"]
    log.info(
        "%s exemples, %s portefeuilles, dont %s avec au moins %s exemples",
        sum(par_perimetre.values()),
        len(par_perimetre),
        sum(nombre >= MINIMUM_PAR_PERIMETRE for nombre in par_perimetre.values()),
        MINIMUM_PAR_PERIMETRE,
    )
    problemes = trouver_les_problemes(mesures)
    for probleme in problemes:
        log.error("Données refusées : %s", probleme)
    if problemes:
        sys.exit(1)
    log.info("Données valides : les quatre contrôles sont passés")


if __name__ == "__main__":
    main()
