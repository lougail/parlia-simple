"""Tests des rôles et de la page d'administration (bloc 3). La base est simulée.

Les règles sur les comptes (dernier administrateur, email en double…) sont
essayées sur une vraie base dans tests/test_comptes_base.py. Ici, on vérifie
que chaque route laisse passer qui il faut, et rend le bon message.
"""

import psycopg
import pytest
from fastapi.testclient import TestClient

from bloc3_application import app as application
from bloc3_application import comptes
from commun.securite import creer_jeton

client = TestClient(application.app)

# Deux comptes simulés : leur numéro et leur rôle.
COMPTES = {
    "admin@exemple.fr": (1, "administrateur"),
    "louis@exemple.fr": (2, "utilisateur"),
}
LISTE = [(1, "admin@exemple.fr", "administrateur"), (2, "louis@exemple.fr", "utilisateur")]
NOUVEAU = {
    "email": "nouveau@exemple.fr",
    "mot_de_passe": "un-mot-de-passe-solide",
    "role": "utilisateur",
}


@pytest.fixture
def base_simulee(monkeypatch):
    """Les comptes sont lus dans COMPTES ; chaque changement demandé est noté dans une liste."""
    demandes = []
    monkeypatch.setattr(application, "lire_le_role", lambda email: COMPTES.get(email))
    monkeypatch.setattr(application, "lister_les_comptes", lambda: LISTE)
    monkeypatch.setattr(application, "lire_l_historique", lambda email: [])
    monkeypatch.setattr(
        application,
        "creer_un_compte",
        lambda email, mot_de_passe, role: demandes.append(("créer", email, role)) or 3,
    )
    monkeypatch.setattr(
        application,
        "changer_le_role",
        lambda identifiant, role: demandes.append(("rôle", identifiant, role)),
    )
    monkeypatch.setattr(
        application,
        "supprimer_un_compte",
        lambda identifiant, demandeur: demandes.append(("supprimer", identifiant, demandeur)),
    )
    return demandes


def connecter(email: str) -> None:
    client.cookies.set("session", creer_jeton(email, audience="application"))


def refuser(monkeypatch, nom: str, erreur: Exception) -> None:
    """Remplace la fonction « nom » par une fonction qui lève « erreur »."""

    def leve(*args, **kwargs):
        raise erreur

    monkeypatch.setattr(application, nom, leve)


# Les quatre routes de l'administration, avec le formulaire de chacune.
ROUTES = [
    ("get", "/administration", None),
    ("post", "/administration/comptes", NOUVEAU),
    ("post", "/administration/comptes/2/role", {"role": "administrateur"}),
    ("post", "/administration/comptes/2/suppression", None),
]


@pytest.mark.parametrize(("methode", "adresse", "formulaire"), ROUTES)
def test_sans_connexion_chaque_route_renvoie_vers_la_connexion(
    base_simulee, methode, adresse, formulaire
):
    client.cookies.clear()
    reponse = client.request(methode, adresse, data=formulaire, follow_redirects=False)
    assert reponse.status_code == 303
    assert reponse.headers["location"] == "/connexion"
    assert base_simulee == []


@pytest.mark.parametrize(("methode", "adresse", "formulaire"), ROUTES)
def test_un_utilisateur_recoit_403_sur_chaque_route(base_simulee, methode, adresse, formulaire):
    connecter("louis@exemple.fr")
    reponse = client.request(methode, adresse, data=formulaire, follow_redirects=False)
    assert reponse.status_code == 403
    assert "Accès refusé" in reponse.text
    assert "réservée aux administrateurs" in reponse.text
    assert base_simulee == []  # rien n'a été changé


def test_un_compte_supprime_entre_temps_est_renvoye_vers_la_connexion(base_simulee):
    connecter("parti@exemple.fr")  # un cookie encore valable, mais plus de compte en base
    for adresse in ("/", "/administration"):
        reponse = client.get(adresse, follow_redirects=False)
        assert reponse.status_code == 303
        assert reponse.headers["location"] == "/connexion"


def test_le_role_est_lu_dans_la_base_a_chaque_requete(base_simulee, monkeypatch):
    connecter("louis@exemple.fr")
    assert client.get("/administration").status_code == 403
    # Le même cookie, mais le compte vient de devenir administrateur.
    monkeypatch.setitem(COMPTES, "louis@exemple.fr", (2, "administrateur"))
    assert client.get("/administration").status_code == 200


def test_un_refus_est_journalise_par_le_numero_du_compte(base_simulee, caplog):
    connecter("louis@exemple.fr")
    with caplog.at_level("WARNING", logger="application"):
        client.get("/administration")
    assert "Administration refusée au compte 2" in caplog.text
    assert "louis@exemple.fr" not in caplog.text


def test_l_administrateur_voit_la_liste_des_comptes(base_simulee):
    connecter("admin@exemple.fr")
    reponse = client.get("/administration")
    assert reponse.status_code == 200
    assert "<td>louis@exemple.fr</td>" in reponse.text
    assert "<td>utilisateur</td>" in reponse.text
    # Un tableau avec ses en-têtes, un label par champ.
    assert '<th scope="col">Email</th>' in reponse.text
    assert '<label for="role-2"' in reponse.text and 'id="role-2"' in reponse.text
    assert '<label for="email">' in reponse.text and '<label for="mot_de_passe">' in reponse.text
    # Pas de bouton « Supprimer » sur son propre compte.
    assert "/administration/comptes/2/suppression" in reponse.text
    assert "/administration/comptes/1/suppression" not in reponse.text


def test_le_lien_administration_n_apparait_que_pour_un_administrateur(base_simulee):
    connecter("louis@exemple.fr")
    assert 'href="/administration"' not in client.get("/").text
    connecter("admin@exemple.fr")
    assert 'href="/administration"' in client.get("/").text


def test_le_menu_dit_la_page_ou_l_on_est(base_simulee):
    connecter("admin@exemple.fr")
    accueil = client.get("/").text
    assert '<a href="/" aria-current="page">Adresser une question</a>' in accueil
    assert '<a href="/administration">Administration</a>' in accueil
    administration = client.get("/administration").text
    assert '<a href="/administration" aria-current="page">Administration</a>' in administration
    assert '<a href="/">Adresser une question</a>' in administration


def test_le_lien_reste_apres_une_question_posee_par_l_administrateur(base_simulee, monkeypatch):
    monkeypatch.setattr(application, "enregistrer_la_prediction", lambda *args: None)
    monkeypatch.setattr(
        application,
        "proposer_des_ministeres",
        lambda titre, texte: [{"perimetre": "Culture", "score": 0.5}],
    )
    connecter("admin@exemple.fr")
    reponse = client.post("/", data={"titre": "Fermeture du musée"})
    assert 'href="/administration"' in reponse.text


def test_creer_un_compte(base_simulee):
    connecter("admin@exemple.fr")
    reponse = client.post("/administration/comptes", data=NOUVEAU)
    assert reponse.status_code == 200
    assert "Compte créé." in reponse.text
    assert base_simulee == [("créer", "nouveau@exemple.fr", "utilisateur")]


@pytest.mark.parametrize(
    "message",
    [
        "Cet email a déjà un compte.",
        "Le mot de passe doit faire au moins 12 caractères.",
        "Le rôle doit être « utilisateur » ou « administrateur ».",
    ],
)
def test_creer_un_compte_refuse_donne_un_message_clair(base_simulee, monkeypatch, message):
    refuser(monkeypatch, "creer_un_compte", ValueError(message))
    connecter("admin@exemple.fr")
    reponse = client.post("/administration/comptes", data=NOUVEAU)
    assert reponse.status_code == 400
    assert f'<p class="erreur" role="alert">{message}</p>' in reponse.text


def test_changer_le_role(base_simulee):
    connecter("admin@exemple.fr")
    reponse = client.post("/administration/comptes/2/role", data={"role": "administrateur"})
    assert reponse.status_code == 200
    assert "Rôle changé." in reponse.text
    assert base_simulee == [("rôle", 2, "administrateur")]


def test_changer_le_role_d_un_compte_introuvable(base_simulee, monkeypatch):
    refuser(monkeypatch, "changer_le_role", LookupError("Ce compte n'existe pas."))
    connecter("admin@exemple.fr")
    reponse = client.post("/administration/comptes/99/role", data={"role": "utilisateur"})
    assert reponse.status_code == 404
    assert "Ce compte n&#39;existe pas." in reponse.text


@pytest.mark.parametrize(
    "message",
    [
        "Le dernier administrateur ne peut pas perdre son rôle.",
        "Le rôle doit être « utilisateur » ou « administrateur ».",
    ],
)
def test_changer_le_role_refuse(base_simulee, monkeypatch, message):
    refuser(monkeypatch, "changer_le_role", ValueError(message))
    connecter("admin@exemple.fr")
    reponse = client.post("/administration/comptes/1/role", data={"role": "chef"})
    assert reponse.status_code == 400
    assert message in reponse.text


def test_un_administrateur_qui_se_retire_son_role_retourne_a_l_accueil(base_simulee):
    connecter("admin@exemple.fr")
    reponse = client.post(
        "/administration/comptes/1/role", data={"role": "utilisateur"}, follow_redirects=False
    )
    assert reponse.status_code == 303
    assert reponse.headers["location"] == "/"
    assert base_simulee == [("rôle", 1, "utilisateur")]


def test_supprimer_un_compte(base_simulee):
    connecter("admin@exemple.fr")
    reponse = client.post("/administration/comptes/2/suppression")
    assert reponse.status_code == 200
    assert "Compte supprimé." in reponse.text
    assert base_simulee == [("supprimer", 2, 1)]  # le demandeur est l'administrateur connecté


def test_supprimer_un_compte_introuvable(base_simulee, monkeypatch):
    refuser(monkeypatch, "supprimer_un_compte", LookupError("Ce compte n'existe pas."))
    connecter("admin@exemple.fr")
    assert client.post("/administration/comptes/99/suppression").status_code == 404


@pytest.mark.parametrize(
    "message",
    [
        "Un administrateur ne peut pas supprimer son propre compte.",
        "Le dernier administrateur ne peut pas être supprimé.",
    ],
)
def test_supprimer_un_compte_refuse(base_simulee, monkeypatch, message):
    refuser(monkeypatch, "supprimer_un_compte", ValueError(message))
    connecter("admin@exemple.fr")
    reponse = client.post("/administration/comptes/1/suppression")
    assert reponse.status_code == 400
    assert message in reponse.text


def test_un_numero_de_compte_qui_n_est_pas_un_nombre_est_refuse(base_simulee):
    connecter("admin@exemple.fr")
    assert client.post("/administration/comptes/abc/suppression").status_code == 422
    assert base_simulee == []


def test_la_page_d_administration_ne_s_ouvre_pas_par_un_simple_lien_pour_supprimer(base_simulee):
    connecter("admin@exemple.fr")
    assert client.get("/administration/comptes/2/suppression").status_code == 405
    assert base_simulee == []


@pytest.mark.parametrize(("methode", "adresse", "formulaire"), ROUTES)
def test_chaque_route_sans_base_repond_503(monkeypatch, methode, adresse, formulaire):
    refuser(monkeypatch, "lire_le_role", psycopg.OperationalError("connection refused"))
    en_panne = TestClient(application.app, raise_server_exceptions=False)
    en_panne.cookies.set("session", creer_jeton("admin@exemple.fr", audience="application"))
    reponse = en_panne.request(methode, adresse, data=formulaire)
    assert reponse.status_code == 503
    assert "indisponible" in reponse.text


# Les règles de comptes.py vérifiées avant d'ouvrir la base : pas besoin de base.


def test_un_role_inconnu_est_refuse():
    with pytest.raises(ValueError, match="« utilisateur » ou « administrateur »"):
        comptes.verifier_le_role("chef")
    comptes.verifier_le_role("administrateur")  # aucun refus


@pytest.mark.parametrize(
    ("email", "mot_de_passe", "role", "message"),
    [
        ("sans-arobase", "un-mot-de-passe-solide", "utilisateur", "@"),
        ("a\x00@exemple.fr", "un-mot-de-passe-solide", "utilisateur", "@"),
        ("a" * 250 + "@exemple.fr", "un-mot-de-passe-solide", "utilisateur", "254"),
        ("a@exemple.fr", "court", "utilisateur", "au moins 12"),
        ("a@exemple.fr", "x" * 73, "utilisateur", "au plus 72"),
        ("a@exemple.fr", "é" * 40, "utilisateur", "au plus 72"),  # 40 lettres, 80 octets
        ("a@exemple.fr", "un-mot-de-passe-solide", "chef", "rôle"),
    ],
)
def test_creer_un_compte_refuse_avant_d_ouvrir_la_base(
    monkeypatch, email, mot_de_passe, role, message
):
    def pas_de_base():
        raise AssertionError("la base ne doit pas être ouverte")

    monkeypatch.setattr(comptes, "connexion", pas_de_base)
    with pytest.raises(ValueError, match=message):
        comptes.creer_un_compte(email, mot_de_passe, role)


def test_changer_le_role_inconnu_est_refuse_avant_d_ouvrir_la_base(monkeypatch):
    monkeypatch.setattr(comptes, "connexion", lambda: pytest.fail("base ouverte"))
    with pytest.raises(ValueError):
        comptes.changer_le_role(2, "chef")


def test_supprimer_son_propre_compte_est_refuse_avant_d_ouvrir_la_base(monkeypatch):
    monkeypatch.setattr(comptes, "connexion", lambda: pytest.fail("base ouverte"))
    with pytest.raises(ValueError, match="son propre compte"):
        comptes.supprimer_un_compte(1, demandeur=1)


@pytest.mark.parametrize(
    ("arguments", "role"),
    [(["a@exemple.fr"], "utilisateur"), (["a@exemple.fr", "--admin"], "administrateur")],
)
def test_la_commande_cree_un_utilisateur_ou_un_administrateur(monkeypatch, capsys, arguments, role):
    crees, journal = [], []
    monkeypatch.setattr(comptes, "configurer_le_journal", lambda: journal.append("configuré"))
    monkeypatch.setattr("sys.argv", ["comptes", *arguments])
    monkeypatch.setattr(comptes.getpass, "getpass", lambda invite: "un-mot-de-passe-solide")
    monkeypatch.setattr(
        comptes, "creer_un_compte", lambda email, mot_de_passe, role: crees.append((email, role))
    )
    comptes.main()
    assert crees == [("a@exemple.fr", role)]
    assert journal == ["configuré"]  # la création est notée dans le journal
    assert f"Compte créé : a@exemple.fr ({role})" in capsys.readouterr().out


def test_la_commande_dit_pourquoi_elle_refuse(monkeypatch):
    monkeypatch.setattr("sys.argv", ["comptes", "a@exemple.fr"])
    monkeypatch.setattr(comptes.getpass, "getpass", lambda invite: "court")
    with pytest.raises(SystemExit, match="au moins 12 caractères"):
        comptes.main()


def test_la_commande_sans_email_s_arrete(monkeypatch):
    monkeypatch.setattr("sys.argv", ["comptes"])
    with pytest.raises(SystemExit):
        comptes.main()
