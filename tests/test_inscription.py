"""Tests de la page « Créer un compte » (bloc 3). La base est simulée.

L'inscription sur une vraie base est essayée dans tests/test_comptes_base.py.
"""

import psycopg
import pytest
from fastapi.testclient import TestClient

from bloc3_application import app as application
from bloc3_application import comptes
from commun.securite import creer_jeton

client = TestClient(application.app)

MOT_DE_PASSE = "un-mot-de-passe-solide"
FORMULAIRE = {
    "email": "nouveau@exemple.fr",
    "mot_de_passe": MOT_DE_PASSE,
    "confirmation": MOT_DE_PASSE,
}


@pytest.fixture
def base_simulee(monkeypatch):
    """Un seul compte existe, louis@exemple.fr ; chaque création demandée est notée."""
    demandes = []
    monkeypatch.setattr(
        application,
        "lire_le_role",
        lambda email: (1, "utilisateur") if email == "louis@exemple.fr" else None,
    )
    monkeypatch.setattr(application, "lire_l_historique", lambda email: [])
    monkeypatch.setattr(
        application,
        "creer_un_compte",
        lambda email, mot_de_passe, role: demandes.append((email, role)) or 7,
    )
    client.cookies.clear()
    return demandes


@pytest.fixture
def regles_sans_base(monkeypatch):
    """Les vraies règles de creer_un_compte, mais la base ne doit jamais être ouverte."""

    def pas_de_base():
        raise AssertionError("la base ne doit pas être ouverte")

    monkeypatch.setattr(comptes, "connexion", pas_de_base)
    monkeypatch.setattr(application, "lire_le_role", lambda email: None)
    client.cookies.clear()


def refuser(monkeypatch, nom: str, erreur: Exception) -> None:
    """Remplace la fonction « nom » de l'application par une fonction qui lève « erreur »."""

    def leve(*args, **kwargs):
        raise erreur

    monkeypatch.setattr(application, nom, leve)


def test_la_page_montre_le_formulaire(base_simulee):
    reponse = client.get("/inscription")
    assert reponse.status_code == 200
    page = reponse.text
    assert "<h1>Créer un compte</h1>" in page
    # Un label par champ, et le navigateur sait qu'il s'agit d'un nouveau mot de passe.
    for champ in ("email", "mot_de_passe", "confirmation"):
        assert f'<label for="{champ}">' in page and f'id="{champ}"' in page
    assert page.count('autocomplete="new-password"') == 2
    assert 'aria-describedby="aide-mot-de-passe"' in page and 'id="aide-mot-de-passe"' in page
    assert 'aria-describedby="aide-confirmation"' in page and 'id="aide-confirmation"' in page
    # Pas de champ de rôle, pas de JavaScript.
    assert 'name="role"' not in page
    assert "<script" not in page
    assert '<a href="/connexion">J\'ai déjà un compte</a>' in page


def test_la_page_dit_ce_que_l_application_garde(base_simulee):
    texte = " ".join(client.get("/inscription").text.split())  # sans les retours à la ligne
    assert (
        "L'application garde votre email, une empreinte de votre mot de passe (jamais le"
        " mot de passe lui-même), le titre des questions que vous posez et le ministère que vous"
        " retenez (environ 12 mois)."
    ) in texte
    assert "Un administrateur peut supprimer votre compte, et son historique avec lui." in texte


def test_la_page_de_connexion_mene_a_l_inscription():
    assert '<a href="/inscription">Créer un compte</a>' in client.get("/connexion").text


def test_une_personne_connectee_est_renvoyee_a_l_accueil(base_simulee):
    client.cookies.set("session", creer_jeton("louis@exemple.fr", audience="application"))
    for methode in ("get", "post"):
        reponse = client.request(
            methode,
            "/inscription",
            data=FORMULAIRE if methode == "post" else None,
            follow_redirects=False,
        )
        assert reponse.status_code == 303
        assert reponse.headers["location"] == "/"
    assert base_simulee == []  # rien n'a été créé


def test_un_cookie_d_un_compte_supprime_montre_le_formulaire(base_simulee):
    client.cookies.set("session", creer_jeton("parti@exemple.fr", audience="application"))
    assert client.get("/inscription", follow_redirects=False).status_code == 200


def test_l_inscription_cree_un_utilisateur_puis_mene_a_la_connexion(base_simulee):
    reponse = client.post("/inscription", data=FORMULAIRE, follow_redirects=False)
    assert reponse.status_code == 303
    assert reponse.headers["location"] == "/connexion?compte=cree"
    assert base_simulee == [("nouveau@exemple.fr", "utilisateur")]
    # La page de connexion annonce le compte créé aux lecteurs d'écran.
    page = client.get(reponse.headers["location"]).text
    assert '<p class="message" role="status">Compte créé. Vous pouvez vous connecter.</p>' in page


def test_la_page_de_connexion_sans_inscription_n_a_pas_de_message():
    for adresse in ("/connexion", "/connexion?compte=autre"):
        assert "Compte créé" not in client.get(adresse).text


def test_un_champ_role_force_n_a_aucun_effet(base_simulee):
    forge = {**FORMULAIRE, "role": "administrateur"}
    assert client.post("/inscription", data=forge, follow_redirects=False).status_code == 303
    assert base_simulee == [("nouveau@exemple.fr", "utilisateur")]


def test_deux_mots_de_passe_differents_sont_refuses(base_simulee):
    formulaire = {**FORMULAIRE, "confirmation": "un-autre-mot-de-passe"}
    reponse = client.post("/inscription", data=formulaire)
    assert reponse.status_code == 400
    message = "Les deux mots de passe ne sont pas les mêmes."
    assert f'<p class="erreur" role="alert">{message}</p>' in reponse.text
    assert base_simulee == []


@pytest.mark.parametrize(
    ("formulaire", "message"),
    [
        ({}, "L&#39;email doit contenir « @ »."),  # formulaire vide
        ({"email": "nouveau@exemple.fr"}, "au moins 12 caractères"),  # sans mot de passe
        ({**FORMULAIRE, "email": "sans-arobase"}, "L&#39;email doit contenir « @ »."),
        ({**FORMULAIRE, "email": "nul\x00@exemple.fr"}, "L&#39;email doit contenir « @ »."),
        ({**FORMULAIRE, "email": "a" * 250 + "@exemple.fr"}, "au plus 254 caractères"),
        ({**FORMULAIRE, "mot_de_passe": "court", "confirmation": "court"}, "au moins 12"),
        ({**FORMULAIRE, "mot_de_passe": "x" * 73, "confirmation": "x" * 73}, "au plus 72 octets"),
    ],
)
def test_un_formulaire_refuse_donne_400_et_un_message(regles_sans_base, formulaire, message):
    reponse = client.post("/inscription", data=formulaire)
    assert reponse.status_code == 400
    assert 'class="erreur" role="alert"' in reponse.text
    assert message in reponse.text


def test_l_email_reste_dans_le_champ_jamais_le_mot_de_passe(regles_sans_base):
    formulaire = {
        "email": "nouveau@exemple.fr",
        "mot_de_passe": "mot-de-passe-trop-long-" + "x" * 60,
        "confirmation": "mot-de-passe-trop-long-" + "x" * 60,
    }
    reponse = client.post("/inscription", data=formulaire)
    assert reponse.status_code == 400
    assert 'value="nouveau@exemple.fr"' in reponse.text
    assert "mot-de-passe-trop-long" not in reponse.text


def test_l_email_renvoye_dans_le_champ_est_echappe(regles_sans_base):
    formulaire = {**FORMULAIRE, "email": '"><script>alert(1)</script>', "confirmation": "autre"}
    reponse = client.post("/inscription", data=formulaire)
    assert reponse.status_code == 400
    assert "<script>" not in reponse.text
    assert "&#34;&gt;&lt;script&gt;" in reponse.text


def test_un_email_deja_pris_donne_un_message_general(base_simulee, monkeypatch):
    refuser(monkeypatch, "creer_un_compte", comptes.EmailDejaPris("Cet email a déjà un compte."))
    reponse = client.post("/inscription", data=FORMULAIRE)
    assert reponse.status_code == 400
    message = "Inscription impossible avec cet email et ce mot de passe."
    assert f'<p class="erreur" role="alert">{message}</p>' in reponse.text
    assert "Cet email a déjà un compte" not in reponse.text
    assert 'value="nouveau@exemple.fr"' in reponse.text


def test_l_inscription_reussie_est_journalisee_sans_l_email(base_simulee, caplog):
    with caplog.at_level("INFO", logger="application"):
        client.post("/inscription", data=FORMULAIRE, follow_redirects=False)
    assert "Inscription réussie : compte 7 créé" in caplog.text
    assert "nouveau@exemple.fr" not in caplog.text and MOT_DE_PASSE not in caplog.text


@pytest.mark.parametrize(
    ("erreur", "raison"),
    [
        (comptes.EmailDejaPris("Cet email a déjà un compte."), "Inscription impossible"),
        (ValueError("L'email doit contenir « @ »."), "L'email doit contenir « @ »."),
    ],
)
def test_un_refus_est_journalise_sans_l_email(base_simulee, monkeypatch, caplog, erreur, raison):
    refuser(monkeypatch, "creer_un_compte", erreur)
    with caplog.at_level("WARNING", logger="application"):
        client.post("/inscription", data=FORMULAIRE)
    assert f"Inscription refusée : {raison}" in caplog.text
    assert "nouveau@exemple.fr" not in caplog.text and MOT_DE_PASSE not in caplog.text


def test_sans_base_l_inscription_repond_503(monkeypatch):
    refuser(monkeypatch, "creer_un_compte", psycopg.OperationalError("connection refused"))
    en_panne = TestClient(application.app, raise_server_exceptions=False)
    reponse = en_panne.post("/inscription", data=FORMULAIRE)
    assert reponse.status_code == 503
    assert "indisponible" in reponse.text


def test_sans_base_la_page_avec_un_cookie_repond_503(monkeypatch):
    refuser(monkeypatch, "lire_le_role", psycopg.OperationalError("connection refused"))
    en_panne = TestClient(application.app, raise_server_exceptions=False)
    en_panne.cookies.set("session", creer_jeton("louis@exemple.fr", audience="application"))
    assert en_panne.get("/inscription").status_code == 503


# Le frein : cinq envois du formulaire par adresse et par quart d'heure.


def test_le_sixieme_envoi_est_bloque_sans_creer_de_compte(base_simulee, horloge, monkeypatch):
    for numero in range(5):
        formulaire = {**FORMULAIRE, "email": f"essai-{numero}@exemple.fr"}
        assert (
            client.post("/inscription", data=formulaire, follow_redirects=False).status_code == 303
        )
    assert len(base_simulee) == 5

    # Pendant le blocage, la base n'est même pas lue.
    refuser(monkeypatch, "creer_un_compte", AssertionError("base ouverte"))
    refuser(monkeypatch, "lire_le_role", AssertionError("base ouverte"))
    reponse = client.post("/inscription", data=FORMULAIRE, follow_redirects=False)
    assert reponse.status_code == 429
    assert reponse.headers["retry-after"] == "900"  # 15 minutes, en secondes
    message = "Trop d&#39;essais. Réessayez dans 15 minutes."
    assert f'<p class="erreur" role="alert">{message}</p>' in reponse.text
    assert 'value="nouveau@exemple.fr"' in reponse.text  # le formulaire reste là


def test_les_refus_comptent_aussi_et_le_frein_part_apres_quinze_minutes(base_simulee, horloge):
    differents = {**FORMULAIRE, "confirmation": "un-autre-mot-de-passe"}
    for _ in range(5):
        assert client.post("/inscription", data=differents).status_code == 400
    assert client.post("/inscription", data=FORMULAIRE).status_code == 429
    horloge.avancer(minutes=14, secondes=30)
    assert "Réessayez dans 1 minute." in client.post("/inscription", data=FORMULAIRE).text
    horloge.avancer(secondes=30)
    assert client.post("/inscription", data=FORMULAIRE, follow_redirects=False).status_code == 303
    assert base_simulee == [("nouveau@exemple.fr", "utilisateur")]


def test_le_blocage_est_journalise_sans_l_email(base_simulee, caplog):
    with caplog.at_level("WARNING"):
        for _ in range(6):
            client.post("/inscription", data=FORMULAIRE, follow_redirects=False)
    assert "Identifiant bloqué pour 15 minutes" in caplog.text
    assert "Inscription refusée : adresse bloquée après trop d'envois" in caplog.text
    assert "nouveau@exemple.fr" not in caplog.text


def test_une_autre_adresse_n_est_pas_bloquee(base_simulee):
    autre_poste = TestClient(application.app, client=("192.0.2.66", 50000))
    for _ in range(6):
        client.post("/inscription", data=FORMULAIRE, follow_redirects=False)
    reponse = autre_poste.post("/inscription", data=FORMULAIRE, follow_redirects=False)
    assert reponse.status_code == 303


@pytest.fixture
def connexion_simulee(monkeypatch):
    """Un compte louis@exemple.fr, dont le mot de passe est MOT_DE_PASSE."""
    empreinte = comptes.hacher(MOT_DE_PASSE)
    monkeypatch.setattr(
        application,
        "trouver_un_compte",
        lambda email: (1, empreinte) if email == "louis@exemple.fr" else None,
    )


BONNE_CONNEXION = {"email": "louis@exemple.fr", "mot_de_passe": MOT_DE_PASSE}


def test_cinq_inscriptions_ne_bloquent_pas_la_connexion(base_simulee, connexion_simulee):
    for _ in range(6):
        client.post("/inscription", data=FORMULAIRE, follow_redirects=False)
    assert client.post("/inscription", data=FORMULAIRE).status_code == 429
    reponse = client.post("/connexion", data=BONNE_CONNEXION, follow_redirects=False)
    assert reponse.status_code == 303


def test_cinq_connexions_ratees_ne_bloquent_pas_l_inscription(base_simulee, connexion_simulee):
    faux = {"email": "louis@exemple.fr", "mot_de_passe": "faux"}
    for _ in range(5):
        assert client.post("/connexion", data=faux).status_code == 401
    assert client.post("/connexion", data=faux).status_code == 429
    client.cookies.clear()
    reponse = client.post("/inscription", data=FORMULAIRE, follow_redirects=False)
    assert reponse.status_code == 303
