"""Tests des rôles sur une vraie base PostgreSQL : la colonne, la commande, les garde-fous, l'inscription.

Ces tests ne tournent que si DATABASE_URL est donnée. Ils ne créent et
n'effacent que des comptes dont l'email commence par « test-roles- ».
"""

import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from bloc3_application import app as application
from bloc3_application import comptes
from commun.base_de_donnees import connexion

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="pas de base PostgreSQL"),
]

MOT_DE_PASSE = "un-mot-de-passe-solide"


def effacer_les_comptes_de_test() -> None:
    with connexion() as conn:
        conn.execute("DELETE FROM utilisateur WHERE email LIKE 'test-roles-%'")


@pytest.fixture
def base_propre():
    """Rejoue les deux schémas, puis efface les comptes de test avant et après."""
    with connexion() as conn:
        conn.execute(Path("bloc1_donnees/schema.sql").read_text(encoding="utf-8"))
        conn.execute(Path("bloc3_application/schema_application.sql").read_text(encoding="utf-8"))
    effacer_les_comptes_de_test()
    yield
    effacer_les_comptes_de_test()


def autres_administrateurs() -> int:
    """Le nombre d'administrateurs qui ne sont pas des comptes de test."""
    with connexion() as conn:
        return conn.execute(
            "SELECT count(*) FROM utilisateur"
            " WHERE role = 'administrateur' AND email NOT LIKE 'test-roles-%'"
        ).fetchone()[0]


@pytest.fixture
def seul_administrateur(base_propre):
    """Un administrateur de test, seul administrateur de la base."""
    if autres_administrateurs():
        pytest.skip("la base a déjà un administrateur : le cas du dernier ne se pose pas")
    return comptes.creer_un_compte("test-roles-admin@exemple.fr", MOT_DE_PASSE, "administrateur")


def test_le_schema_se_rejoue_sans_rien_effacer(base_propre):
    identifiant = comptes.creer_un_compte("test-roles-a@exemple.fr", MOT_DE_PASSE)
    with connexion() as conn:
        conn.execute(Path("bloc3_application/schema_application.sql").read_text(encoding="utf-8"))
    assert comptes.lire_le_role("test-roles-a@exemple.fr") == (identifiant, "utilisateur")


def test_la_colonne_role_s_ajoute_a_une_table_qui_n_en_a_pas(base_propre):
    # La table telle qu'elle était avant les rôles, dans un schéma à part, effacé ensuite.
    with connexion() as conn:
        conn.execute("CREATE SCHEMA test_roles_ancien")
        try:
            conn.execute("SET search_path TO test_roles_ancien")
            conn.execute(
                "CREATE TABLE utilisateur (id SERIAL PRIMARY KEY, email TEXT NOT NULL UNIQUE,"
                " mot_de_passe_hache TEXT NOT NULL)"
            )
            conn.execute("INSERT INTO utilisateur (email, mot_de_passe_hache) VALUES ('x', 'y')")
            sql = Path("bloc3_application/schema_application.sql").read_text(encoding="utf-8")
            conn.execute(sql)
            assert conn.execute("SELECT email, role FROM utilisateur").fetchall() == [
                ("x", "utilisateur")
            ]
        finally:
            conn.execute("SET search_path TO public")
            conn.execute("DROP SCHEMA test_roles_ancien CASCADE")


def test_la_base_refuse_un_role_inconnu(base_propre):
    comptes.creer_un_compte("test-roles-a@exemple.fr", MOT_DE_PASSE)
    with pytest.raises(psycopg.errors.CheckViolation), connexion() as conn:
        conn.execute("UPDATE utilisateur SET role = 'chef' WHERE email = 'test-roles-a@exemple.fr'")


def test_creer_lire_et_lister(base_propre):
    utilisateur = comptes.creer_un_compte("Test-Roles-U@exemple.fr", MOT_DE_PASSE)
    administrateur = comptes.creer_un_compte(
        "test-roles-admin@exemple.fr", MOT_DE_PASSE, "administrateur"
    )
    assert comptes.lire_le_role("test-roles-u@exemple.fr") == (utilisateur, "utilisateur")
    assert comptes.lire_le_role("TEST-ROLES-ADMIN@exemple.fr") == (administrateur, "administrateur")
    assert comptes.lire_le_role("test-roles-personne@exemple.fr") is None
    liste = [c for c in comptes.lister_les_comptes() if c[1].startswith("test-roles-")]
    assert liste == [
        (administrateur, "test-roles-admin@exemple.fr", "administrateur"),
        (utilisateur, "test-roles-u@exemple.fr", "utilisateur"),
    ]


def test_un_email_deja_pris_est_refuse(base_propre):
    comptes.creer_un_compte("test-roles-a@exemple.fr", MOT_DE_PASSE)
    with pytest.raises(comptes.EmailDejaPris, match="déjà un compte"):
        comptes.creer_un_compte("TEST-ROLES-A@exemple.fr", MOT_DE_PASSE)
    assert issubclass(comptes.EmailDejaPris, ValueError)  # l'administration la rattrape aussi


def test_l_inscription_cree_un_utilisateur_meme_avec_un_role_force(base_propre):
    client = TestClient(application.app)
    formulaire = {
        "email": "Test-Roles-Inscrit@exemple.fr",
        "mot_de_passe": MOT_DE_PASSE,
        "confirmation": MOT_DE_PASSE,
        "role": "administrateur",
    }
    reponse = client.post("/inscription", data=formulaire, follow_redirects=False)
    assert reponse.status_code == 303
    assert reponse.headers["location"] == "/connexion?compte=cree"
    identifiant, role = comptes.lire_le_role("test-roles-inscrit@exemple.fr")
    assert role == "utilisateur"
    # Le compte se connecte, et n'ouvre pas l'administration.
    connexion_faite = client.post(
        "/connexion",
        data={"email": "test-roles-inscrit@exemple.fr", "mot_de_passe": MOT_DE_PASSE},
        follow_redirects=False,
    )
    assert connexion_faite.status_code == 303
    assert client.get("/administration").status_code == 403
    # La même inscription une seconde fois : un message général, et aucun compte de plus.
    client.cookies.clear()
    reponse = client.post("/inscription", data=formulaire)
    assert reponse.status_code == 400
    assert "Inscription impossible avec cet email et ce mot de passe." in reponse.text
    assert "Cet email a déjà un compte" not in reponse.text
    assert comptes.lire_le_role("test-roles-inscrit@exemple.fr") == (identifiant, "utilisateur")


def test_les_changements_sont_journalises_sans_l_email(base_propre, caplog):
    # Un autre administrateur : le compte essayé n'est jamais le dernier.
    comptes.creer_un_compte("test-roles-admin@exemple.fr", MOT_DE_PASSE, "administrateur")
    with caplog.at_level("INFO", logger="comptes"):
        identifiant = comptes.creer_un_compte("test-roles-a@exemple.fr", MOT_DE_PASSE)
        comptes.changer_le_role(identifiant, "administrateur")
        comptes.changer_le_role(identifiant, "utilisateur")
        comptes.supprimer_un_compte(identifiant, demandeur=0)
    assert f"Compte {identifiant} créé, rôle utilisateur" in caplog.text
    assert f"Rôle du compte {identifiant} changé en administrateur" in caplog.text
    assert f"Compte {identifiant} supprimé" in caplog.text
    assert "test-roles-a" not in caplog.text and MOT_DE_PASSE not in caplog.text


def test_changer_le_role(base_propre):
    identifiant = comptes.creer_un_compte("test-roles-a@exemple.fr", MOT_DE_PASSE)
    comptes.changer_le_role(identifiant, "administrateur")
    assert comptes.lire_le_role("test-roles-a@exemple.fr") == (identifiant, "administrateur")


def test_changer_le_role_d_un_compte_introuvable(base_propre):
    with pytest.raises(LookupError):
        comptes.changer_le_role(-1, "utilisateur")


def test_supprimer_un_compte_efface_son_historique(base_propre):
    identifiant = comptes.creer_un_compte("test-roles-a@exemple.fr", MOT_DE_PASSE)
    with connexion() as conn:
        conn.execute(
            "INSERT INTO prediction (utilisateur_id, titre, perimetre_propose, score)"
            " VALUES (%s, 'Gare fermée', 'Transports', 0.7)",
            (identifiant,),
        )
    comptes.supprimer_un_compte(identifiant, demandeur=0)
    assert comptes.lire_le_role("test-roles-a@exemple.fr") is None
    with connexion() as conn:
        restantes = conn.execute(
            "SELECT count(*) FROM prediction WHERE utilisateur_id = %s", (identifiant,)
        ).fetchone()[0]
    assert restantes == 0


def test_supprimer_un_compte_introuvable(base_propre):
    with pytest.raises(LookupError):
        comptes.supprimer_un_compte(-1, demandeur=0)


def test_le_dernier_administrateur_garde_son_role(seul_administrateur):
    with pytest.raises(ValueError, match="dernier administrateur"):
        comptes.changer_le_role(seul_administrateur, "utilisateur")
    assert comptes.lire_le_role("test-roles-admin@exemple.fr")[1] == "administrateur"
    comptes.changer_le_role(seul_administrateur, "administrateur")  # rester administrateur : permis


def test_le_dernier_administrateur_ne_se_supprime_pas(seul_administrateur):
    with pytest.raises(ValueError, match="dernier administrateur"):
        comptes.supprimer_un_compte(seul_administrateur, demandeur=0)
    assert comptes.lire_le_role("test-roles-admin@exemple.fr") is not None


def test_avec_deux_administrateurs_l_un_peut_perdre_son_role(seul_administrateur):
    second = comptes.creer_un_compte("test-roles-admin2@exemple.fr", MOT_DE_PASSE, "administrateur")
    comptes.changer_le_role(seul_administrateur, "utilisateur")
    # Il ne reste que le second : il est maintenant le dernier.
    with pytest.raises(ValueError, match="dernier administrateur"):
        comptes.supprimer_un_compte(second, demandeur=seul_administrateur)


def test_deux_changements_en_meme_temps_attendent_l_un_l_autre(base_propre):
    comptes.creer_un_compte("test-roles-admin@exemple.fr", MOT_DE_PASSE, "administrateur")
    # La première connexion tient le verrou des administrateurs, sans finir sa transaction.
    with connexion() as premiere, connexion() as seconde:
        comptes.verrouiller_les_administrateurs(premiere)
        seconde.execute("SET lock_timeout = '200ms'")
        # La seconde doit attendre : au bout de 200 ms, PostgreSQL abandonne.
        with pytest.raises(psycopg.errors.LockNotAvailable):
            comptes.verrouiller_les_administrateurs(seconde)
