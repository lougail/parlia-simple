"""Bloc 2 — Valider le modèle qui vient d'être entraîné, contre un seuil fixé à l'avance.

Lancement :  uv run python -m bloc2_modele.valider_le_modele

La chaîne du modèle (.github/workflows/modele.yml) lance cette validation
juste après l'entraînement. Elle lit modele/scores.json, écrit par
entrainer.py, et compare le score à SEUIL_TOP_3. Sous le seuil, le modèle est
refusé : le script s'arrête avec le code 1, et la chaîne ne garde pas le modèle.

Le seuil est fixé AVANT l'entraînement, et écrit ici : on ne le choisit pas
après avoir vu le score, sinon tout modèle passerait.
"""

import json
import logging
import os
import sys
from pathlib import Path

from commun.journal import configurer_le_journal

log = logging.getLogger("valider_le_modele")

FICHIER_SCORES = Path("modele/scores.json")

# Le score suivi : la part des questions où le bon ministère est dans les trois
# propositions, ce que voit l'utilisateur. Son origine : le premier modèle
# publié (7 décembre 2026, titre seul, un an de questions, orales comprises)
# faisait 0,653 (docs/executions/2026-12-07-essai-complet.md). C'est le plancher,
# arrondi à 0,65 : un nouveau modèle qui fait moins bien que le premier est refusé.
# Pour comparaison, le 8 décembre, sur les seules questions écrites : 0,74 avec
# le fichier d'un an (la chaîne), 0,937 avec la base complète (l'ordinateur du développeur).
SEUIL_TOP_3 = 0.65


def lire_les_scores(chemin: Path = FICHIER_SCORES) -> dict[str, float]:
    """Lit les scores écrits par entrainer.py."""
    return json.loads(chemin.read_text(encoding="utf-8"))


def lire_le_seuil() -> float:
    """Le seuil du code, sauf si la variable SEUIL_FORCE en donne un plus haut.

    SEUIL_FORCE sert à essayer la chaîne : avec un seuil impossible (0,99), on
    vérifie qu'elle refuse bien le modèle. Elle ne peut que monter le seuil,
    jamais le baisser : max() garde le plus haut des deux.
    """
    seuil_force = os.environ.get("SEUIL_FORCE", "").strip()
    if not seuil_force:
        return SEUIL_TOP_3
    return max(float(seuil_force), SEUIL_TOP_3)


def modele_accepte(scores: dict[str, float], seuil: float) -> bool:
    """Le modèle est accepté si le bon ministère est dans les trois assez souvent."""
    return scores["exactitude_top_3"] >= seuil


def main() -> None:
    """Valide le modèle, et s'arrête avec le code 1 s'il est refusé."""
    configurer_le_journal()
    if not FICHIER_SCORES.exists():
        log.error("%s manque : lancez d'abord l'entraînement", FICHIER_SCORES)
        sys.exit(1)
    scores = lire_les_scores(FICHIER_SCORES)
    try:
        seuil = lire_le_seuil()
    except ValueError:
        log.error("SEUIL_FORCE doit être un nombre, par exemple 0.99")
        sys.exit(1)
    resultat = f"bon ministère dans les trois : {scores['exactitude_top_3']} (seuil : {seuil})"
    if not modele_accepte(scores, seuil):
        log.error("Modèle refusé, %s", resultat)
        sys.exit(1)
    log.info("Modèle accepté, %s", resultat)


if __name__ == "__main__":
    main()
