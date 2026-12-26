"""Bloc 2 — L'API du modèle : une question en entrée, trois ministères en sortie.

La question, c'est son titre, et si on l'a, son texte. Le texte passe par la
même préparation qu'à l'entraînement (preparer_texte.py).

Avec chaque ministère, l'API rend les mots de la question qui ont le plus
compté pour lui, avec leur poids (mots_qui_ont_compte).

Lancement :  uv run --env-file .env uvicorn bloc2_modele.api_modele:app --port 8001
Documentation interactive : http://localhost:8001/docs

La route /predire demande un jeton JWT (voir commun/securite.py).
Cinq mesures sur le modèle s'ajoutent à /metrics, pour Prometheus (bloc 3).
Le journal dit si le modèle est chargé, et chaque prédiction faite : le
périmètre et son score, jamais le titre ni le texte de la question.
"""

import json
import logging
import os
from pathlib import Path

import joblib
from fastapi import Depends, FastAPI, HTTPException
from prometheus_client import Counter, Gauge, Histogram
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field
from sklearn.pipeline import Pipeline

from bloc2_modele.preparer_texte import preparer
from commun.journal import configurer_le_journal
from commun.securite import router, verifier_jeton

configurer_le_journal()
log = logging.getLogger("api_modele")

CHEMIN_MODELE = Path(os.environ.get("CHEMIN_MODELE", "modele/modele.joblib"))
# Écrit chaque vendredi par comparer_aux_reponses.py, à côté du modèle.
CHEMIN_COMPARAISON = CHEMIN_MODELE.parent / "comparaison.json"
NOMBRE_DE_MOTS = 3  # au plus, pour chaque ministère proposé
# En dessous, un mot ne pèse presque rien, et il n'est pas rendu. Sur une question
# d'essai, « dans » pesait 0,01 quand « classes » pesait 1,00.
POIDS_MINIMAL = 0.10

# Le modèle est chargé une fois, au démarrage. S'il n'existe pas encore, l'API
# démarre quand même, et /predire répond 503. Après un nouvel entraînement, il
# faut redémarrer l'API pour qu'elle lise le nouveau fichier :
# docker compose restart api-modele
# Sécurité : joblib.load peut exécuter du code caché dans le fichier. On ne
# charge donc que le fichier écrit par notre propre script entrainer.py, sur le
# poste ou dans notre chaîne GitHub, jamais un modèle venu de quelqu'un d'autre.
modele = joblib.load(CHEMIN_MODELE) if CHEMIN_MODELE.exists() else None
if modele is None:
    log.warning("Modèle absent (%s) : /predire répondra 503", CHEMIN_MODELE)
else:
    log.info("Modèle chargé : %s, %s périmètres", CHEMIN_MODELE, len(modele.classes_))

# Les mesures du modèle, lues par Prometheus. D'abord, ce qu'il répond.
PREDICTIONS = Counter(
    "parlia_predictions_total",
    "Nombre de prédictions, par périmètre proposé en premier",
    ["perimetre"],
)
CONFIANCE = Histogram(
    "parlia_confiance",
    "Score du premier périmètre proposé",
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0],
)


def lire_la_comparaison(nom: str) -> float:
    """Lit un nombre de comparaison.json.

    Prometheus appelle cette fonction à chaque lecture de /metrics : après la
    comparaison du vendredi, le nouveau résultat est publié sans redémarrer l'API.
    Sans fichier lisible, la mesure vaut NaN, « inconnue », et aucune alerte ne sonne.
    """
    try:
        return float(json.loads(CHEMIN_COMPARAISON.read_text(encoding="utf-8"))[nom])
    except (OSError, ValueError, KeyError):
        return float("nan")


# Ensuite, s'il a raison : ses propositions face aux vraies réponses du Sénat.
# L'alerte ModeleSeTrompe divise la seconde mesure par la première.
REPONSES_COMPAREES = Gauge(
    "parlia_reponses_comparees",
    "Réponses du Sénat arrivées depuis l'entraînement du modèle, et comparées à ses propositions",
)
REPONSES_COMPAREES.set_function(lambda: lire_la_comparaison("questions"))
REPONSES_DANS_LES_TROIS = Gauge(
    "parlia_reponses_dans_les_trois",
    "Parmi elles, celles où le ministère qui a répondu est dans les trois propositions",
)
REPONSES_DANS_LES_TROIS.set_function(lambda: lire_la_comparaison("dans_les_trois"))


def dater_la_comparaison() -> float:
    """Le moment où comparaison.json a été écrit, en secondes. NaN s'il n'existe pas.

    Le fichier est refait chaque vendredi : une date ancienne veut dire que la collecte
    ou la comparaison n'a pas marché.
    """
    try:
        return CHEMIN_COMPARAISON.stat().st_mtime
    except OSError:
        return float("nan")


DATE_DE_COMPARAISON = Gauge(
    "parlia_comparaison_date_seconds",
    "Date de la dernière comparaison aux réponses du Sénat (secondes depuis 1970)",
)
DATE_DE_COMPARAISON.set_function(dater_la_comparaison)

app = FastAPI(
    title="ParlIA · API du modèle",
    description="Propose les trois ministères les plus probables pour une question écrite.",
)
app.include_router(router)  # ajoute la route POST /token
Instrumentator().instrument(app).expose(app)  # ajoute la route /metrics


class Question(BaseModel):
    """Ce que le client envoie. Pydantic refuse un titre ou un texte hors limites (réponse 422).

    Le texte est facultatif : sans lui, le modèle lit le titre seul. 10 000
    caractères suffisent : le plus long texte de la base en fait 5 958.
    """

    titre: str = Field(min_length=5, max_length=500)
    texte: str | None = Field(default=None, max_length=10_000)


class MotEtPoids(BaseModel):
    """Un mot de la question, ou une paire de mots, et son poids arrondi à deux décimales."""

    mot: str
    poids: float


class Proposition(BaseModel):
    """Un ministère proposé, sa probabilité entre 0 et 1, et les mots qui ont le plus compté.

    Les mots vont du plus lourd au plus léger. La liste peut être vide.
    """

    perimetre: str
    score: float
    mots: list[MotEtPoids]


class Reponse(BaseModel):
    """Ce que l'API rend : trois propositions, de la plus probable à la moins probable."""

    propositions: list[Proposition]


def mots_qui_ont_compte(modele: Pipeline, document: str, position: int) -> list[MotEtPoids]:
    """Rend les mots du document qui ont le plus fait monter un périmètre, trois au plus.

    position : la place du périmètre dans modele.classes_, et sa ligne dans coef_.
    Le poids d'un mot = sa note TF-IDF dans ce document x le coefficient que la
    régression logistique a appris pour ce mot et ce périmètre. Un mot sous
    POIDS_MINIMAL est écarté, comme un mot qui fait baisser le périmètre (poids négatif).
    """
    tfidf = modele.named_steps["tfidf"]
    notes = tfidf.transform([document])  # une ligne, une colonne par mot connu du modèle
    coefficients = modele.named_steps["classifieur"].coef_[position]

    poids = {}
    # Le même découpage que TF-IDF : les mots seuls et les paires de mots.
    # set : chaque mot une fois. sorted : à poids égal, toujours le même ordre.
    for mot in sorted(set(tfidf.build_analyzer()(document))):
        colonne = tfidf.vocabulary_.get(mot)
        if colonne is None:
            continue  # un mot que le modèle n'a pas appris
        produit = notes[0, colonne] * coefficients[colonne]
        if produit >= POIDS_MINIMAL:
            poids[mot] = produit
    plus_lourds = sorted(poids, key=lambda mot: poids[mot], reverse=True)[:NOMBRE_DE_MOTS]
    return [MotEtPoids(mot=mot, poids=round(float(poids[mot]), 2)) for mot in plus_lourds]


@app.get("/sante")
def sante() -> dict:
    """Répond si l'API tourne, et si le modèle est chargé."""
    return {"statut": "ok", "modele_charge": modele is not None}


@app.post("/predire")
def predire(question: Question, utilisateur: str = Depends(verifier_jeton)) -> Reponse:
    """Rend les trois périmètres les plus probables, avec les mots qui ont compté pour chacun."""
    if modele is None:
        log.error("Prédiction impossible : le modèle n'est pas chargé")
        raise HTTPException(status_code=503, detail="Le modèle n'est pas encore entraîné")

    document = preparer(question.titre, question.texte)
    probabilites = modele.predict_proba([document])[0]  # une probabilité par périmètre
    trois_meilleurs = probabilites.argsort()[::-1][:3]  # les positions des trois plus grandes
    propositions = [
        Proposition(
            perimetre=modele.classes_[i],
            score=round(float(probabilites[i]), 3),
            mots=mots_qui_ont_compte(modele, document, i),
        )
        for i in trois_meilleurs
    ]

    PREDICTIONS.labels(perimetre=propositions[0].perimetre).inc()
    CONFIANCE.observe(propositions[0].score)
    log.info("Prédiction : %s (score %s)", propositions[0].perimetre, propositions[0].score)
    return Reponse(propositions=propositions)
