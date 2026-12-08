"""Tests de l'application web et des comptes (bloc 3). La base et l'API du modèle sont simulées."""

import pytest
import requests
from fastapi.testclient import TestClient

from bloc3_application import app as application
from bloc3_application import comptes
from commun.securite import creer_jeton

client = TestClient(application.app)
EMPREINTE = comptes.hacher("un-mot-de-passe-solide")


@pytest.fixture
def base_simulee(monkeypatch):
    """Remplace les lectures et écritures en base par des listes en mémoire."""
    enregistrees = []
    monkeypatch.setattr(
        application,
        "trouver_un_compte",
        lambda email: (1, EMPREINTE) if email == "louis@exemple.fr" else None,
    )
    monkeypatch.setattr(
        application,
        "enregistrer_la_prediction",
        lambda email, titre, proposition: enregistrees.append((email, titre, proposition)),
    )
    monkeypatch.setattr(application, "lire_l_historique", lambda email: [])
    return enregistrees


def connecter():
    client.cookies.set("session", creer_jeton("louis@exemple.fr", audience="application"))


def test_hacher_puis_verifier():
    assert comptes.mot_de_passe_correct("un-mot-de-passe-solide", EMPREINTE)
    assert not comptes.mot_de_passe_correct("un-autre-mot-de-passe", EMPREINTE)


def test_un_mot_de_passe_trop_long_est_refuse_sans_planter():
    assert not comptes.mot_de_passe_correct("x" * 100, EMPREINTE)


def test_creer_un_compte_refuse_un_mot_de_passe_court():
    with pytest.raises(ValueError):
        comptes.creer_un_compte("louis@exemple.fr", "court")


def test_accueil_sans_connexion_renvoie_vers_la_connexion():
    client.cookies.clear()
    reponse = client.get("/", follow_redirects=False)
    assert reponse.status_code == 303
    assert reponse.headers["location"] == "/connexion"


def test_page_de_connexion():
    assert "Se connecter" in client.get("/connexion").text


def test_connexion_reussie_pose_le_cookie(base_simulee):
    client.cookies.clear()
    reponse = client.post(
        "/connexion",
        data={"email": "louis@exemple.fr", "mot_de_passe": "un-mot-de-passe-solide"},
        follow_redirects=False,
    )
    assert reponse.status_code == 303
    cookie = reponse.headers["set-cookie"]
    assert "session=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie


def test_connexion_avec_un_mauvais_mot_de_passe(base_simulee):
    reponse = client.post("/connexion", data={"email": "louis@exemple.fr", "mot_de_passe": "faux"})
    assert reponse.status_code == 401
    assert "Email ou mot de passe incorrect" in reponse.text


def test_connexion_avec_un_email_inconnu(base_simulee):
    reponse = client.post("/connexion", data={"email": "inconnu@exemple.fr", "mot_de_passe": "x"})
    assert reponse.status_code == 401


def test_poser_une_question(base_simulee, monkeypatch):
    propositions = [
        {"perimetre": "Transports", "score": 0.7},
        {"perimetre": "Intérieur", "score": 0.2},
        {"perimetre": "Culture", "score": 0.1},
    ]
    monkeypatch.setattr(application, "proposer_des_ministeres", lambda titre, texte: propositions)
    connecter()
    reponse = client.post("/", data={"titre": "Fermeture de la gare"})
    assert reponse.status_code == 200
    assert "Transports" in reponse.text and "70 %" in reponse.text
    assert base_simulee == [("louis@exemple.fr", "Fermeture de la gare", propositions[0])]


def test_poser_une_question_avec_son_texte(base_simulee, monkeypatch):
    recus = []

    def fausse_api(titre, texte):
        recus.append((titre, texte))
        return [{"perimetre": "Transports", "score": 0.7}]

    monkeypatch.setattr(application, "proposer_des_ministeres", fausse_api)
    connecter()
    client.post("/", data={"titre": "Fermeture de la gare", "texte": "  La gare ferme.  "})
    assert recus == [("Fermeture de la gare", "La gare ferme.")]  # espaces enlevés
    # Seul le titre va dans l'historique, jamais le texte.
    proposition = {"perimetre": "Transports", "score": 0.7}
    assert base_simulee == [("louis@exemple.fr", "Fermeture de la gare", proposition)]


def test_un_retour_a_la_ligne_du_navigateur_compte_pour_un(base_simulee, monkeypatch):
    recus = []
    monkeypatch.setattr(
        application,
        "proposer_des_ministeres",
        lambda titre, texte: recus.append(texte) or [{"perimetre": "Culture", "score": 0.5}],
    )
    connecter()
    client.post("/", data={"titre": "Fermeture de la gare", "texte": "Ligne 1\r\nLigne 2"})
    assert recus == ["Ligne 1\nLigne 2"]


def test_poser_une_question_avec_un_texte_trop_long(base_simulee):
    connecter()
    reponse = client.post("/", data={"titre": "Fermeture de la gare", "texte": "x" * 10_001})
    assert "10 000 caractères au plus" in reponse.text
    assert base_simulee == []


def test_poser_une_question_trop_courte(base_simulee):
    connecter()
    reponse = client.post("/", data={"titre": "abc"})
    assert "entre 5 et 500 caractères" in reponse.text
    assert base_simulee == []


def test_poser_une_question_quand_l_api_ne_repond_pas(base_simulee, monkeypatch):
    def panne(titre, texte):
        raise requests.ConnectionError("API arrêtée")

    monkeypatch.setattr(application, "proposer_des_ministeres", panne)
    connecter()
    reponse = client.post("/", data={"titre": "Fermeture de la gare"})
    assert reponse.status_code == 200
    assert "indisponible" in reponse.text


def test_poser_une_question_sans_connexion():
    client.cookies.clear()
    reponse = client.post("/", data={"titre": "Fermeture de la gare"}, follow_redirects=False)
    assert reponse.status_code == 303


def test_deconnexion_efface_le_cookie():
    reponse = client.post("/deconnexion", follow_redirects=False)
    assert reponse.status_code == 303
    assert 'session=""' in reponse.headers["set-cookie"]


def test_un_jeton_des_api_ne_sert_pas_de_cookie():
    client.cookies.set("session", creer_jeton("louis@exemple.fr", audience="api"))
    assert client.get("/", follow_redirects=False).status_code == 303


def test_un_cookie_abime_renvoie_vers_la_connexion():
    client.cookies.set("session", "pas-un-jeton")
    assert client.get("/", follow_redirects=False).status_code == 303


def test_quand_l_api_du_modele_repond_503(base_simulee, monkeypatch):
    def indisponible(titre, texte):
        raise requests.HTTPError("503 Service Unavailable")

    monkeypatch.setattr(application, "proposer_des_ministeres", indisponible)
    connecter()
    assert "indisponible" in client.post("/", data={"titre": "Fermeture de la gare"}).text


def test_la_deconnexion_ne_se_fait_pas_par_un_simple_lien():
    assert client.get("/deconnexion").status_code == 405


def test_accueil_connecte_montre_l_historique_de_la_personne(base_simulee, monkeypatch):
    historique = [("Fermeture de la gare", "Transports", 0.7, None)]
    lus = []

    def faux_historique(email):
        lus.append(email)
        return historique

    monkeypatch.setattr(application, "lire_l_historique", faux_historique)
    connecter()
    reponse = client.get("/")
    assert reponse.status_code == 200
    assert "Fermeture de la gare" in reponse.text and "70 %" in reponse.text
    assert lus == ["louis@exemple.fr"]  # l'email vient du cookie, pas d'un paramètre


def test_accueil_connecte_sans_historique(base_simulee):
    connecter()
    assert "Aucune question pour l'instant." in client.get("/").text


def test_sante_de_l_application():
    assert client.get("/sante").json() == {"statut": "ok"}


def test_metrics_de_l_application():
    client.get("/sante")
    reponse = client.get("/metrics")
    assert reponse.status_code == 200
    assert 'handler="/sante"' in reponse.text  # l'appel à /sante est compté
