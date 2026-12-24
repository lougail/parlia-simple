"""Bloc 1 — L'API de données : les questions de la base, au format JSON.

Lancement :  uv run --env-file .env uvicorn bloc1_donnees.api_donnees:app --port 8000
Documentation interactive : http://localhost:8000/docs

Chaque route de données demande un jeton JWT (voir commun/securite.py).

Le journal dit quand l'API démarre et quand la base ne répond pas ou refuse une
valeur. La page /metrics publie, en plus des mesures HTTP, le nombre de ministères
sans périmètre : après un remaniement, Prometheus le voit (ticket #4).
"""

import logging

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from prometheus_client import Gauge
from prometheus_fastapi_instrumentator import Instrumentator
from psycopg.rows import dict_row

from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal
from commun.securite import router, verifier_jeton

configurer_le_journal()
log = logging.getLogger("api_donnees")

app = FastAPI(
    title="ParlIA · API de données",
    description=(
        "Les questions du Sénat, écrites (QE), orales (QOSD) et d'actualité au "
        "Gouvernement (QG), avec le ministère qui a répondu."
    ),
)
app.include_router(router)  # ajoute la route POST /token
Instrumentator().instrument(app).expose(app)  # ajoute la route /metrics pour Prometheus
log.info("API de données démarrée")

REQUETE_QUESTIONS = """
    SELECT q.reference, q.titre, q.date_publication, m.nom AS ministere_reponse, m.perimetre
    FROM question AS q
    LEFT JOIN ministere AS m ON m.id = q.ministere_reponse_id
    WHERE %(perimetre)s::text IS NULL OR m.perimetre = %(perimetre)s
    ORDER BY q.date_publication DESC NULLS LAST, q.reference
    LIMIT %(limite)s OFFSET %(decalage)s
"""

REQUETE_UNE_QUESTION = """
    SELECT q.reference, q.titre, q.texte, q.nature, q.date_publication, q.url,
           depot.nom AS ministere_depot, reponse.nom AS ministere_reponse, reponse.perimetre
    FROM question AS q
    LEFT JOIN ministere AS depot ON depot.id = q.ministere_depot_id
    LEFT JOIN ministere AS reponse ON reponse.id = q.ministere_reponse_id
    WHERE q.reference = %(reference)s
"""


REQUETE_MINISTERES_SANS_PERIMETRE = "SELECT count(*) FROM ministere WHERE perimetre IS NULL"


def compter_les_ministeres_sans_perimetre() -> float:
    """Le nombre de ministères sans périmètre, lu dans la base.

    Prometheus appelle cette fonction à chaque lecture de /metrics. Si la base
    ne répond pas (ou si DATABASE_URL manque), la mesure vaut NaN, « inconnue » :
    /metrics répond quand même, et l'alerte ServiceArrete ne sonne pas à tort.
    """
    try:
        with connexion() as conn:
            ligne = conn.execute(REQUETE_MINISTERES_SANS_PERIMETRE).fetchone()
    except (psycopg.Error, KeyError):
        log.error("Base injoignable : nombre de ministères sans périmètre inconnu")
        return float("nan")
    # count(*) rend toujours une ligne : ce test sert au contrôle des types (mypy).
    return float(ligne[0]) if ligne else float("nan")


# La mesure lue par l'alerte MinistereSansPerimetre (monitoring/alertes.yml).
MINISTERES_SANS_PERIMETRE = Gauge(
    "parlia_ministeres_sans_perimetre",
    "Nombre de ministères de la base sans périmètre (perimetre vide)",
)
MINISTERES_SANS_PERIMETRE.set_function(compter_les_ministeres_sans_perimetre)


@app.exception_handler(psycopg.OperationalError)
def base_injoignable(request: Request, erreur: psycopg.OperationalError) -> JSONResponse:
    """La base ne répond pas : on le note dans le journal, et le client reçoit 503."""
    # Le type de l'erreur seul : son message peut contenir un morceau de DATABASE_URL.
    log.error("Connexion à la base impossible sur %s (%s)", request.url.path, type(erreur).__name__)
    return JSONResponse(status_code=503, content={"detail": "La base ne répond pas"})


def lire_questions(limite: int, perimetre: str | None, decalage: int = 0) -> list[dict]:
    """Lit les questions les plus récentes, d'un seul périmètre si on le demande.

    `decalage` saute les premières questions : avec limite=100, decalage=0 rend
    les 100 plus récentes, decalage=100 les 100 suivantes, et ainsi de suite.
    """
    with connexion() as conn, conn.cursor(row_factory=dict_row) as curseur:
        parametres = {"limite": limite, "perimetre": perimetre, "decalage": decalage}
        curseur.execute(REQUETE_QUESTIONS, parametres)
        return curseur.fetchall()


def lire_une_question(reference: str) -> dict | None:
    """Lit une question par sa référence, ou rend None si elle n'existe pas."""
    with connexion() as conn, conn.cursor(row_factory=dict_row) as curseur:
        curseur.execute(REQUETE_UNE_QUESTION, {"reference": reference})
        return curseur.fetchone()


@app.get("/sante")
def sante() -> dict:
    """Répond « ok » si l'API tourne. Sans jeton, pour vérifier vite qu'elle tourne."""
    return {"statut": "ok"}


@app.get("/questions")
def questions(
    limite: int = Query(20, ge=1, le=100, description="Nombre de questions, de 1 à 100"),
    perimetre: str | None = Query(None, description="Par exemple : Intérieur"),
    decalage: int = Query(
        0,
        ge=0,
        le=1_000_000,  # bien au-delà de la base (48 653 questions) : un nombre absurde est refusé
        description="Nombre de questions à sauter, de 0 à 1 000 000 : 0, puis 100, 200… pour lire la suite",
    ),
    utilisateur: str = Depends(verifier_jeton),
) -> list[dict]:
    """Les questions les plus récentes, page par page. Une liste vide : la fin est atteinte."""
    return lire_questions(limite, perimetre, decalage)


@app.get("/questions/{reference}")
def une_question(reference: str, utilisateur: str = Depends(verifier_jeton)) -> dict:
    """Une question entière, avec son texte tel que le Sénat le publie.

    Le texte vaut null quand la question vient du fichier CSV seul, qui ne l'a pas.
    Réponse 404 si la question n'existe pas.
    """
    question = lire_une_question(reference)
    if question is None:
        raise HTTPException(status_code=404, detail="Question introuvable")
    return question


@app.exception_handler(psycopg.DataError)
def valeur_refusee(request: Request, erreur: psycopg.DataError) -> JSONResponse:
    """La base refuse une valeur reçue, par exemple le caractère nul : la réponse est 400."""
    # Ni le message de l'erreur ni l'adresse demandée : ils peuvent répéter la valeur reçue.
    route = request.scope["route"].path  # par exemple « /questions/{reference} »
    log.warning("Valeur refusée par la base sur %s (%s)", route, type(erreur).__name__)
    return JSONResponse(status_code=400, content={"detail": "Valeur refusée par la base"})
