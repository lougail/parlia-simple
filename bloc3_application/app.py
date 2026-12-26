"""Bloc 3 — L'application web : se connecter, poser une question, voir trois ministères.

Lancement :  uv run --env-file .env uvicorn bloc3_application.app:app --port 8002
Puis ouvrir http://localhost:8002

Les pages HTML sont dans templates/, le style dans static/style.css.
Deux gabarits de base : base_entree.html pour la connexion et la création de
compte, base.html pour les pages où l'on est connecté.
Après la connexion, le navigateur garde un jeton JWT dans un cookie « session ».
L'application ne contient pas le modèle : elle appelle l'API du modèle (bloc 2).

Deux pages pour toute personne connectée. L'accueil (/) propose trois ministères
pour une question écrite, et garde celui que la personne retient. « Interroger les
réponses » (/reponses) répond à une question à partir des réponses publiées des
ministres, avec ses sources : elle appelle le service d'IA de Mistral
(bloc2_service_ia/repondre.py) et ne garde rien.
Un compte y pose 20 questions par heure au plus (commun/limite_de_questions.py).

Après cinq mots de passe faux d'affilée pour un même email, depuis une même
adresse, la connexion est refusée pendant 15 minutes (commun/blocage.py).

Une personne crée elle-même son compte sur la page « Créer un compte »
(/inscription) : il a toujours le rôle « utilisateur ».

Deux rôles : « utilisateur » et « administrateur ». Seul un administrateur
ouvre la page « Administration » (/administration), où il gère les comptes.
Le rôle est lu dans la base à chaque requête, pas dans le jeton : un rôle
changé ou un compte supprimé compte dès la requête suivante.

Le journal dit quand l'application démarre, quand une connexion est refusée,
quand une inscription réussit ou est refusée, quand un compte a posé trop de
questions, quand l'administration est refusée à un compte, quand l'API du modèle
ou le service d'IA est en erreur, quand la base ne répond pas ou refuse une valeur.
Jamais l'email de la personne, ni son texte, ni son mot de passe.
"""

import logging
import math
import os
from collections.abc import Awaitable, Callable
from pathlib import Path

import psycopg
import requests
from fastapi import FastAPI, Form, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from prometheus_client import Counter
from prometheus_fastapi_instrumentator import Instrumentator

from bloc2_service_ia.client_mistral import ErreurServiceIA, ServiceInutilisable
from bloc2_service_ia.configuration import LONGUEUR_MAX_DE_LA_QUESTION, lire_les_perimetres
from bloc2_service_ia.repondre import AucunVecteur, QuestionVide, Resultat, repondre
from bloc3_application.comptes import (
    EMPREINTE_FACTICE,
    ROLES,
    EmailDejaPris,
    changer_le_role,
    creer_un_compte,
    lire_le_role,
    lister_les_comptes,
    mot_de_passe_correct,
    supprimer_un_compte,
    trouver_un_compte,
)
from commun.base_de_donnees import connexion
from commun.blocage import compter_un_essai, noter_un_echec, noter_un_succes
from commun.client_api_modele import proposer_des_ministeres
from commun.journal import configurer_le_journal
from commun.limite_de_questions import QUESTIONS_PAR_HEURE, compter_une_question
from commun.securite import creer_jeton, lire_jeton

configurer_le_journal()
log = logging.getLogger("application")

DOSSIER = Path(__file__).parent
NOM_DU_COOKIE = "session"

# Trois titres à essayer, montrés sur l'accueil tant qu'aucune proposition n'est affichée.
# Un clic envoie le titre par le même formulaire que la saisie (POST /) : il ne passe
# jamais dans l'adresse de la page, que le journal du serveur écrit.
EXEMPLES = (
    "Lutte contre la prolifération du frelon asiatique",
    "Désertification médicale dans les territoires ruraux",
    "Fermeture de classes dans les écoles rurales",
)

# Trois questions à essayer sur la page « Interroger les réponses ». Le 11 décembre 2026,
# chacune a trouvé cinq sources au-dessus du seuil
# (docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md).
EXEMPLES_DE_QUESTIONS = (
    "Fermeture des maternités en zone rurale",
    "Comment lutter contre les déserts médicaux ?",
    "Que fait l'éducation nationale contre le harcèlement scolaire ?",
)
# Le même minimum que le titre de l'accueil. Le maximum vient des réglages du service d'IA.
LONGUEUR_MIN_DE_LA_QUESTION = 5

# Ce que la personne peut retenir : un des 24 périmètres, ou aucun des trois proposés.
AUCUN_DES_TROIS = "Aucun des trois"
CHOIX_POSSIBLES = {*lire_les_perimetres(), AUCUN_DES_TROIS}

# La mesure lue par Prometheus : l'outil aide-t-il ? Les trois valeurs partent de zéro,
# pour s'afficher dans Grafana avant le premier choix.
CHOIX = Counter(
    "parlia_choix_total",
    "Nombre de choix, selon la place du ministère retenu dans les propositions",
    ["place"],
)
for place in ("premier", "deuxième ou troisième", "aucun des trois"):
    CHOIX.labels(place)

# Pas de page /docs : l'application sert des pages, pas une API.
app = FastAPI(title="ParlIA · application", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=DOSSIER / "static"), name="static")
pages = Jinja2Templates(directory=DOSSIER / "templates")
Instrumentator().instrument(app).expose(app)  # ajoute la route /metrics
log.info("Application démarrée")

# Trois consignes données au navigateur, avec chaque page. Seule l'erreur 500 ne les
# a pas : c'est une ligne de texte écrite par le serveur, sans lien ni formulaire.
EN_TETES_DE_SECURITE = {
    # Ne charger que les fichiers de l'application, n'envoyer les formulaires qu'à elle,
    # et ne jamais l'afficher dans le cadre d'un autre site.
    "Content-Security-Policy": "default-src 'self'; form-action 'self'; frame-ancestors 'none'",
    # Croire le type de fichier annoncé, sans le deviner.
    "X-Content-Type-Options": "nosniff",
    # Ne pas dire aux autres sites de quelle page on vient.
    "Referrer-Policy": "same-origin",
}


@app.middleware("http")
async def ajouter_les_en_tetes(
    request: Request, suite: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Laisse la page se préparer, puis ajoute les en-têtes de sécurité à la réponse."""
    reponse = await suite(request)
    reponse.headers.update(EN_TETES_DE_SECURITE)
    return reponse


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


def compte_connecte(request: Request) -> tuple[int, str, str] | None:
    """Rend (id, email, rôle) de la personne connectée, ou None.

    Le cookie dit qui elle est. Le rôle, lui, est lu dans la base à chaque
    requête : un compte supprimé entre-temps est traité comme non connecté.
    """
    email = utilisateur_connecte(request)
    compte = lire_le_role(email) if email else None
    if compte is None:
        return None
    identifiant, role = compte
    return identifiant, email, role


def enregistrer_la_prediction(email: str, titre: str, proposition: dict) -> int | None:
    """Garde la première proposition dans l'historique, et rend son numéro.

    None si le compte vient d'être supprimé : rien n'est alors gardé.
    """
    with connexion() as conn:
        ligne = conn.execute(
            """
            INSERT INTO prediction (utilisateur_id, titre, perimetre_propose, score)
            SELECT id, %s, %s, %s FROM utilisateur WHERE email = %s
            RETURNING id
            """,
            (titre, proposition["perimetre"], proposition["score"], email),
        ).fetchone()
    return ligne[0] if ligne else None


def enregistrer_le_choix(identifiant: int, prediction: int, choix: str) -> str | None:
    """Garde ce que la personne retient, et rend le premier ministère qui était proposé.

    Rend None, sans rien changer, si la question est celle d'un autre compte ou si
    elle a déjà un choix : un seul choix par question.
    """
    with connexion() as conn:
        ligne = conn.execute(
            """
            UPDATE prediction SET perimetre_choisi = %s
            WHERE id = %s AND utilisateur_id = %s AND perimetre_choisi IS NULL
            RETURNING perimetre_propose
            """,
            (choix, prediction, identifiant),
        ).fetchone()
    return ligne[0] if ligne else None


def place_du_choix(propose: str, choix: str) -> str:
    """Dit si la personne a retenu le premier ministère, un des deux autres, ou aucun."""
    if choix == AUCUN_DES_TROIS:
        return "aucun des trois"
    return "premier" if choix == propose else "deuxième ou troisième"


def lire_l_historique(email: str) -> list[tuple]:
    """Les dix dernières questions posées par la personne."""
    with connexion() as conn:
        return conn.execute(
            """
            SELECT p.titre, p.perimetre_propose, p.score, p.perimetre_choisi, p.cree_le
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
def page_de_connexion(request: Request, compte: str | None = None):
    """Affiche le formulaire de connexion.

    Après une inscription, l'adresse est /connexion?compte=cree : la page dit
    alors que le compte est créé.
    """
    message = "Compte créé. Vous pouvez vous connecter." if compte == "cree" else None
    return pages.TemplateResponse(request, "connexion.html", {"erreur": None, "message": message})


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


# Le message d'un email déjà pris, sur la page d'inscription. Il ne dit pas
# que l'email a un compte. Le code de réponse, lui, diffère d'une création
# réussie (400 contre 303) : le frein de cinq envois limite ces essais.
INSCRIPTION_IMPOSSIBLE = "Inscription impossible avec cet email et ce mot de passe."


def page_d_inscription(
    request: Request, email_saisi: str = "", erreur: str | None = None, status_code: int = 200
) -> HTMLResponse:
    """Affiche le formulaire d'inscription, avec l'email déjà tapé et un message s'il y en a un.

    Le mot de passe n'est jamais renvoyé dans la page.
    """
    contexte = {"email_saisi": email_saisi, "erreur": erreur}
    return pages.TemplateResponse(request, "inscription.html", contexte, status_code=status_code)


@app.get("/inscription", response_class=HTMLResponse)
def inscription(request: Request):
    """Affiche le formulaire de création de compte. Déjà connecté : retour à l'accueil."""
    if compte_connecte(request) is not None:
        return RedirectResponse("/", status_code=303)
    return page_d_inscription(request)


@app.post(
    "/inscription",
    response_class=HTMLResponse,
    responses={
        400: {"description": "Email ou mot de passe refusé, ou inscription impossible"},
        429: {"description": "Cinq envois depuis cette adresse : bloqué 15 minutes"},
    },
)
def s_inscrire(
    request: Request,
    email: str = Form(""),
    mot_de_passe: str = Form(""),
    confirmation: str = Form(""),
):
    """Crée un compte avec le rôle « utilisateur », puis renvoie vers la connexion.

    Le rôle n'est pas lu dans le formulaire : un champ « role » ajouté à la
    main n'a aucun effet. Un refus réaffiche la page avec un message et le
    code 400. Déjà connecté : retour à l'accueil, sans rien créer.

    Chaque envoi, réussi ou non, compte pour l'adresse de l'appelant : après
    cinq envois, la réponse est 429 pendant 15 minutes, sans lire la base.
    """
    adresse = request.client.host if request.client else "inconnue"
    # Le même compteur que la connexion, mais avec l'identifiant « inscription » :
    # les deux comptes ne se mélangent pas. Il n'est jamais remis à zéro par un
    # succès : il freine aussi celui qui teste des emails pour savoir s'ils ont un compte.
    attente = compter_un_essai(adresse, "inscription")
    if attente > 0:
        log.warning("Inscription refusée : adresse bloquée après trop d'envois")
        minutes = math.ceil(attente / 60)
        erreur = f"Trop d'essais. Réessayez dans {minutes} minute{'s' if minutes > 1 else ''}."
        return pages.TemplateResponse(
            request,
            "inscription.html",
            {"email_saisi": email, "erreur": erreur},
            status_code=429,
            headers={"Retry-After": str(attente)},  # le nombre de secondes à attendre
        )
    # Au cinquième envoi, le journal dit que le blocage commence.
    noter_un_echec(adresse, "inscription")
    if compte_connecte(request) is not None:
        return RedirectResponse("/", status_code=303)
    if mot_de_passe != confirmation:
        erreur = "Les deux mots de passe ne sont pas les mêmes."
    else:
        try:
            identifiant = creer_un_compte(email, mot_de_passe, "utilisateur")
        except EmailDejaPris:
            erreur = INSCRIPTION_IMPOSSIBLE
        except ValueError as refus:
            erreur = str(refus)
        else:
            log.info("Inscription réussie : compte %s créé", identifiant)
            return RedirectResponse("/connexion?compte=cree", status_code=303)
    # Ces messages ne contiennent ni l'email ni le mot de passe.
    log.warning("Inscription refusée : %s", erreur)
    return page_d_inscription(request, email_saisi=email, erreur=erreur, status_code=400)


def contexte_de_l_accueil(
    email: str,
    role: str,
    titre: str = "",
    texte: str = "",
    propositions: list[dict] | None = None,
    erreur: str | None = None,
    prediction: int | None = None,
    message: str | None = None,
) -> dict:
    """Ce que la page d'accueil affiche : le formulaire, le résultat et l'historique."""
    return {
        "email": email,
        "administrateur": role == "administrateur",  # le lien « Administration » du menu
        "propositions": propositions,
        "prediction": prediction,  # le numéro de la question, pour enregistrer le choix
        "aucun_des_trois": AUCUN_DES_TROIS,
        "message": message,
        "titre": titre,
        "texte": texte,
        "erreur": erreur,
        "exemples": EXEMPLES,
        "historique": lire_l_historique(email),
    }


@app.get("/", response_class=HTMLResponse)
def accueil(request: Request, choix: str | None = None):
    """La page principale : le formulaire, trois titres à essayer et l'historique.

    Après un choix, l'adresse est /?choix=enregistre : la page le confirme.
    """
    compte = compte_connecte(request)
    if compte is None:
        return RedirectResponse("/connexion", status_code=303)
    _, email, role = compte
    message = "Votre choix est enregistré." if choix == "enregistre" else None
    contexte = contexte_de_l_accueil(email, role, message=message)
    return pages.TemplateResponse(request, "accueil.html", contexte)


@app.post("/", response_class=HTMLResponse)
def poser_une_question(request: Request, titre: str = Form(...), texte: str = Form("")):
    """Envoie le titre, et le texte s'il y en a un, à l'API du modèle.

    Puis affiche les trois ministères proposés. Seul le titre est gardé dans
    l'historique : le texte ne sert qu'à la proposition.
    """
    compte = compte_connecte(request)
    if compte is None:
        return RedirectResponse("/connexion", status_code=303)
    _, email, role = compte

    # Le navigateur envoie chaque retour à la ligne en deux caractères (\r\n) : on n'en garde qu'un.
    titre, texte = titre.strip(), texte.replace("\r\n", "\n").strip()
    propositions, prediction, erreur, code = None, None, None, 200
    if not 5 <= len(titre) <= 500:
        code, erreur = 400, "Le titre doit faire entre 5 et 500 caractères."
    elif len(texte) > 10_000:
        code, erreur = 400, "Le texte doit faire 10 000 caractères au plus."
    else:
        try:
            propositions = proposer_des_ministeres(titre, texte)
            prediction = enregistrer_la_prediction(email, titre, propositions[0])
        except requests.RequestException as panne:
            # Le message de requests dit l'adresse et le code (par exemple 503), pas la question.
            log.error("Appel à l'API du modèle en erreur : %s", panne)
            code = 503  # l'alerte ErreursServeur compte les 5xx
            erreur = "Le service de proposition est indisponible. Réessayez dans un instant."
    contexte = contexte_de_l_accueil(email, role, titre, texte, propositions, erreur, prediction)
    return pages.TemplateResponse(request, "accueil.html", contexte, status_code=code)


@app.post(
    "/choix",
    response_class=HTMLResponse,
    responses={
        400: {"description": "Ministère hors de la liste"},
        409: {"description": "Question qui a déjà un choix, ou d'un autre compte"},
    },
)
def retenir_un_ministere(request: Request, prediction: int = Form(...), choix: str = Form(...)):
    """Garde le ministère que la personne retient, puis revient à l'accueil."""
    compte = compte_connecte(request)
    if compte is None:
        return RedirectResponse("/connexion", status_code=303)
    identifiant, email, role = compte
    if choix not in CHOIX_POSSIBLES:
        code, erreur = 400, "Ce ministère n'est pas dans la liste."
    else:
        propose = enregistrer_le_choix(identifiant, prediction, choix)
        if propose is not None:
            CHOIX.labels(place_du_choix(propose, choix)).inc()
            return RedirectResponse("/?choix=enregistre", status_code=303)
        code, erreur = 409, "Cette question a déjà un choix, ou n'est pas dans votre historique."
    contexte = contexte_de_l_accueil(email, role, erreur=erreur)
    return pages.TemplateResponse(request, "accueil.html", contexte, status_code=code)


def page_des_reponses(
    request: Request,
    email: str,
    role: str,
    question: str = "",
    resultat: Resultat | None = None,
    erreur: str | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    """Affiche le formulaire, puis la réponse et ses sources, ou un message d'erreur."""
    contexte = {
        "email": email,
        "administrateur": role == "administrateur",
        "question": question,
        "resultat": resultat,
        "erreur": erreur,
        "exemples": EXEMPLES_DE_QUESTIONS,
        "longueur_min": LONGUEUR_MIN_DE_LA_QUESTION,
        "longueur_max": LONGUEUR_MAX_DE_LA_QUESTION,
        "questions_par_heure": QUESTIONS_PAR_HEURE,
    }
    return pages.TemplateResponse(request, "reponses.html", contexte, status_code=status_code)


@app.get("/reponses", response_class=HTMLResponse)
def reponses(request: Request):
    """La page « Interroger les réponses des ministres », avant toute question."""
    compte = compte_connecte(request)
    if compte is None:
        return RedirectResponse("/connexion", status_code=303)
    _, email, role = compte
    return page_des_reponses(request, email, role)


@app.post(
    "/reponses",
    response_class=HTMLResponse,
    responses={
        400: {"description": "Question vide, trop courte ou trop longue"},
        429: {"description": "Trop de questions posées par ce compte en une heure"},
        503: {"description": "Service d'IA indisponible, ou vecteurs pas encore calculés"},
    },
)
def interroger_les_reponses(request: Request, question: str = Form("")):
    """Cherche une réponse dans les réponses publiées des ministres, et l'affiche avec ses sources.

    La question part chez Mistral. Ni elle ni la réponse ne sont gardées, et le
    journal ne les écrit pas. Au-delà de 20 questions en une heure pour un même
    compte, la réponse est 429 et rien ne part chez Mistral.
    """
    compte = compte_connecte(request)
    if compte is None:
        return RedirectResponse("/connexion", status_code=303)
    identifiant, email, role = compte

    # Le navigateur envoie chaque retour à la ligne en deux caractères (\r\n) : on n'en garde qu'un.
    question = question.replace("\r\n", "\n").strip()
    resultat, erreur, code = None, None, 200
    if not LONGUEUR_MIN_DE_LA_QUESTION <= len(question) <= LONGUEUR_MAX_DE_LA_QUESTION:
        code = 400
        erreur = (
            f"La question doit faire entre {LONGUEUR_MIN_DE_LA_QUESTION} "
            f"et {LONGUEUR_MAX_DE_LA_QUESTION} caractères."
        )
    elif not compter_une_question(identifiant):
        log.warning("Question refusée : un compte a atteint la limite par heure")
        code = 429
        erreur = (
            f"Vous avez posé {QUESTIONS_PAR_HEURE} questions en une heure. Réessayez plus tard."
        )
    else:
        try:
            resultat = repondre(question)
        except QuestionVide:
            code, erreur = 400, "La question est vide."
        except AucunVecteur as manque:
            log.error("Recherche dans les réponses impossible : %s", manque)
            code = 503
            erreur = (
                "La recherche n'est pas encore prête : les questions du Sénat n'ont pas "
                "été préparées. Prévenez un administrateur."
            )
        except ServiceInutilisable as refus:  # clé absente ou refusée, crédit épuisé
            log.error("Service d'IA inutilisable : %s", refus)
            code = 503
            erreur = (
                "Le service d'IA n'est pas accessible : sa clé manque ou il refuse les "
                "demandes. Prévenez un administrateur."
            )
        except ErreurServiceIA as panne:
            # Le message dit le code ou le type de l'erreur, jamais la question.
            log.error("Appel au service d'IA en erreur : %s", panne)
            code = 503
            erreur = "Le service d'IA est indisponible. Réessayez dans un instant."
    return page_des_reponses(request, email, role, question, resultat, erreur, code)


def controler_l_administrateur(request: Request) -> tuple[int, str] | Response:
    """Rend (id, email) de l'administrateur connecté, ou la réponse qui refuse l'accès.

    Non connecté : retour à la page de connexion. Connecté sans être
    administrateur : une page 403 « Accès refusé ».
    """
    compte = compte_connecte(request)
    if compte is None:
        return RedirectResponse("/connexion", status_code=303)
    identifiant, email, role = compte
    if role != "administrateur":
        log.warning(
            "Administration refusée au compte %s : il n'est pas administrateur", identifiant
        )
        contexte = {"email": email, "administrateur": False}
        return pages.TemplateResponse(request, "interdit.html", contexte, status_code=403)
    return identifiant, email


def page_d_administration(
    request: Request,
    mon_identifiant: int,
    mon_email: str,
    message: str | None = None,
    erreur: str | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    """Affiche la liste des comptes et le formulaire de création, avec un message s'il y en a un."""
    contexte = {
        "email": mon_email,
        "administrateur": True,
        "mon_identifiant": mon_identifiant,  # pas de bouton « Supprimer » sur son propre compte
        "comptes": lister_les_comptes(),
        "roles": ROLES,
        "message": message,
        "erreur": erreur,
    }
    return pages.TemplateResponse(request, "administration.html", contexte, status_code=status_code)


@app.get(
    "/administration",
    response_class=HTMLResponse,
    responses={403: {"description": "Le compte connecté n'est pas administrateur"}},
)
def administration(request: Request):
    """La page d'administration : les comptes, réservée aux administrateurs."""
    acces = controler_l_administrateur(request)
    if isinstance(acces, Response):
        return acces
    mon_identifiant, mon_email = acces
    return page_d_administration(request, mon_identifiant, mon_email)


@app.post(
    "/administration/comptes",
    response_class=HTMLResponse,
    responses={
        400: {"description": "Email, mot de passe ou rôle refusé"},
        403: {"description": "Le compte connecté n'est pas administrateur"},
    },
)
def creer_un_compte_depuis_l_administration(
    request: Request,
    email: str = Form(...),
    mot_de_passe: str = Form(...),
    role: str = Form(...),
):
    """Crée un compte avec l'email, le mot de passe et le rôle donnés."""
    acces = controler_l_administrateur(request)
    if isinstance(acces, Response):
        return acces
    mon_identifiant, mon_email = acces
    try:
        creer_un_compte(email, mot_de_passe, role)
    except ValueError as refus:
        return page_d_administration(
            request, mon_identifiant, mon_email, erreur=str(refus), status_code=400
        )
    return page_d_administration(request, mon_identifiant, mon_email, message="Compte créé.")


@app.post(
    "/administration/comptes/{identifiant}/role",
    response_class=HTMLResponse,
    responses={
        400: {"description": "Rôle inconnu, ou dernier administrateur"},
        403: {"description": "Le compte connecté n'est pas administrateur"},
        404: {"description": "Compte introuvable"},
    },
)
def changer_le_role_d_un_compte(request: Request, identifiant: int, role: str = Form(...)):
    """Donne un nouveau rôle à un compte."""
    acces = controler_l_administrateur(request)
    if isinstance(acces, Response):
        return acces
    mon_identifiant, mon_email = acces
    try:
        changer_le_role(identifiant, role)
    except LookupError as absent:
        return page_d_administration(
            request, mon_identifiant, mon_email, erreur=str(absent), status_code=404
        )
    except ValueError as refus:
        return page_d_administration(
            request, mon_identifiant, mon_email, erreur=str(refus), status_code=400
        )
    if identifiant == mon_identifiant and role != "administrateur":
        # L'administrateur vient de se retirer son rôle : la page ne lui est plus ouverte.
        return RedirectResponse("/", status_code=303)
    return page_d_administration(request, mon_identifiant, mon_email, message="Rôle changé.")


@app.post(
    "/administration/comptes/{identifiant}/suppression",
    response_class=HTMLResponse,
    responses={
        400: {"description": "Son propre compte, ou dernier administrateur"},
        403: {"description": "Le compte connecté n'est pas administrateur"},
        404: {"description": "Compte introuvable"},
    },
)
def supprimer_un_compte_depuis_l_administration(request: Request, identifiant: int):
    """Supprime un compte et son historique."""
    acces = controler_l_administrateur(request)
    if isinstance(acces, Response):
        return acces
    mon_identifiant, mon_email = acces
    try:
        supprimer_un_compte(identifiant, demandeur=mon_identifiant)
    except LookupError as absent:
        return page_d_administration(
            request, mon_identifiant, mon_email, erreur=str(absent), status_code=404
        )
    except ValueError as refus:
        return page_d_administration(
            request, mon_identifiant, mon_email, erreur=str(refus), status_code=400
        )
    return page_d_administration(request, mon_identifiant, mon_email, message="Compte supprimé.")


@app.exception_handler(psycopg.DataError)
def valeur_refusee(request: Request, erreur: psycopg.DataError) -> PlainTextResponse:
    """La base refuse une valeur reçue, par exemple le caractère nul : la réponse est 400."""
    # Le type de l'erreur seul : son message peut répéter ce que la personne a tapé.
    log.warning("Valeur refusée par la base sur %s (%s)", request.url.path, type(erreur).__name__)
    return PlainTextResponse("La demande contient un caractère interdit.", 400)
