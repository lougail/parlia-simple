"""Bloc 1 — L'API de données : les questions de la base, au format JSON.

Lancement :  uv run --env-file .env uvicorn bloc1_donnees.api_donnees:app --port 8000
Documentation interactive : http://localhost:8000/docs

Chaque route de données demande un jeton JWT (voir commun/securite.py).
"""

from fastapi import Depends, FastAPI, HTTPException, Query
from prometheus_fastapi_instrumentator import Instrumentator
from psycopg.rows import dict_row

from commun.base_de_donnees import connexion
from commun.securite import router, verifier_jeton

app = FastAPI(
    title="ParlIA · API de données",
    description="Les questions écrites du Sénat, avec le ministère qui a répondu.",
)
app.include_router(router)  # ajoute la route POST /token
Instrumentator().instrument(app).expose(app)  # ajoute la route /metrics pour Prometheus

REQUETE_QUESTIONS = """
    SELECT q.reference, q.titre, q.date_publication, m.nom AS ministere_reponse, m.perimetre
    FROM question AS q
    LEFT JOIN ministere AS m ON m.id = q.ministere_reponse_id
    WHERE %(perimetre)s::text IS NULL OR m.perimetre = %(perimetre)s
    ORDER BY q.date_publication DESC NULLS LAST
    LIMIT %(limite)s
"""

REQUETE_UNE_QUESTION = """
    SELECT q.reference, q.titre, q.nature, q.date_publication, q.url,
           depot.nom AS ministere_depot, reponse.nom AS ministere_reponse, reponse.perimetre
    FROM question AS q
    LEFT JOIN ministere AS depot ON depot.id = q.ministere_depot_id
    LEFT JOIN ministere AS reponse ON reponse.id = q.ministere_reponse_id
    WHERE q.reference = %(reference)s
"""


def lire_questions(limite: int, perimetre: str | None) -> list[dict]:
    """Lit les questions les plus récentes, d'un seul périmètre si on le demande."""
    with connexion() as conn, conn.cursor(row_factory=dict_row) as curseur:
        curseur.execute(REQUETE_QUESTIONS, {"limite": limite, "perimetre": perimetre})
        return curseur.fetchall()


def lire_une_question(reference: str) -> dict | None:
    """Lit une question par sa référence, ou rend None si elle n'existe pas."""
    with connexion() as conn, conn.cursor(row_factory=dict_row) as curseur:
        curseur.execute(REQUETE_UNE_QUESTION, {"reference": reference})
        return curseur.fetchone()


@app.get("/sante")
def sante() -> dict:
    """Répond « ok » si l'API tourne. Sans jeton : Docker s'en sert pour la surveiller."""
    return {"statut": "ok"}


@app.get("/questions")
def questions(
    limite: int = Query(20, ge=1, le=100, description="Nombre de questions, de 1 à 100"),
    perimetre: str | None = Query(None, description="Par exemple : Intérieur"),
    utilisateur: str = Depends(verifier_jeton),
) -> list[dict]:
    """Les questions les plus récentes."""
    return lire_questions(limite, perimetre)


@app.get("/questions/{reference}")
def une_question(reference: str, utilisateur: str = Depends(verifier_jeton)) -> dict:
    """Une question, retrouvée par sa référence. Réponse 404 si elle n'existe pas."""
    question = lire_une_question(reference)
    if question is None:
        raise HTTPException(status_code=404, detail="Question introuvable")
    return question
