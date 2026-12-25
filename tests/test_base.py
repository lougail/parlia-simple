"""Tests sur une vraie base PostgreSQL : la collecte écrit, l'API de données relit.

Ces tests ne tournent que si DATABASE_URL est donnée (sur GitHub Actions, ou
avec « docker compose up -d db »). Sinon, pytest les saute.
"""

import datetime
import os
import zipfile
from pathlib import Path

import pandas as pd
import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import conninfo

from bloc1_donnees import api_donnees, collecte, collecte_base_senat, mettre_a_jour_base_senat
from bloc2_modele import comparer_aux_reponses, entrainer, verifier_les_donnees
from bloc3_application import app as application
from bloc3_application import comptes, tri_des_donnees
from commun.base_de_donnees import connexion
from commun.securite import creer_jeton

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="pas de base PostgreSQL"),
]

REFERENCES = ("SEQTEST1", "SEQTEST2", "SEQTEST3", "SEQTEST7", "SEQTEST8")


def effacer_les_questions_de_test(conn: psycopg.Connection) -> None:
    """Efface les questions de test, et d'abord leurs vecteurs et réponses, qui renvoient à elles."""
    conn.execute("DELETE FROM embedding_question WHERE reference = ANY(%s)", (list(REFERENCES),))
    conn.execute("DELETE FROM reponse WHERE reference = ANY(%s)", (list(REFERENCES),))
    conn.execute("DELETE FROM question WHERE reference = ANY(%s)", (list(REFERENCES),))


@pytest.fixture
def base_propre():
    """Crée les tables si besoin, puis efface les questions de test avant et après."""
    with connexion() as conn:
        conn.execute(Path("bloc1_donnees/schema.sql").read_text(encoding="utf-8"))
        conn.execute(Path("bloc3_application/schema_application.sql").read_text(encoding="utf-8"))
        effacer_les_questions_de_test(conn)
    yield
    with connexion() as conn:
        effacer_les_questions_de_test(conn)


def compter_les_questions() -> int:
    """Le nombre de lignes de la table question."""
    with connexion() as conn:
        return conn.execute("SELECT count(*) FROM question").fetchone()[0]


def test_charger_puis_relire(base_propre):
    avant = compter_les_questions()
    tableau = pd.DataFrame(
        [
            {
                "reference": "SEQTEST1",
                "titre": "Gare fermée",
                "nature": "QE",
                "date_publication": "2099-01-02",
                "ministere_depot": "Transports",
                "ministere_reponse": "Transports",
                "url": None,
            },
            {
                "reference": "SEQTEST2",
                "titre": "Police municipale",
                "nature": "QE",
                "date_publication": "2099-01-01",
                "ministere_depot": "Intérieur (MD)",
                "ministere_reponse": None,
                "url": None,
            },
        ]
    )
    assert collecte.charger(tableau) == 2
    assert compter_les_questions() == avant + 2
    # Relancer ne copie rien deux fois : charger() rend la taille du tableau,
    # c'est donc la table qu'on compte.
    assert collecte.charger(tableau) == 2
    assert compter_les_questions() == avant + 2

    une = api_donnees.lire_une_question("SEQTEST2")
    assert une["ministere_depot"] == "Intérieur (MD)"
    assert une["ministere_reponse"] is None
    assert une["texte"] is None  # le fichier CSV n'a pas le texte

    recentes = api_donnees.lire_questions(limite=2, perimetre="Transports")
    assert recentes[0]["reference"] == "SEQTEST1"
    assert recentes[0]["perimetre"] == "Transports"
    assert "texte" not in recentes[0]  # la liste ne rend pas le texte

    # La suite, page par page : SEQTEST1 (2099-01-02) puis SEQTEST2 (2099-01-01),
    # les deux plus récentes de la base ; les pages ne se recouvrent pas.
    premiere = api_donnees.lire_questions(limite=1, perimetre=None, decalage=0)
    seconde = api_donnees.lire_questions(limite=1, perimetre=None, decalage=1)
    assert [premiere[0]["reference"], seconde[0]["reference"]] == ["SEQTEST1", "SEQTEST2"]
    au_dela = api_donnees.lire_questions(limite=100, perimetre=None, decalage=avant + 2)
    assert au_dela == []


def test_deux_questions_du_meme_jour_se_lisent_une_par_page_sans_doublon(base_propre):
    # Même date : seule la référence les départage. Sans ce départage, deux
    # pages d'une question pourraient rendre deux fois la même et en oublier une.
    tableau = pd.DataFrame(
        [
            {
                "reference": reference,
                "titre": "Même jour",
                "nature": "QE",
                "date_publication": "2099-12-31",
                "ministere_depot": "Transports",
                "ministere_reponse": None,
                "url": None,
            }
            for reference in ["SEQTEST8", "SEQTEST7"]
        ]
    )
    assert collecte.charger(tableau) == 2
    for essai in range(3):  # le même ordre à chaque lecture
        pages = [
            api_donnees.lire_questions(limite=1, perimetre=None, decalage=decalage)
            for decalage in [0, 1]
        ]
        assert [page[0]["reference"] for page in pages] == ["SEQTEST7", "SEQTEST8"]


def test_les_exemples_ne_dependent_pas_de_l_ordre_des_lignes_sur_le_disque(base_propre):
    def une_question(reference: str, titre: str) -> dict:
        return {
            "reference": reference,
            "titre": titre,
            "nature": "QE",
            "date_publication": "2099-01-02",
            "ministere_depot": "Transports",
            "ministere_reponse": "Transports",
            "url": None,
        }

    # Rangées à l'envers : SEQTEST2 arrive sur le disque avant SEQTEST1.
    collecte.charger(pd.DataFrame([une_question("SEQTEST2", "Deuxième gare")]))
    collecte.charger(pd.DataFrame([une_question("SEQTEST1", "Première gare")]))
    documents = list(entrainer.lire_les_exemples()["document"])
    assert documents.index("Première gare") < documents.index("Deuxième gare")


def test_le_perimetre_se_remplit_quand_on_relance_la_collecte(base_propre):
    with connexion() as conn:
        conn.execute("DELETE FROM ministere WHERE nom = 'Ministère inventé pour le test'")
        nom = "Ministère inventé pour le test"
        premier = collecte.id_du_ministere(conn, nom, {})
        second = collecte.id_du_ministere(conn, nom, {nom: "Culture"})
        perimetre = conn.execute("SELECT perimetre FROM ministere WHERE id = %s", (second,))
        assert premier == second
        assert perimetre.fetchone()[0] == "Culture"
        conn.execute("DELETE FROM ministere WHERE id = %s", (second,))


@pytest.fixture
def fausse_base_du_senat():
    """Une petite copie de la table du Sénat, dans le schéma « questions », effacée à la fin.

    Garde-fou : si la base de test contient déjà une vraie table du Sénat (le dump
    restauré au mauvais endroit), le test s'arrête au lieu de l'effacer.
    """
    with connexion() as conn:
        existe = conn.execute("SELECT to_regclass('questions.tam_questions')").fetchone()[0]
        if existe is not None:
            pytest.fail("Un schéma « questions » existe déjà dans cette base : rien n'est effacé.")
        conn.execute("CREATE SCHEMA questions")
        conn.execute(
            """
            CREATE TABLE questions.tam_questions (
                id INTEGER, reference TEXT, titre TEXT, txtque TEXT, natquecod TEXT,
                datejodepot TIMESTAMP, mindepotlib TEXT, minreplib1 TEXT, nom TEXT,
                refquerappelee TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO questions.tam_questions VALUES
            (3, 'SEQTEST3', 'Gare fermée', 'M. X attire l''attention sur la gare.', 'QE',
             '2099-01-03', 'Transports ', 'Transports ', 'Auteur inventé', NULL),
            (4, 'SEQTEST4', 'Question orale', 'Un texte', 'QOSD',
             '2099-01-03', 'Transports', 'Transports', 'Auteur inventé', NULL),
            (5, 'SEQTEST5', 'Trop ancienne', 'Un texte', 'QE',
             '2016-12-31', 'Transports', 'Transports', 'Auteur inventé', NULL),
            (6, 'SEQTEST6', 'Gare fermée', 'M. X rappelle les termes de sa question', 'QE',
             '2099-06-03', 'Transports', 'Transports', 'Auteur inventé', 'SEQTEST3')
            """
        )
        conn.execute(
            """
            CREATE TABLE questions.tam_reponses (
                idque INTEGER, datejorep TIMESTAMP, txtrep TEXT, txterrrep TEXT
            )
            """
        )
        # SEQTEST3 a une réponse, avec un erratum ; SEQTEST4 (orale) aussi, mais elle n'est
        # pas collectée.
        conn.execute(
            """
            INSERT INTO questions.tam_reponses VALUES
            (3, '2099-02-01', ' La gare rouvrira. ', 'Lire : en mars.'),
            (4, '2099-02-01', 'Une réponse orale', '')
            """
        )
    yield os.environ["DATABASE_URL"]
    with connexion() as conn:
        conn.execute("DROP SCHEMA questions CASCADE")
        conn.execute("DELETE FROM question WHERE reference IN ('SEQTEST4', 'SEQTEST5', 'SEQTEST6')")


def test_collecter_la_base_du_senat(base_propre, fausse_base_du_senat):
    # Seule la question écrite depuis 2017 est gardée : ni l'orale, ni l'ancienne,
    # ni la question de rappel.
    assert collecte_base_senat.collecter(fausse_base_du_senat) == 1
    une = api_donnees.lire_une_question("SEQTEST3")
    assert une["ministere_reponse"] == "Transports"  # l'espace en trop est parti
    assert une["perimetre"] == "Transports"
    # Le texte est rangé, puis rendu par l'API, tel que le Sénat le publie.
    assert une["texte"] == "M. X attire l'attention sur la gare."


def lire_la_reponse(reference: str) -> tuple | None:
    """La date et le texte de la réponse rangée pour une question, ou None."""
    with connexion() as conn:
        return conn.execute(
            "SELECT date_publication, texte FROM reponse WHERE reference = %s", (reference,)
        ).fetchone()


def test_la_collecte_range_la_reponse_une_seule_fois(base_propre, fausse_base_du_senat):
    collecte_base_senat.collecter(fausse_base_du_senat)
    collecte_base_senat.collecter(fausse_base_du_senat)  # relancée : pas de doublon
    attendu = (datetime.date(2099, 2, 1), "Erratum : Lire : en mars.\n\nLa gare rouvrira.")
    assert lire_la_reponse("SEQTEST3") == attendu
    with connexion() as conn:
        nombre = conn.execute(
            "SELECT count(*) FROM reponse WHERE reference LIKE 'SEQTEST%'"
        ).fetchone()[0]
    assert nombre == 1  # ni la question orale, ni une deuxième copie


def test_la_comparaison_ne_lit_que_les_reponses_d_apres_l_entrainement(
    base_propre, fausse_base_du_senat
):
    collecte_base_senat.collecter(fausse_base_du_senat)  # une réponse, parue le 1er février 2099
    lue = comparer_aux_reponses.lire_les_reponses(datetime.date(2099, 1, 24))
    assert list(lue["repondant"]) == ["Transports"]
    assert list(lue["depot"]) == ["Transports"]
    # Une semaine plus tôt tout juste : le modèle a pu l'apprendre, elle est écartée.
    assert comparer_aux_reponses.lire_les_reponses(datetime.date(2099, 1, 25)).empty


def test_le_fichier_csv_n_efface_pas_la_reponse(base_propre, fausse_base_du_senat):
    collecte_base_senat.collecter(fausse_base_du_senat)
    collecte.charger(fichier_csv_avec_son_adresse())  # le fichier CSV n'a pas de réponse
    assert lire_la_reponse("SEQTEST3") is not None


def test_le_fichier_csv_n_efface_pas_le_texte(base_propre, fausse_base_du_senat):
    collecte_base_senat.collecter(fausse_base_du_senat)
    depuis_le_csv = pd.DataFrame(
        [
            {
                "reference": "SEQTEST3",
                "titre": "Gare fermée",
                "nature": "QE",
                "date_publication": "2099-01-03",
                "ministere_depot": "Transports",
                "ministere_reponse": None,
                "url": "http://s",
            }
        ]
    )
    collecte.charger(depuis_le_csv)
    with connexion() as conn:
        ligne = conn.execute(
            "SELECT texte, ministere_reponse_id FROM question WHERE reference = 'SEQTEST3'"
        ).fetchone()
    assert ligne[0] is not None  # le texte venu de la base du Sénat est toujours là
    assert ligne[1] is not None  # la réponse aussi


def test_la_base_du_senat_n_efface_pas_une_reponse_deja_la(base_propre, fausse_base_du_senat):
    with connexion() as conn:
        conn.execute("UPDATE questions.tam_questions SET minreplib1 = NULL")
    depuis_le_csv = pd.DataFrame(
        [
            {
                "reference": "SEQTEST3",
                "titre": "Gare fermée",
                "nature": "QE",
                "date_publication": "2099-01-03",
                "ministere_depot": "Transports",
                "ministere_reponse": "Transports",
                "url": "http://s",
            }
        ]
    )
    collecte.charger(depuis_le_csv)  # le fichier CSV, récent, connaît la réponse
    collecte_base_senat.collecter(fausse_base_du_senat)  # le dump, plus ancien, ne la connaît pas
    une = api_donnees.lire_une_question("SEQTEST3")
    assert une["ministere_reponse"] == "Transports"


ADRESSE_DE_TEST = "https://www.senat.fr/questions/base/2099/qSEQTEST3.html"


def fichier_csv_avec_son_adresse() -> pd.DataFrame:
    """La question SEQTEST3 comme le fichier CSV la donne : avec son adresse, sans texte."""
    return pd.DataFrame(
        [
            {
                "reference": "SEQTEST3",
                "titre": "Gare fermée",
                "nature": "QE",
                "date_publication": "2099-01-03",
                "ministere_depot": "Transports",
                "ministere_reponse": None,
                "url": ADRESSE_DE_TEST,
            }
        ]
    )


def adresse_en_base() -> str | None:
    """L'adresse rangée pour la question SEQTEST3."""
    with connexion() as conn:
        return conn.execute("SELECT url FROM question WHERE reference = 'SEQTEST3'").fetchone()[0]


def test_l_adresse_du_fichier_csv_est_rangee_apres_la_base_du_senat(
    base_propre, fausse_base_du_senat
):
    # L'ordre du README : la base du Sénat d'abord, qui n'a pas l'adresse, puis le fichier CSV.
    collecte_base_senat.collecter(fausse_base_du_senat)
    assert adresse_en_base() is None
    collecte.charger(fichier_csv_avec_son_adresse())
    assert adresse_en_base() == ADRESSE_DE_TEST


def test_la_base_du_senat_n_efface_pas_l_adresse_deja_la(base_propre, fausse_base_du_senat):
    # L'ordre inverse : le fichier CSV d'abord, puis la base du Sénat, sans adresse.
    collecte.charger(fichier_csv_avec_son_adresse())
    collecte_base_senat.collecter(fausse_base_du_senat)
    assert adresse_en_base() == ADRESSE_DE_TEST


def test_lire_les_mesures_du_controle_des_donnees(base_propre, fausse_base_du_senat):
    collecte_base_senat.collecter(fausse_base_du_senat)
    mesures = verifier_les_donnees.lire_les_mesures()
    assert mesures["exemples_par_perimetre"]["Transports"] >= 1  # SEQTEST3, question écrite
    assert mesures["titres_vides"] == 0
    assert "Transports" not in mesures["ministeres_sans_perimetre"]  # rattaché par perimetres.csv
    with connexion() as conn:
        collecte.id_du_ministere(conn, "Ministère inventé pour le contrôle", {})
    try:
        mesures = verifier_les_donnees.lire_les_mesures()
        assert "Ministère inventé pour le contrôle" in mesures["ministeres_sans_perimetre"]
    finally:
        with connexion() as conn:
            conn.execute("DELETE FROM ministere WHERE nom = 'Ministère inventé pour le contrôle'")


def adresse_de_la_copie_d_essai() -> str:
    """L'adresse d'une base à part, sur le même serveur que DATABASE_URL."""
    return conninfo.make_conninfo(os.environ["DATABASE_URL"], dbname="senat_source_essai")


def la_base_existe(nom: str) -> bool:
    """Vrai si le serveur a une base de ce nom."""
    with connexion() as conn:
        return (
            conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (nom,)).fetchone()
            is not None
        )


def test_mettre_a_jour_cree_restaure_collecte_puis_efface_la_copie(base_propre, monkeypatch):
    url_source = adresse_de_la_copie_d_essai()

    def fausse_archive(url, dossier):
        archive = dossier / "questions.zip"
        with zipfile.ZipFile(archive, "w") as contenu:
            contenu.writestr("questions.sql", "-- un dump d'essai")
        return archive

    def fausse_restauration(dump, utilisateur, nom_base):
        # La vraie passe par psql dans le conteneur ; ici, la même table en SQL.
        assert la_base_existe(nom_base)
        with psycopg.connect(url_source) as conn:
            conn.execute("CREATE SCHEMA questions")
            conn.execute(
                """
                CREATE TABLE questions.tam_questions (
                    id INTEGER, reference TEXT, titre TEXT, txtque TEXT, natquecod TEXT,
                    datejodepot TIMESTAMP, mindepotlib TEXT, minreplib1 TEXT,
                    refquerappelee TEXT
                )
                """
            )
            conn.execute(
                """
                INSERT INTO questions.tam_questions VALUES
                (1, 'SEQTEST1', 'Gare fermée', 'Un texte', 'QE', '2099-01-03',
                 'Transports', 'Transports', NULL)
                """
            )
            conn.execute(
                """
                CREATE TABLE questions.tam_reponses (
                    idque INTEGER, datejorep TIMESTAMP, txtrep TEXT, txterrrep TEXT
                )
                """
            )
            conn.execute(
                "INSERT INTO questions.tam_reponses VALUES (1, '2099-02-01', 'Rouverte.', NULL)"
            )

    monkeypatch.setattr(mettre_a_jour_base_senat, "telecharger_l_archive", fausse_archive)
    monkeypatch.setattr(mettre_a_jour_base_senat, "restaurer", fausse_restauration)
    total = mettre_a_jour_base_senat.mettre_a_jour(
        "http://essai/questions.zip", os.environ["DATABASE_URL"], url_source
    )
    assert total == 1
    assert api_donnees.lire_une_question("SEQTEST1")["perimetre"] == "Transports"
    assert lire_la_reponse("SEQTEST1") == (datetime.date(2099, 2, 1), "Rouverte.")
    assert not la_base_existe("senat_source_essai")  # la copie est effacée


def test_une_restauration_vide_est_refusee_et_la_copie_effacee(base_propre, monkeypatch):
    url_source = adresse_de_la_copie_d_essai()

    def fausse_archive(url, dossier):
        archive = dossier / "questions.zip"
        with zipfile.ZipFile(archive, "w") as contenu:
            contenu.writestr("questions.sql", "-- un dump vide")
        return archive

    monkeypatch.setattr(mettre_a_jour_base_senat, "telecharger_l_archive", fausse_archive)
    monkeypatch.setattr(mettre_a_jour_base_senat, "restaurer", lambda *args: None)
    avant = compter_les_questions()
    with pytest.raises(mettre_a_jour_base_senat.MiseAJourImpossible, match="incomplète"):
        mettre_a_jour_base_senat.mettre_a_jour(
            "http://essai/questions.zip", os.environ["DATABASE_URL"], url_source
        )
    assert compter_les_questions() == avant  # la base du projet n'est pas touchée
    assert not la_base_existe("senat_source_essai")


@pytest.fixture
def compte_de_test():
    """Crée un compte de test, puis l'efface (et son historique) à la fin."""
    email = "test-integration@exemple.fr"
    with connexion() as conn:
        conn.execute("DELETE FROM utilisateur WHERE email = %s", (email,))
    comptes.creer_un_compte(email, "un-mot-de-passe-solide")
    yield email
    with connexion() as conn:
        conn.execute("DELETE FROM utilisateur WHERE email = %s", (email,))


def test_compte_puis_historique(base_propre, compte_de_test):
    _, empreinte = comptes.trouver_un_compte(compte_de_test.upper())
    assert comptes.mot_de_passe_correct("un-mot-de-passe-solide", empreinte)
    assert comptes.trouver_un_compte("personne@exemple.fr") is None

    proposition = {"perimetre": "Transports", "score": 0.7}
    application.enregistrer_la_prediction(compte_de_test, "Gare fermée", proposition)
    historique = application.lire_l_historique(compte_de_test)
    assert [(h[0], h[1]) for h in historique] == [("Gare fermée", "Transports")]


def test_le_choix_se_garde_une_seule_fois_et_pour_son_compte(base_propre, compte_de_test):
    proposition = {"perimetre": "Transports", "score": 0.7}
    question = application.enregistrer_la_prediction(compte_de_test, "Gare fermée", proposition)
    identifiant, _ = comptes.trouver_un_compte(compte_de_test)
    # Un autre compte ne peut pas choisir à sa place.
    assert application.enregistrer_le_choix(identifiant + 1, question, "Culture") is None
    assert application.lire_l_historique(compte_de_test)[0][3] is None
    # Le premier choix est gardé, le second ne change rien.
    assert application.enregistrer_le_choix(identifiant, question, "Intérieur") == "Transports"
    assert application.enregistrer_le_choix(identifiant, question, "Culture") is None
    assert application.lire_l_historique(compte_de_test)[0][3] == "Intérieur"


def test_une_question_sans_compte_n_est_pas_gardee(base_propre):
    proposition = {"perimetre": "Transports", "score": 0.7}
    assert application.enregistrer_la_prediction("personne@exemple.fr", "x", proposition) is None


def test_le_tri_efface_seulement_l_historique_ancien(base_propre, compte_de_test):
    # Le tri vise toute la base : sur une base de développement, il fait le tri pour de vrai.
    with connexion() as conn:
        conn.execute(
            """
            INSERT INTO prediction (utilisateur_id, titre, perimetre_propose, score, cree_le)
            SELECT id, titre, 'Transports', 0.5, now() - age
            FROM utilisateur,
                 (VALUES ('Vieille question', interval '13 months'),
                         ('Question récente', interval '11 months')) AS essai (titre, age)
            WHERE email = %s
            """,
            (compte_de_test,),
        )
    assert tri_des_donnees.effacer_l_historique_ancien() >= 1
    historique = application.lire_l_historique(compte_de_test)
    assert [h[0] for h in historique] == ["Question récente"]


def test_effacer_un_compte_efface_aussi_son_historique(base_propre, compte_de_test):
    application.enregistrer_la_prediction(
        compte_de_test, "Gare fermée", {"perimetre": "Transports", "score": 0.7}
    )
    identifiant, _ = comptes.trouver_un_compte(compte_de_test)
    assert tri_des_donnees.effacer_un_compte(compte_de_test.upper()) is True
    assert comptes.trouver_un_compte(compte_de_test) is None
    with connexion() as conn:
        restantes = conn.execute(
            "SELECT count(*) FROM prediction WHERE utilisateur_id = %s", (identifiant,)
        ).fetchone()[0]
    assert restantes == 0
    assert tri_des_donnees.effacer_un_compte(compte_de_test) is False


def test_le_caractere_nul_est_refuse_sans_erreur_500(base_propre, compte_de_test, monkeypatch):
    # PostgreSQL ne range pas ce caractère : psycopg lève DataError.
    appli = TestClient(application.app, raise_server_exceptions=False)
    formulaire = {"email": "nul\x00@exemple.fr", "mot_de_passe": "un-mot-de-passe"}
    assert appli.post("/connexion", data=formulaire).status_code == 400

    propositions = [{"perimetre": "Transports", "score": 0.7}]
    monkeypatch.setattr(application, "proposer_des_ministeres", lambda titre, texte: propositions)
    appli.cookies.set("session", creer_jeton(compte_de_test, audience="application"))
    assert appli.post("/", data={"titre": "Police\x00 municipale"}).status_code == 400

    api = TestClient(api_donnees.app, raise_server_exceptions=False)
    entete = {"Authorization": f"Bearer {creer_jeton('test')}"}
    for adresse in ("/questions/%00", "/questions?perimetre=%00"):
        assert api.get(adresse, headers=entete).status_code == 400
