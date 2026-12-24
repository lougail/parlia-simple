"""Tests du journal des trois services : il dit ce qui se passe, jamais ce que la personne écrit."""

import logging

import psycopg
import pytest
import requests
from fastapi.testclient import TestClient

from bloc1_donnees import api_donnees
from bloc2_modele import api_modele, entrainer
from bloc3_application import app as application
from commun import journal
from commun.securite import creer_jeton

TITRE_SECRET = "Titre que le journal ne doit jamais montrer"


def entete():
    return {"Authorization": f"Bearer {creer_jeton('testeur')}"}


def test_configurer_le_journal_donne_l_heure_le_niveau_et_le_nom(monkeypatch):
    reglages = {}
    monkeypatch.setattr(logging, "basicConfig", lambda **kwargs: reglages.update(kwargs))
    journal.configurer_le_journal()
    assert reglages == {
        "level": logging.INFO,
        "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
    }


@pytest.fixture
def petit_modele(petits_exemples, monkeypatch):
    modele = entrainer.creer_le_modele().fit(
        petits_exemples["document"], petits_exemples["perimetre"]
    )
    monkeypatch.setattr(api_modele, "modele", modele)


def test_une_prediction_est_journalisee_sans_le_titre(petit_modele, caplog):
    client = TestClient(api_modele.app)
    with caplog.at_level("INFO", logger="api_modele"):
        client.post("/predire", json={"titre": TITRE_SECRET + " musée"}, headers=entete())
    assert "Prédiction : " in caplog.text
    assert "score" in caplog.text
    assert TITRE_SECRET not in caplog.text


def test_une_prediction_sans_modele_est_journalisee(monkeypatch, caplog):
    monkeypatch.setattr(api_modele, "modele", None)
    with caplog.at_level("ERROR", logger="api_modele"):
        TestClient(api_modele.app).post("/predire", json={"titre": TITRE_SECRET}, headers=entete())
    assert "le modèle n'est pas chargé" in caplog.text


def test_l_api_de_donnees_sans_base_repond_503_et_le_journalise(monkeypatch, caplog):
    def panne(limite, perimetre, decalage):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(api_donnees, "lire_questions", panne)
    client = TestClient(api_donnees.app, raise_server_exceptions=False)
    with caplog.at_level("ERROR", logger="api_donnees"):
        reponse = client.get("/questions", headers=entete())
    assert reponse.status_code == 503
    assert "Connexion à la base impossible sur /questions" in caplog.text
    # Le message de psycopg peut contenir un morceau de DATABASE_URL : il ne va pas au journal.
    assert "connection refused" not in caplog.text


def test_un_jeton_refuse_est_journalise_sans_le_nom_essaye(caplog):
    client = TestClient(api_donnees.app)
    with caplog.at_level("WARNING", logger="securite"):
        client.post("/token", data={"username": "intrus-secret", "password": "mauvais"})
    assert "Demande de jeton refusée" in caplog.text
    assert "intrus-secret" not in caplog.text
    assert "mauvais" not in caplog.text


def test_un_nom_bloque_est_journalise_sans_le_nom_ni_le_mot_de_passe(caplog):
    client = TestClient(api_donnees.app)
    with caplog.at_level("WARNING"):
        for _ in range(6):
            client.post("/token", data={"username": "intrus-secret", "password": "mauvais"})
    assert caplog.text.count("Demande de jeton refusée : nom ou mot de passe incorrect") == 5
    assert caplog.text.count("Identifiant bloqué pour 15 minutes après 5 échecs d'affilée") == 1
    assert caplog.text.count("Demande de jeton refusée : nom bloqué après trop d'échecs") == 1
    assert "intrus-secret" not in caplog.text
    assert "mauvais" not in caplog.text


def test_une_connexion_refusee_est_journalisee_sans_l_email_ni_le_mot_de_passe(monkeypatch, caplog):
    monkeypatch.setattr(application, "trouver_un_compte", lambda email: None)
    client = TestClient(application.app)
    formulaire = {"email": "louis@exemple.fr", "mot_de_passe": "mot-de-passe-essaye"}
    with caplog.at_level("WARNING"):
        for _ in range(6):
            client.post("/connexion", data=formulaire)
    assert caplog.text.count("Connexion refusée : email ou mot de passe incorrect") == 5
    assert caplog.text.count("Identifiant bloqué pour 15 minutes après 5 échecs d'affilée") == 1
    assert caplog.text.count("Connexion refusée : email bloqué après trop d'échecs") == 1
    assert "louis@exemple.fr" not in caplog.text
    assert "mot-de-passe-essaye" not in caplog.text


def test_l_application_journalise_l_api_du_modele_en_erreur(monkeypatch, caplog):
    def panne(titre, texte):
        raise requests.ConnectionError("http://api-modele:8001/predire injoignable")

    monkeypatch.setattr(application, "proposer_des_ministeres", panne)
    monkeypatch.setattr(application, "lire_l_historique", lambda email: [])
    monkeypatch.setattr(application, "lire_le_role", lambda email: (1, "utilisateur"))
    client = TestClient(application.app)
    client.cookies.set("session", creer_jeton("louis@exemple.fr", audience="application"))
    with caplog.at_level("ERROR", logger="application"):
        client.post("/", data={"titre": TITRE_SECRET})
    assert "Appel à l'API du modèle en erreur" in caplog.text
    assert TITRE_SECRET not in caplog.text
    assert "louis@exemple.fr" not in caplog.text


def test_l_application_sans_base_repond_503_et_le_journalise(monkeypatch, caplog):
    def panne(email):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(application, "trouver_un_compte", panne)
    client = TestClient(application.app, raise_server_exceptions=False)
    with caplog.at_level("ERROR", logger="application"):
        reponse = client.post(
            "/connexion", data={"email": "louis@exemple.fr", "mot_de_passe": "un-mot-de-passe"}
        )
    assert reponse.status_code == 503
    assert "Connexion à la base impossible sur /connexion" in caplog.text
    assert "connection refused" not in caplog.text
    assert "louis@exemple.fr" not in caplog.text


def test_une_valeur_refusee_par_la_base_repond_400_et_le_journalise(monkeypatch, caplog):
    def refus(*valeurs):
        raise psycopg.DataError("PostgreSQL text fields cannot contain NUL: louis@exemple.fr")

    monkeypatch.setattr(application, "trouver_un_compte", refus)
    monkeypatch.setattr(api_donnees, "lire_questions", refus)
    monkeypatch.setattr(api_donnees, "lire_une_question", refus)
    appli = TestClient(application.app, raise_server_exceptions=False)
    api = TestClient(api_donnees.app, raise_server_exceptions=False)
    with caplog.at_level("WARNING"):
        formulaire = {"email": "louis@exemple.fr", "mot_de_passe": "un-mot-de-passe"}
        assert appli.post("/connexion", data=formulaire).status_code == 400
        assert api.get("/questions", headers=entete()).status_code == 400
        assert api.get("/questions/louis@exemple.fr", headers=entete()).status_code == 400
    assert "Valeur refusée par la base sur /connexion (DataError)" in caplog.text
    assert "Valeur refusée par la base sur /questions (DataError)" in caplog.text
    # Le modèle de la route, pas l'adresse demandée : elle contient la valeur refusée.
    assert "Valeur refusée par la base sur /questions/{reference} (DataError)" in caplog.text
    # Le message de psycopg peut répéter la valeur reçue : il ne va pas au journal.
    assert "louis@exemple.fr" not in caplog.text
