"""Bloc 2 — Entraîner le modèle qui propose un ministère pour une question écrite.

Lancement :  uv run --env-file .env python -m bloc2_modele.entrainer
Résultat :   modele/modele.joblib (le modèle) et modele/scores.json (ses scores)

Le modèle lit le titre et le texte de la question, sans sa formule d'ouverture
(preparer_texte.py). Quand le texte manque, il lit le titre seul.

Le modèle tient en deux pièces, mises bout à bout dans un Pipeline :
1. TF-IDF transforme le document en nombres : chaque mot reçoit un poids,
   fort s'il est fréquent dans ce document et rare dans les autres ;
2. une régression logistique apprend, pour chaque périmètre, quels mots
   le font monter ou descendre, et rend une probabilité par périmètre.

Un nouveau modèle nettement moins bon que celui du dossier modele/ n'est pas
enregistré : l'ancien reste en place, et le script s'arrête avec le code 1.
"""

import json
import logging
import sys
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, top_k_accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from bloc2_modele.preparer_texte import preparer
from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("entrainer")

DOSSIER_MODELE = Path("modele")
MINIMUM_PAR_PERIMETRE = 10  # en dessous, trop peu d'exemples pour apprendre
# La baisse acceptée, un point sur cent. D'un entraînement à l'autre, les questions
# du test changent un peu : sur 6 457 questions, le hasard seul fait bouger le score
# d'environ un demi-point.
BAISSE_ACCEPTEE = 0.01

# Les exemples : le titre et le texte de chaque question écrite (QE), et le
# périmètre du ministère qui a répondu. La jointure ne garde que les questions
# qui ont une réponse. Les questions orales, venues du fichier CSV, ont un autre
# circuit : l'outil ne sert qu'aux questions écrites.
# ORDER BY : sans lui, PostgreSQL rend les lignes dans l'ordre où elles sont
# rangées sur le disque, qui change après une collecte. Le tirage au hasard,
# même avec random_state fixé, tomberait alors sur d'autres questions.
REQUETE_EXEMPLES = """
    SELECT q.titre, q.texte, m.perimetre
    FROM question AS q
    JOIN ministere AS m ON m.id = q.ministere_reponse_id
    WHERE q.nature = 'QE' AND m.perimetre IS NOT NULL
    ORDER BY q.reference
"""


def lire_les_exemples() -> pd.DataFrame:
    """Lit les questions qui ont reçu une réponse : le document préparé, et son périmètre."""
    with connexion() as conn:
        lignes = conn.execute(REQUETE_EXEMPLES).fetchall()
    exemples = [(preparer(titre, texte), perimetre) for titre, texte, perimetre in lignes]
    return pd.DataFrame(exemples, columns=["document", "perimetre"])


def garder_les_perimetres_frequents(exemples: pd.DataFrame) -> pd.DataFrame:
    """Enlève les périmètres qui ont moins de MINIMUM_PAR_PERIMETRE exemples."""
    nombre_par_perimetre = exemples["perimetre"].value_counts()
    assez = nombre_par_perimetre[nombre_par_perimetre >= MINIMUM_PAR_PERIMETRE].index
    return exemples[exemples["perimetre"].isin(assez)]


def creer_le_modele() -> Pipeline:
    """Le modèle : TF-IDF, puis régression logistique."""
    return Pipeline(
        [
            # ngram_range=(1, 2) : les mots seuls et les paires de mots (« eau potable »).
            # min_df=2 : un mot vu une seule fois est ignoré.
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2)),
            # class_weight="balanced" : un petit périmètre compte autant qu'un grand.
            ("classifieur", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ]
    )


def entrainer_et_evaluer(exemples: pd.DataFrame) -> tuple[Pipeline, dict]:
    """Apprend sur 80 % des exemples, puis mesure le modèle sur les 20 % restants."""
    documents_appris, documents_test, perimetres_appris, perimetres_test = train_test_split(
        exemples["document"],
        exemples["perimetre"],
        test_size=0.2,
        random_state=42,  # avec l'ORDER BY de la requête : le même découpage à chaque lancement
        stratify=exemples["perimetre"],  # chaque périmètre présent dans les deux parts
    )
    modele = creer_le_modele()
    modele.fit(documents_appris, perimetres_appris)

    predictions = modele.predict(documents_test)
    probabilites = modele.predict_proba(documents_test)
    scores = {
        "exemples_appris": len(documents_appris),
        "exemples_test": len(documents_test),
        "perimetres": len(modele.classes_),
        # La part des questions où le premier ministère proposé est le bon.
        "exactitude": round(accuracy_score(perimetres_test, predictions), 3),
        # La part où le bon ministère est dans les trois proposés : ce que voit l'utilisateur.
        "exactitude_top_3": round(
            top_k_accuracy_score(perimetres_test, probabilites, k=3, labels=modele.classes_), 3
        ),
        # Le F1 mêle précision et rappel. Moyenne par périmètre : un petit pèse autant qu'un grand.
        "f1_macro": round(f1_score(perimetres_test, predictions, average="macro"), 3),
        # Le score moyen du premier ministère proposé : il sert de repère à l'alerte
        # « confiance basse » de Prometheus (monitoring/alertes.yml).
        "confiance_moyenne": round(float(probabilites.max(axis=1).mean()), 3),
    }
    return modele, scores


def moins_bon_que_l_ancien(scores: dict, chemin_ancien: Path) -> bool:
    """Compare au modèle en place, sur le score que voit l'utilisateur : dans les trois."""
    if not chemin_ancien.exists():
        return False  # premier entraînement : rien à comparer
    ancien = json.loads(chemin_ancien.read_text(encoding="utf-8"))
    baisse = ancien["exactitude_top_3"] - scores["exactitude_top_3"]
    return round(baisse, 3) > BAISSE_ACCEPTEE


def main() -> None:
    """Lit les exemples, entraîne, mesure, puis enregistre le modèle et ses scores."""
    configurer_le_journal()
    exemples = garder_les_perimetres_frequents(lire_les_exemples())
    if exemples.empty:
        sys.exit("Aucun exemple dans la base : lancez d'abord la collecte.")
    log.info("%s exemples, %s périmètres", len(exemples), exemples["perimetre"].nunique())
    modele, scores = entrainer_et_evaluer(exemples)
    if moins_bon_que_l_ancien(scores, DOSSIER_MODELE / "scores.json"):
        log.error("Modèle refusé, moins bon que celui en place, qui reste : %s", scores)
        sys.exit(1)
    # Le jour de l'entraînement suit le modèle : comparer_aux_reponses.py en a besoin.
    scores["entraine_le"] = date.today().isoformat()
    DOSSIER_MODELE.mkdir(exist_ok=True)
    joblib.dump(modele, DOSSIER_MODELE / "modele.joblib")
    (DOSSIER_MODELE / "scores.json").write_text(json.dumps(scores, indent=2), encoding="utf-8")
    log.info("Scores : %s", scores)


if __name__ == "__main__":
    main()
