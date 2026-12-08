"""Bloc 2 — L'API du modèle : un titre de question en entrée, trois ministères en sortie.

Lancement :  uv run --env-file .env uvicorn bloc2_modele.api_modele:app --port 8001
Documentation interactive : http://localhost:8001/docs

La route /predire demande un jeton JWT (voir commun/securite.py).
Deux mesures sur le modèle s'ajoutent à /metrics, pour Prometheus (bloc 3).
"""

import os
from pathlib import Path

import joblib
from fastapi import Depends, FastAPI, HTTPException
from prometheus_client import Counter, Histogram
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field

from commun.securite import router, verifier_jeton

CHEMIN_MODELE = Path(os.environ.get("CHEMIN_MODELE", "modele/modele.joblib"))

# Le modèle est chargé une fois, au démarrage. S'il n'existe pas encore, l'API
# démarre quand même, et /predire répond 503. Après un nouvel entraînement, il
# faut redémarrer l'API pour qu'elle lise le nouveau fichier :
# docker compose restart api-modele
# Sécurité : joblib.load peut exécuter du code caché dans le fichier. On ne
# charge donc que le fichier écrit par notre propre script entrainer.py,
# jamais un modèle téléchargé ou envoyé par quelqu'un d'autre.
modele = joblib.load(CHEMIN_MODELE) if CHEMIN_MODELE.exists() else None

# Les deux mesures du modèle, lues par Prometheus.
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

app = FastAPI(
    title="ParlIA · API du modèle",
    description="Propose les trois ministères les plus probables pour une question écrite.",
)
app.include_router(router)  # ajoute la route POST /token
Instrumentator().instrument(app).expose(app)  # ajoute la route /metrics


class Question(BaseModel):
    """Ce que le client envoie. Pydantic refuse un titre trop court ou trop long (réponse 422)."""

    titre: str = Field(min_length=5, max_length=500)


class Proposition(BaseModel):
    """Un ministère proposé, avec sa probabilité entre 0 et 1."""

    perimetre: str
    score: float


class Reponse(BaseModel):
    """Ce que l'API rend : trois propositions, de la plus probable à la moins probable."""

    propositions: list[Proposition]


@app.get("/sante")
def sante() -> dict:
    """Répond si l'API tourne, et si le modèle est chargé."""
    return {"statut": "ok", "modele_charge": modele is not None}


@app.post("/predire")
def predire(question: Question, utilisateur: str = Depends(verifier_jeton)) -> Reponse:
    """Rend les trois périmètres les plus probables pour ce titre."""
    if modele is None:
        raise HTTPException(status_code=503, detail="Le modèle n'est pas encore entraîné")

    probabilites = modele.predict_proba([question.titre])[0]  # une probabilité par périmètre
    trois_meilleurs = probabilites.argsort()[::-1][:3]  # les positions des trois plus grandes
    propositions = [
        Proposition(perimetre=modele.classes_[i], score=round(float(probabilites[i]), 3))
        for i in trois_meilleurs
    ]

    PREDICTIONS.labels(perimetre=propositions[0].perimetre).inc()
    CONFIANCE.observe(propositions[0].score)
    return Reponse(propositions=propositions)
