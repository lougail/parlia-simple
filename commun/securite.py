"""La sécurité des API : un jeton JWT.

Le parcours d'un client, en quatre temps :
1. il envoie son nom et son mot de passe à POST /token ;
2. si c'est bon, l'API lui rend un jeton signé, valable 30 minutes ;
3. il met ce jeton dans l'en-tête de chaque appel :
   « Authorization: Bearer <jeton> » ;
4. avant de répondre, l'API vérifie la signature et la date du jeton.

Sans jeton valable, l'API répond 401. Le secret qui signe les jetons est lu
dans la variable JWT_SECRET : celui qui ne le connaît pas ne peut pas
fabriquer un faux jeton.

Après cinq mots de passe faux d'affilée pour un même nom, depuis une même
adresse, POST /token répond 429 pendant 15 minutes, même avec le bon mot de
passe (commun/blocage.py).

Chaque jeton dit aussi à qui il est destiné (« aud », l'audience) : « api »
pour les API, « application » pour le cookie de l'application web. Un cookie
copié depuis le navigateur ne peut donc pas servir à appeler les API.
"""

import logging
import os
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

from commun.blocage import compter_un_essai, noter_un_echec, noter_un_succes

log = logging.getLogger("securite")

ALGORITHME = "HS256"
DUREE_DU_JETON = timedelta(minutes=30)

# Dit à FastAPI où chercher le jeton, et ajoute le bouton « Authorize » dans /docs.
schema_oauth2 = OAuth2PasswordBearer(tokenUrl="token")

# Les routes de ce fichier, que chaque API ajoute avec app.include_router(router).
router = APIRouter(tags=["sécurité"])


def creer_jeton(utilisateur: str, audience: str = "api") -> str:
    """Fabrique un jeton signé, au nom de l'utilisateur, valable 30 minutes."""
    contenu = {
        "sub": utilisateur,  # « sub » veut dire « subject » : à qui appartient le jeton
        "aud": audience,  # à qui il est destiné : « api » ou « application »
        "exp": datetime.now(UTC) + DUREE_DU_JETON,  # la date d'expiration
    }
    return jwt.encode(contenu, os.environ["JWT_SECRET"], algorithm=ALGORITHME)


def lire_jeton(jeton: str, audience: str = "api") -> str | None:
    """Rend le nom de l'utilisateur si le jeton est valable, sinon None.

    Un jeton est refusé s'il est expiré, abîmé, signé avec un autre secret,
    destiné à une autre audience, ou s'il lui manque « sub » ou « exp ».
    """
    try:
        contenu = jwt.decode(
            jeton,
            os.environ["JWT_SECRET"],
            algorithms=[ALGORITHME],
            audience=audience,
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None
    return contenu["sub"]


def verifier_jeton(jeton: str = Depends(schema_oauth2)) -> str:
    """À mettre dans une route pour la protéger : sans jeton valable, réponse 401."""
    utilisateur = lire_jeton(jeton)
    if utilisateur is None:
        raise HTTPException(
            status_code=401,
            detail="Jeton absent, invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return utilisateur


def memes_textes(a: str, b: str) -> bool:
    """Compare deux textes en un temps constant.

    Un « == » s'arrête à la première lettre différente : en mesurant le temps
    de réponse, un attaquant pourrait deviner le mot de passe lettre par lettre.
    """
    return secrets.compare_digest(a.encode(), b.encode())


@router.post(
    "/token",
    responses={429: {"description": "Cinq échecs d'affilée pour ce nom : bloqué 15 minutes"}},
)
def obtenir_un_jeton(request: Request, formulaire: OAuth2PasswordRequestForm = Depends()) -> dict:
    """Échange le nom et le mot de passe du client contre un jeton.

    Après cinq échecs d'affilée pour un même nom, depuis une même adresse, la
    réponse est 429 pendant 15 minutes, même avec le bon mot de passe.
    """
    adresse = request.client.host if request.client else "inconnue"
    # L'essai est compté avant la vérification : des essais envoyés en même temps
    # ne passent pas tous le contrôle.
    attente = compter_un_essai(adresse, formulaire.username)
    if attente > 0:
        log.warning("Demande de jeton refusée : nom bloqué après trop d'échecs")
        raise HTTPException(
            status_code=429,
            detail="Trop d'échecs pour ce nom. Réessayez plus tard.",
            headers={"Retry-After": str(attente)},  # le nombre de secondes à attendre
        )
    bon_nom = memes_textes(formulaire.username, os.environ["API_UTILISATEUR"])
    bon_mot_de_passe = memes_textes(formulaire.password, os.environ["API_MOT_DE_PASSE"])
    if not (bon_nom and bon_mot_de_passe):
        # Ni le nom essayé ni le mot de passe : seulement le fait qu'un essai a échoué.
        log.warning("Demande de jeton refusée : nom ou mot de passe incorrect")
        noter_un_echec(adresse, formulaire.username)
        raise HTTPException(status_code=401, detail="Nom ou mot de passe incorrect")
    noter_un_succes(adresse, formulaire.username)
    # « bearer » : un type de jeton (OAuth2), pas un mot de passe. « nosec » le dit à bandit.
    return {"access_token": creer_jeton(formulaire.username), "token_type": "bearer"}  # nosec B105
