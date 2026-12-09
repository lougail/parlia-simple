"""Tests du client de l'API du modèle, sans réseau : les appels HTTP sont simulés."""

import pytest
import requests
from fastapi.testclient import TestClient

from bloc2_modele import api_modele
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

    def faux_post(url, **kwargs):
        appels.append(url)
        if url.endswith("/token"):
            return FausseReponse({"access_token": "jeton-123"})
        assert kwargs["headers"] == {"Authorization": "Bearer jeton-123"}
        return FausseReponse({"propositions": [{"perimetre": "Culture", "score": 0.9}]})

    monkeypatch.setenv("URL_API_MODELE", "http://api")
    monkeypatch.setattr(client_api_modele.requests, "post", faux_post)
    assert client_api_modele.proposer_des_ministeres("Un titre") == [
        {"perimetre": "Culture", "score": 0.9}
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


def test_l_application_ne_se_bloque_pas_elle_meme(monkeypatch):
    """Le client demande un jeton neuf à chaque appel, à la vraie route /token.

    Avec le bon mot de passe, vingt appels de suite passent : le blocage ne
    compte que les échecs. Et quatre essais faux d'un intrus, entre deux
    appels, sont effacés par l'appel réussi qui suit : c'est la règle (un
    succès remet le compteur à zéro), et c'est aussi une limite connue,
    écrite dans docs/securite-owasp.md.
    """
    api = TestClient(api_modele.app)
    statuts = []

    def post_vers_l_api(url, **kwargs):
        kwargs.pop("timeout")
        reponse = api.post(url.removeprefix("http://api"), **kwargs)
        statuts.append(reponse.status_code)
        if url.endswith("/predire"):  # le modèle n'est pas le sujet de ce test
            return FausseReponse({"propositions": []})
        return reponse

    monkeypatch.setenv("URL_API_MODELE", "http://api")
    monkeypatch.setattr(client_api_modele.requests, "post", post_vers_l_api)
    for _ in range(20):
        for _ in range(4):
            api.post("/token", data={"username": "testeur", "password": "faux"})
        client_api_modele.proposer_des_ministeres("Fermeture de la gare")
    assert 429 not in statuts
    assert statuts.count(200) >= 20  # les vingt jetons ont été donnés
