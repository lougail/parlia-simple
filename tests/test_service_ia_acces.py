"""Tests de la vérification de l'accès au service d'IA (bloc 2), sans réseau.

requests.get est remplacé par une fausse fonction, et la clé est une valeur d'essai.
"""

import sys

import pytest
import requests

from bloc2_service_ia import verifier_l_acces
from bloc2_service_ia.client_mistral import ErreurServiceIA, ServiceInutilisable


class FausseReponse:
    """Imite la réponse de requests.get, sans passer par Internet."""

    def __init__(self, statut=200, donnees=None):
        self.status_code = statut
        self._donnees = donnees

    def json(self):
        if self._donnees is None:
            raise ValueError("pas du JSON")
        return self._donnees


def simuler(monkeypatch, reponse):
    """Remplace requests.get. Rend la liste des appels reçus."""
    appels = []

    def faux_get(adresse, **options):
        appels.append({"adresse": adresse, **options})
        if isinstance(reponse, Exception):
            raise reponse
        return reponse

    monkeypatch.setattr(verifier_l_acces.requests, "get", faux_get)
    return appels


@pytest.fixture(autouse=True)
def cle_d_essai(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-de-test")


def test_acces_verifie(monkeypatch, caplog):
    liste = {
        "data": [
            {"id": "mistral-small-2603", "aliases": []},
            {"id": "mistral-embed-2312"},
            {"id": "autre"},
        ]
    }
    appels = simuler(monkeypatch, FausseReponse(200, liste))
    caplog.set_level("INFO")
    verifier_l_acces.verifier_l_acces()
    assert appels[0]["adresse"] == "https://api.eu.mistral.ai/v1/models"
    assert appels[0]["headers"] == {"Authorization": "Bearer cle-de-test"}
    assert "Accès vérifié" in caplog.text
    assert "cle-de-test" not in caplog.text


def test_le_modele_trouve_par_un_autre_nom(monkeypatch):
    liste = {
        "data": [
            {"id": "mistral-small-latest", "aliases": ["mistral-small-2603"]},
            {"id": "mistral-embed", "aliases": ["mistral-embed-2312"]},
        ]
    }
    simuler(monkeypatch, FausseReponse(200, liste))
    verifier_l_acces.verifier_l_acces()


def test_le_modele_d_embeddings_absent_d_europe(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, {"data": [{"id": "mistral-small-2603"}]}))
    with pytest.raises(ErreurServiceIA, match="mistral-embed-2312"):
        verifier_l_acces.verifier_l_acces()


def test_le_modele_absent_d_europe(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, {"data": [{"id": "mistral-large-4-0"}]}))
    with pytest.raises(ErreurServiceIA, match="mistral-small-2603"):
        verifier_l_acces.verifier_l_acces()


def test_une_liste_vide(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, {"data": []}))
    with pytest.raises(ErreurServiceIA):
        verifier_l_acces.verifier_l_acces()


@pytest.mark.parametrize("donnees", [None, {"autre": []}, ["x"], {"data": ["x"]}])
def test_une_liste_illisible(monkeypatch, donnees):
    simuler(monkeypatch, FausseReponse(200, donnees))
    with pytest.raises(ErreurServiceIA, match="illisible"):
        verifier_l_acces.verifier_l_acces()


@pytest.mark.parametrize("code", [401, 403, 404])
def test_la_cle_refusee(monkeypatch, code):
    simuler(monkeypatch, FausseReponse(code))
    with pytest.raises(ServiceInutilisable, match=str(code)):
        verifier_l_acces.verifier_l_acces()


def test_erreur_reseau(monkeypatch):
    simuler(monkeypatch, requests.ConnectionError("réseau coupé"))
    with pytest.raises(ErreurServiceIA, match="ConnectionError"):
        verifier_l_acces.verifier_l_acces()


def test_sans_cle_on_n_appelle_pas(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY")
    appels = simuler(monkeypatch, FausseReponse(200, {"data": []}))
    with pytest.raises(ErreurServiceIA, match="MISTRAL_API_KEY"):
        verifier_l_acces.verifier_l_acces()
    assert appels == []


def test_main_sort_en_erreur(monkeypatch):
    simuler(monkeypatch, FausseReponse(401))
    monkeypatch.setattr(sys, "argv", ["verifier_l_acces"])
    with pytest.raises(SystemExit) as sortie:
        verifier_l_acces.main()
    assert sortie.value.code == 1


def test_main_reussit(monkeypatch):
    liste = {"data": [{"id": "mistral-small-2603"}, {"id": "mistral-embed-2312"}]}
    simuler(monkeypatch, FausseReponse(200, liste))
    verifier_l_acces.main()
