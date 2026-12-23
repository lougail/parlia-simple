"""Appeler l'API du modèle, depuis le prototype Streamlit (bloc 2) et l'application (bloc 3).

Deux appels HTTP, dans l'ordre :
1. POST /token pour obtenir un jeton ;
2. POST /predire avec ce jeton, pour recevoir trois ministères.
"""

import os

import requests

DELAI_SECONDES = 10


def url_api() -> str:
    """L'adresse de l'API du modèle, lue dans l'environnement."""
    return os.environ.get("URL_API_MODELE", "http://localhost:8001")


def demander_un_jeton() -> str:
    """Envoie le nom et le mot de passe du service, et rend le jeton reçu."""
    reponse = requests.post(
        f"{url_api()}/token",
        data={
            "username": os.environ["API_UTILISATEUR"],
            "password": os.environ["API_MOT_DE_PASSE"],
        },
        timeout=DELAI_SECONDES,
    )
    reponse.raise_for_status()  # lève une erreur si le code de réponse est 4xx ou 5xx
    return reponse.json()["access_token"]


def proposer_des_ministeres(titre: str, texte: str | None = None) -> list[dict]:
    """Rend les trois ministères proposés pour un titre, et le texte s'il y en a un.

    Par exemple :
    [{"perimetre": "Intérieur", "score": 0.62, "mots": [{"mot": "police", "poids": 0.8}]}, ...]
    """
    jeton = demander_un_jeton()
    reponse = requests.post(
        f"{url_api()}/predire",
        json={"titre": titre, "texte": texte or None},  # un texte vide part comme null
        headers={"Authorization": f"Bearer {jeton}"},
        timeout=DELAI_SECONDES,
    )
    reponse.raise_for_status()
    return reponse.json()["propositions"]
