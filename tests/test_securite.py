"""Tests de la sécurité commune aux API : les jetons JWT."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from bloc1_donnees.api_donnees import app
from commun import blocage, securite
from commun.securite import creer_jeton, lire_jeton, memes_textes

client = TestClient(app)
# Un second client, qui appelle depuis une autre adresse (réservée aux exemples).
intrus = TestClient(app, client=("192.0.2.66", 50000))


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


BON = {"username": "testeur", "password": "mot-de-passe-de-test"}
FAUX = {"username": "testeur", "password": "faux"}


def test_quatre_echecs_puis_le_bon_mot_de_passe_donnent_un_jeton():
    for _ in range(4):
        assert client.post("/token", data=FAUX).status_code == 401
    assert client.post("/token", data=BON).status_code == 200
    # Le succès a remis le compteur à zéro : quatre nouveaux échecs ne bloquent pas.
    for _ in range(4):
        assert client.post("/token", data=FAUX).status_code == 401
    assert client.post("/token", data=BON).status_code == 200


def test_cinq_echecs_bloquent_meme_le_bon_mot_de_passe(horloge):
    for _ in range(5):
        assert client.post("/token", data=FAUX).status_code == 401
    reponse = client.post("/token", data=BON)
    assert reponse.status_code == 429
    assert reponse.headers["retry-after"] == "900"  # 15 minutes, en secondes
    assert reponse.json() == {"detail": "Trop d'échecs pour ce nom. Réessayez plus tard."}
    assert "access_token" not in reponse.text


def test_le_blocage_du_jeton_finit_apres_quinze_minutes(horloge):
    for _ in range(5):
        client.post("/token", data=FAUX)
    horloge.avancer(minutes=14)
    reponse = client.post("/token", data=BON)
    assert reponse.status_code == 429
    assert reponse.headers["retry-after"] == "60"
    horloge.avancer(minutes=1)
    assert client.post("/token", data=BON).status_code == 200


def test_un_essai_pendant_le_blocage_ne_le_rallonge_pas(horloge):
    for _ in range(5):
        client.post("/token", data=FAUX)
    horloge.avancer(minutes=10)
    for donnees in (FAUX, BON):  # ni un mot de passe faux ni le bon ne repoussent la fin
        reponse = client.post("/token", data=donnees)
        assert reponse.status_code == 429
        assert reponse.headers["retry-after"] == "300"
    horloge.avancer(minutes=5)
    assert client.post("/token", data=BON).status_code == 200


def test_deux_noms_sont_bloques_independamment():
    for _ in range(5):
        client.post("/token", data={"username": "intrus", "password": "faux"})
    assert client.post("/token", data={"username": "intrus", "password": "faux"}).status_code == 429
    assert client.post("/token", data=BON).status_code == 200


def test_un_intrus_ne_bloque_pas_les_appels_d_une_autre_adresse(horloge):
    for _ in range(5):
        assert intrus.post("/token", data=FAUX).status_code == 401
    assert intrus.post("/token", data=BON).status_code == 429
    assert client.post("/token", data=BON).status_code == 200


def test_un_jeton_donne_a_une_autre_adresse_ne_remet_pas_le_compteur_de_l_intrus(horloge):
    for _ in range(4):
        assert intrus.post("/token", data=FAUX).status_code == 401
    assert client.post("/token", data=BON).status_code == 200
    assert intrus.post("/token", data=FAUX).status_code == 401  # son cinquième échec
    assert intrus.post("/token", data=BON).status_code == 429


def test_l_essai_est_compte_avant_la_verification_du_mot_de_passe(monkeypatch):
    comptes_au_moment_de_verifier = []

    def verification_espionnee(a, b):
        comptes_au_moment_de_verifier.append(sum(n for n, _ in blocage.essais.values()))
        return memes_textes(a, b)

    monkeypatch.setattr(securite, "memes_textes", verification_espionnee)
    assert client.post("/token", data=FAUX).status_code == 401
    assert comptes_au_moment_de_verifier == [1, 1]  # le nom, puis le mot de passe


def test_vingt_essais_faux_en_meme_temps_ne_donnent_que_cinq_verifications():
    with ThreadPoolExecutor(max_workers=20) as fils:
        codes = list(fils.map(lambda _: client.post("/token", data=FAUX).status_code, range(20)))
    assert codes.count(401) == 5
    assert codes.count(429) == 15


def test_une_memoire_pleine_de_blocages_repond_429_au_nouveau_venu(horloge, monkeypatch):
    monkeypatch.setattr(blocage, "COUPLES_AU_PLUS", 1)
    for _ in range(5):
        assert intrus.post("/token", data=FAUX).status_code == 401
    # La mémoire ne tient plus qu'un blocage en cours : le nouveau venu attend.
    reponse = client.post("/token", data=BON)
    assert reponse.status_code == 429
    assert reponse.headers["Retry-After"] == "900"
    horloge.avancer(minutes=15)
    assert client.post("/token", data=BON).status_code == 200


def test_le_blocage_ne_dit_pas_si_le_nom_existe(horloge):
    for nom in ("testeur", "nom-inconnu"):
        for _ in range(5):
            reponse = client.post("/token", data={"username": nom, "password": "faux"})
            assert reponse.json() == {"detail": "Nom ou mot de passe incorrect"}
    connu = client.post("/token", data=FAUX)
    inconnu = client.post("/token", data={"username": "nom-inconnu", "password": "faux"})
    assert connu.status_code == inconnu.status_code == 429
    assert connu.json() == inconnu.json()
    assert connu.headers["retry-after"] == inconnu.headers["retry-after"]


def test_des_jetons_demandes_en_serie_avec_le_bon_mot_de_passe_ne_bloquent_pas():
    # L'application demande un jeton neuf à chaque question : seuls les échecs comptent.
    for _ in range(20):
        assert client.post("/token", data=BON).status_code == 200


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
