"""Tests de la sécurité commune aux API : les jetons JWT."""

from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from bloc1_donnees.api_donnees import app
from commun.securite import creer_jeton, lire_jeton, memes_textes

client = TestClient(app)


def test_un_jeton_cree_se_relit():
    assert lire_jeton(creer_jeton("louis")) == "louis"


def test_un_jeton_expire_est_refuse(monkeypatch):
    passe = datetime.now(UTC) - timedelta(minutes=1)
    jeton = jwt.encode(
        {"sub": "louis", "exp": passe}, "secret-de-test-assez-long-pour-hs256-0123456789"
    )
    assert lire_jeton(jeton) is None


def test_un_jeton_signe_avec_un_autre_secret_est_refuse():
    faux = jwt.encode({"sub": "pirate"}, "un-autre-secret-tout-aussi-long-pour-le-test-0000")
    assert lire_jeton(faux) is None


def test_un_jeton_abime_est_refuse():
    assert lire_jeton("pas-un-jeton") is None


def test_memes_textes():
    assert memes_textes("abc", "abc")
    assert not memes_textes("abc", "abd")
    assert memes_textes("élan", "élan")  # les accents ne font pas planter


def test_token_avec_le_bon_mot_de_passe():
    reponse = client.post(
        "/token", data={"username": "testeur", "password": "mot-de-passe-de-test"}
    )
    assert reponse.status_code == 200
    assert lire_jeton(reponse.json()["access_token"]) == "testeur"


def test_token_avec_un_mauvais_mot_de_passe():
    reponse = client.post("/token", data={"username": "testeur", "password": "faux"})
    assert reponse.status_code == 401


def test_token_sans_formulaire():
    assert client.post("/token").status_code == 422


def test_le_cookie_de_l_application_ne_sert_pas_pour_les_api():
    jeton_application = creer_jeton("louis@exemple.fr", audience="application")
    reponse = client.get("/questions", headers={"Authorization": f"Bearer {jeton_application}"})
    assert reponse.status_code == 401


def test_un_jeton_sans_date_d_expiration_est_refuse():
    sans_exp = jwt.encode(
        {"sub": "louis", "aud": "api"}, "secret-de-test-assez-long-pour-hs256-0123456789"
    )
    assert lire_jeton(sans_exp) is None


def test_un_jeton_sans_utilisateur_est_refuse():
    sans_sub = jwt.encode(
        {"aud": "api", "exp": datetime.now(UTC) + timedelta(minutes=5)},
        "secret-de-test-assez-long-pour-hs256-0123456789",
    )
    assert lire_jeton(sans_sub) is None
