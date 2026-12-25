"""Tests du client de l'API du modèle, sans réseau.

Certains tests simulent les réponses de l'API. Les autres font parler le client
à la vraie API, lancée dans le même programme que le test.
"""

import pytest
import requests
from fastapi.testclient import TestClient
from httpx import HTTPStatusError

from bloc2_modele import api_modele, entrainer
from commun import client_api_modele


class FausseReponse:
    def __init__(self, contenu, statut=200):
        self._contenu = contenu
        self.status_code = statut

    def json(self):
        return self._contenu

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"Erreur {self.status_code}")


def test_proposer_des_ministeres(monkeypatch):
    appels = []
    mots = [{"mot": "musée", "poids": 0.8}]

    def faux_post(url, **kwargs):
        appels.append(url)
        if url.endswith("/token"):
            return FausseReponse({"access_token": "jeton-123"})
        assert kwargs["headers"] == {"Authorization": "Bearer jeton-123"}
        return FausseReponse(
            {"propositions": [{"perimetre": "Culture", "score": 0.9, "mots": mots}]}
        )

    monkeypatch.setenv("URL_API_MODELE", "http://api")
    monkeypatch.setattr(client_api_modele.requests, "post", faux_post)
    assert client_api_modele.proposer_des_ministeres("Un titre") == [
        {"perimetre": "Culture", "score": 0.9, "mots": mots}
    ]
    assert appels == ["http://api/token", "http://api/predire"]


def test_proposer_des_ministeres_envoie_le_texte(monkeypatch):
    envoyes = []

    def faux_post(url, **kwargs):
        if url.endswith("/token"):
            return FausseReponse({"access_token": "jeton-123"})
        envoyes.append(kwargs["json"])
        return FausseReponse({"propositions": []})

    monkeypatch.setattr(client_api_modele.requests, "post", faux_post)
    client_api_modele.proposer_des_ministeres("Un titre", "Un texte")
    client_api_modele.proposer_des_ministeres("Un titre", "")
    client_api_modele.proposer_des_ministeres("Un titre")
    assert envoyes == [
        {"titre": "Un titre", "texte": "Un texte"},
        {"titre": "Un titre", "texte": None},  # un texte vide part comme null
        {"titre": "Un titre", "texte": None},
    ]


def test_proposer_des_ministeres_quand_le_reseau_tombe(monkeypatch):
    def panne(url, **kwargs):
        raise requests.ConnectionError("pas de réseau")

    monkeypatch.setattr(client_api_modele.requests, "post", panne)
    with pytest.raises(requests.ConnectionError):
        client_api_modele.proposer_des_ministeres("Un titre")


def test_mauvais_mot_de_passe_du_service(monkeypatch):
    monkeypatch.setattr(
        client_api_modele.requests, "post", lambda url, **kwargs: FausseReponse({}, statut=401)
    )
    with pytest.raises(requests.HTTPError):
        client_api_modele.proposer_des_ministeres("Un titre")


def test_un_intrus_n_enferme_pas_l_application(monkeypatch):
    """Le client demande un jeton neuf à chaque appel, à la vraie route /token.

    Entre deux appels de l'application, un intrus essaie quatre mots de passe
    faux avec le nom du compte de service, depuis une autre adresse. Il se
    bloque lui-même au cinquième ; l'application, elle, reçoit ses vingt
    jetons, et ses succès ne remettent pas le compteur de l'intrus à zéro.
    """
    api = TestClient(api_modele.app)
    intrus = TestClient(api_modele.app, client=("192.0.2.66", 50000))
    codes_de_l_application, codes_de_l_intrus = [], []

    def post_vers_l_api(url, **kwargs):
        if url.endswith("/predire"):  # le modèle n'est pas le sujet de ce test
            return FausseReponse({"propositions": []})
        kwargs.pop("timeout")
        reponse = api.post(url.removeprefix("http://api"), **kwargs)
        codes_de_l_application.append(reponse.status_code)
        return reponse

    monkeypatch.setenv("URL_API_MODELE", "http://api")
    monkeypatch.setattr(client_api_modele.requests, "post", post_vers_l_api)
    for _ in range(20):
        for _ in range(4):
            faux = {"username": "testeur", "password": "faux"}
            codes_de_l_intrus.append(intrus.post("/token", data=faux).status_code)
        client_api_modele.proposer_des_ministeres("Fermeture de la gare")
    assert codes_de_l_application == [200] * 20  # les vingt jetons ont été donnés
    assert codes_de_l_intrus == [401] * 5 + [429] * 75


@pytest.fixture
def vraie_api(petits_exemples, monkeypatch):
    """Branche le client sur la vraie API, avec un petit modèle entraîné pour le test."""
    modele = entrainer.creer_le_modele().fit(
        petits_exemples["document"], petits_exemples["perimetre"]
    )
    monkeypatch.setattr(api_modele, "modele", modele)
    api = TestClient(api_modele.app)

    def post_vers_l_api(url, timeout, **contenu):
        return api.post(url.removeprefix("http://api"), **contenu)

    monkeypatch.setenv("URL_API_MODELE", "http://api")
    monkeypatch.setattr(client_api_modele.requests, "post", post_vers_l_api)


def test_le_client_et_la_vraie_api_se_comprennent(vraie_api):
    """Le jeton de POST /token ouvre POST /predire, qui rend trois périmètres."""
    propositions = client_api_modele.proposer_des_ministeres("Police municipale")
    assert len(propositions) == 3
    assert propositions[0]["perimetre"] == "Intérieur"
    assert 0 < propositions[0]["score"] <= 1


def test_la_vraie_api_lit_aussi_le_texte(vraie_api):
    # « gendarmerie » n'est que dans le texte : s'il a compté, c'est que l'API l'a lu.
    propositions = client_api_modele.proposer_des_ministeres(
        "Police municipale", "La gendarmerie manque d'effectifs."
    )
    assert "gendarmerie" in [mot["mot"] for mot in propositions[0]["mots"]]


def test_la_vraie_api_refuse_un_mauvais_mot_de_passe(vraie_api, monkeypatch):
    # Seul le client est trompé : l'API attend toujours le bon mot de passe.
    envoyer = client_api_modele.requests.post

    def avec_un_faux_mot_de_passe(url, **contenu):
        contenu["data"] = {"username": "testeur", "password": "faux"}
        return envoyer(url, **contenu)

    monkeypatch.setattr(client_api_modele.requests, "post", avec_un_faux_mot_de_passe)
    # Le client de test lève HTTPStatusError là où requests lèverait HTTPError.
    with pytest.raises(HTTPStatusError, match="401"):
        client_api_modele.proposer_des_ministeres("Police municipale")
