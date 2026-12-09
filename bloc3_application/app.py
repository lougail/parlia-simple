"""Bloc 3 — L'application web : se connecter, poser une question, voir trois ministères.

Lancement :  uv run --env-file .env uvicorn bloc3_application.app:app --port 8002
Puis ouvrir http://localhost:8002

Les pages HTML sont dans templates/, le style dans static/style.css.
Après la connexion, le navigateur garde un jeton JWT dans un cookie « session ».
L'application ne contient pas le modèle : elle appelle l'API du modèle (bloc 2).

Après cinq mots de passe faux d'affilée pour un même email, depuis une même
adresse, la connexion est refusée pendant 15 minutes (commun/blocage.py).

Le journal dit quand l'application démarre, quand une connexion est refusée,
quand l'API du modèle est en erreur, et quand la base ne répond pas. Jamais
l'email de la personne, ni ce qu'elle a écrit, ni son mot de passe.
"""

import logging
import math
import os
from pathlib import Path

import psycopg
import requests
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from prometheus_fastapi_instrumentator import Instrumentator

from bloc3_application.comptes import EMPREINTE_FACTICE, mot_de_passe_correct, trouver_un_compte
from commun.base_de_donnees import connexion
from commun.blocage import compter_un_essai, noter_un_echec, noter_un_succes
from commun.client_api_modele import proposer_des_ministeres
from commun.journal import configurer_le_journal
from commun.securite import creer_jeton, lire_jeton

configurer_le_journal()
log = logging.getLogger("application")

DOSSIER = Path(__file__).parent
NOM_DU_COOKIE = "session"

app = FastAPI(title="ParlIA · application")
app.mount("/static", StaticFiles(directory=DOSSIER / "static"), name="static")
pages = Jinja2Templates(directory=DOSSIER / "templates")
Instrumentator().instrument(app).expose(app)  # ajoute la route /metrics
log.info("Application démarrée")


@app.exception_handler(psycopg.OperationalError)
def base_injoignable(request: Request, erreur: psycopg.OperationalError) -> PlainTextResponse:
    """La base ne répond pas : on le note dans le journal, et la personne reçoit 503."""
    # Le type de l'erreur seul : son message peut contenir un morceau de DATABASE_URL.
    log.error("Connexion à la base impossible sur %s (%s)", request.url.path, type(erreur).__name__)
    return PlainTextResponse("Le service est indisponible. Réessayez dans un instant.", 503)


def utilisateur_connecte(request: Request) -> str | None:
    """Rend l'email de la personne connectée, ou None si elle ne l'est pas."""
    jeton = request.cookies.get(NOM_DU_COOKIE)
    return lire_jeton(jeton, audience="application") if jeton else None


def enregistrer_la_prediction(email: str, titre: str, proposition: dict) -> None:
    """Garde la première proposition dans l'historique de la personne."""
    with connexion() as conn:
        conn.execute(
            """
            INSERT INTO prediction (utilisateur_id, titre, perimetre_propose, score)
            SELECT id, %s, %s, %s FROM utilisateur WHERE email = %s
            """,
            (titre, proposition["perimetre"], proposition["score"], email),
        )


def lire_l_historique(email: str) -> list[tuple]:
    """Les dix dernières questions posées par la personne."""
    with connexion() as conn:
        return conn.execute(
            """
            SELECT p.titre, p.perimetre_propose, p.score, p.cree_le
            FROM prediction AS p
            JOIN utilisateur AS u ON u.id = p.utilisateur_id
            WHERE u.email = %s
            ORDER BY p.cree_le DESC
            LIMIT 10
            """,
            (email,),
        ).fetchall()


@app.get("/sante")
def sante() -> dict:
    """Répond « ok » si l'application tourne."""
    return {"statut": "ok"}


@app.get("/connexion", response_class=HTMLResponse)
def page_de_connexion(request: Request):
    """Affiche le formulaire de connexion."""
    return pages.TemplateResponse(request, "connexion.html", {"erreur": None})


@app.post(
    "/connexion",
    responses={429: {"description": "Cinq échecs d'affilée pour cet email : bloqué 15 minutes"}},
)
def se_connecter(request: Request, email: str = Form(...), mot_de_passe: str = Form(...)):
    """Vérifie l'email et le mot de passe, puis pose le cookie de session.

    Après cinq échecs d'affilée pour un même email, depuis une même adresse,
    la réponse est 429 pendant 15 minutes, même avec le bon mot de passe.
    """
    # La base est lue en premier : si elle est en panne (503), aucun essai n'est compté.
    compte = trouver_un_compte(email)
    adresse = request.client.host if request.client else "inconnue"
    identifiant = email.lower()  # le même compte, avec ou sans majuscules
    # L'essai est compté avant la vérification : bcrypt est lent, et des essais
    # envoyés en même temps ne doivent pas tous passer le contrôle.
    attente = compter_un_essai(adresse, identifiant)
    if attente > 0:
        log.warning("Connexion refusée : email bloqué après trop d'échecs")
        minutes = math.ceil(attente / 60)
        erreur = (
            "Trop d'essais de connexion avec cet email. "
            f"Réessayez dans {minutes} minute{'s' if minutes > 1 else ''}."
        )
        return pages.TemplateResponse(
            request,
            "connexion.html",
            {"erreur": erreur},
            status_code=429,
            headers={"Retry-After": str(attente)},  # le nombre de secondes à attendre
        )
    empreinte = compte[1] if compte else EMPREINTE_FACTICE
    # bcrypt tourne dans les deux cas : le temps de réponse ne dit pas si l'email existe.
    if not mot_de_passe_correct(mot_de_passe, empreinte) or compte is None:
        # Ni l'email essayé ni le mot de passe : seulement le fait qu'un essai a échoué.
        log.warning("Connexion refusée : email ou mot de passe incorrect")
        noter_un_echec(adresse, identifiant)
        # Le même message dans les deux cas : on ne dit pas si l'email existe.
        erreur = "Email ou mot de passe incorrect."
        return pages.TemplateResponse(
            request, "connexion.html", {"erreur": erreur}, status_code=401
        )
    noter_un_succes(adresse, identifiant)
    reponse = RedirectResponse("/", status_code=303)
    reponse.set_cookie(
        NOM_DU_COOKIE,
        creer_jeton(identifiant, audience="application"),
        httponly=True,  # le JavaScript de la page ne peut pas lire le cookie
        samesite="lax",  # un autre site ne peut pas envoyer de formulaire avec ce cookie
        secure=os.environ.get("COOKIE_SECURISE", "0") == "1",  # « 1 » en HTTPS
        max_age=30 * 60,  # 30 minutes, comme le jeton
    )
    return reponse


@app.post("/deconnexion")
def se_deconnecter():
    """Efface le cookie de session."""
    reponse = RedirectResponse("/connexion", status_code=303)
    reponse.delete_cookie(NOM_DU_COOKIE)
    return reponse


@app.get("/", response_class=HTMLResponse)
def accueil(request: Request):
    """La page principale : le formulaire et l'historique."""
    email = utilisateur_connecte(request)
    if email is None:
        return RedirectResponse("/connexion", status_code=303)
    contexte = {
        "email": email,
        "propositions": None,
        "titre": "",
        "texte": "",
        "erreur": None,
        "historique": lire_l_historique(email),
    }
    return pages.TemplateResponse(request, "accueil.html", contexte)


@app.post("/", response_class=HTMLResponse)
def poser_une_question(request: Request, titre: str = Form(...), texte: str = Form("")):
    """Envoie le titre, et le texte s'il y en a un, à l'API du modèle.

    Puis affiche les trois ministères proposés. Seul le titre est gardé dans
    l'historique : le texte ne sert qu'à la proposition.
    """
    email = utilisateur_connecte(request)
    if email is None:
        return RedirectResponse("/connexion", status_code=303)

    # Le navigateur envoie chaque retour à la ligne en deux caractères (\r\n) : on n'en garde qu'un.
    titre, texte = titre.strip(), texte.replace("\r\n", "\n").strip()
    propositions, erreur = None, None
    if not 5 <= len(titre) <= 500:
        erreur = "Le titre doit faire entre 5 et 500 caractères."
    elif len(texte) > 10_000:
        erreur = "Le texte doit faire 10 000 caractères au plus."
    else:
        try:
            propositions = proposer_des_ministeres(titre, texte)
            enregistrer_la_prediction(email, titre, propositions[0])
        except requests.RequestException as panne:
            # Le message de requests dit l'adresse et le code (par exemple 503), pas la question.
            log.error("Appel à l'API du modèle en erreur : %s", panne)
            erreur = "Le service de proposition est indisponible. Réessayez dans un instant."

    contexte = {
        "email": email,
        "propositions": propositions,
        "titre": titre,
        "texte": texte,
        "erreur": erreur,
        "historique": lire_l_historique(email),
    }
    return pages.TemplateResponse(request, "accueil.html", contexte)
