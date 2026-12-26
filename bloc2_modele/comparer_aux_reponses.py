"""Bloc 2 — Comparer les propositions du modèle aux réponses arrivées après son entraînement.

Lancement :  uv run --env-file .env python -m bloc2_modele.comparer_aux_reponses
Résultat :   modele/comparaison.json, que l'API du modèle publie pour Prometheus

Quand on pose une question, on ne sait pas encore quel ministère répondra. On
le sait plus tard, quand la réponse paraît. Ce script reprend ces questions-là,
que le modèle n'a jamais apprises, lui demande ses trois propositions, et compte
combien de fois le ministère qui a répondu en fait partie.

La collecte du vendredi le lance (planification/collecte.sh). Si le modèle se
trompe trop souvent, l'alerte ModeleSeTrompe sonne (monitoring/alertes.yml).
Le script lit la base, il n'y écrit rien.
"""

import json
import logging
from datetime import date, timedelta

import joblib
import pandas as pd
from sklearn.pipeline import Pipeline

from bloc2_modele.entrainer import DOSSIER_MODELE
from bloc2_modele.preparer_texte import preparer
from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("comparer_aux_reponses")

# La base du Sénat contient déjà les réponses du Journal officiel à venir : le
# 9 décembre, celles du 10, et le 25 décembre, celles du 31. Le modèle a donc pu
# apprendre des réponses datées d'après son entraînement. On laisse passer une semaine.
AVANCE_DU_SENAT = timedelta(days=7)

# Deux jointures vers ministere : celui qui a répondu, et celui choisi au dépôt.
REQUETE_REPONSES = """
    SELECT q.titre, q.texte, depot.perimetre, repondant.perimetre
    FROM question AS q
    JOIN reponse AS r ON r.reference = q.reference
    JOIN ministere AS repondant ON repondant.id = q.ministere_reponse_id
    LEFT JOIN ministere AS depot ON depot.id = q.ministere_depot_id
    WHERE q.nature = 'QE' AND repondant.perimetre IS NOT NULL
      AND r.date_publication > %s
    ORDER BY q.reference
"""


def lire_les_reponses(jour_entrainement: date) -> pd.DataFrame:
    """Lit les questions dont la réponse est arrivée après l'entraînement."""
    with connexion() as conn:
        lignes = conn.execute(REQUETE_REPONSES, (jour_entrainement + AVANCE_DU_SENAT,)).fetchall()
    questions = [
        (preparer(titre, texte), depot, repondant) for titre, texte, depot, repondant in lignes
    ]
    return pd.DataFrame(questions, columns=["document", "depot", "repondant"])


def compter_les_bonnes_propositions(modele: Pipeline, questions: pd.DataFrame) -> dict[str, int]:
    """Compte les questions où le ministère qui a répondu est premier, puis dans les trois."""
    premier = 0
    dans_les_trois = 0
    for probabilites, repondant in zip(
        modele.predict_proba(questions["document"]), questions["repondant"], strict=True
    ):
        # argsort range les positions de la plus petite probabilité à la plus grande :
        # on lit à l'envers et on garde les trois premières.
        propositions = list(modele.classes_[probabilites.argsort()[::-1][:3]])
        premier += propositions[0] == repondant
        dans_les_trois += repondant in propositions
    return {"questions": len(questions), "premier": premier, "dans_les_trois": dans_les_trois}


def ecrire_le_resultat(nom: str, compte: dict[str, int]) -> None:
    """Écrit une ligne du journal : les nombres, et la part sur cent."""
    total = compte["questions"]
    log.info(
        "%s : %s ; bon ministère en premier %s (%.0f %%), dans les trois %s (%.0f %%)",
        nom,
        total,
        compte["premier"],
        100 * compte["premier"] / total,
        compte["dans_les_trois"],
        100 * compte["dans_les_trois"] / total,
    )


def lire_le_jour_d_entrainement() -> date:
    """Lit dans scores.json le jour où le modèle en place a été entraîné."""
    scores = json.loads((DOSSIER_MODELE / "scores.json").read_text(encoding="utf-8"))
    return date.fromisoformat(scores["entraine_le"])


def main() -> None:
    """Compare sur toutes les questions, puis sur celles qui ont changé de ministère."""
    configurer_le_journal()
    try:
        modele = joblib.load(DOSSIER_MODELE / "modele.joblib")
        jour_entrainement = lire_le_jour_d_entrainement()
    except (FileNotFoundError, KeyError):
        # Un avertissement, pas une erreur : la collecte du vendredi doit continuer.
        log.warning("Pas de comparaison : il manque le modèle, ou entraine_le dans scores.json")
        return

    fichier = DOSSIER_MODELE / "comparaison.json"
    questions = lire_les_reponses(jour_entrainement)
    if questions.empty:
        # Juste après un entraînement. On écrit zéro, pour effacer le résultat de l'ancien modèle.
        fichier.write_text('{"questions": 0, "premier": 0, "dans_les_trois": 0}', encoding="utf-8")
        log.info("Aucune réponse nouvelle depuis cet entraînement : rien à comparer")
        return
    compte = compter_les_bonnes_propositions(modele, questions)
    fichier.write_text(json.dumps(compte), encoding="utf-8")
    ecrire_le_resultat("Questions", compte)

    # Celles que l'outil veut éviter : un autre ministère que celui du dépôt a répondu.
    readressees = questions[
        questions["depot"].notna() & (questions["depot"] != questions["repondant"])
    ]
    if not readressees.empty:
        ecrire_le_resultat("Dont réadressées", compter_les_bonnes_propositions(modele, readressees))


if __name__ == "__main__":
    main()
