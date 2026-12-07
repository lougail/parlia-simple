"""Tests sur une vraie base PostgreSQL : la collecte écrit, l'API de données relit.

Ces tests ne tournent que si DATABASE_URL est donnée (sur GitHub Actions, ou
avec « docker compose up -d db »). Sinon, pytest les saute.
"""

import os
from pathlib import Path

import pandas as pd
import pytest

from bloc1_donnees import api_donnees, collecte
from bloc3_application import app as application
from bloc3_application import comptes
from commun.base_de_donnees import connexion

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="pas de base PostgreSQL"),
]

REFERENCES = ("SEQTEST1", "SEQTEST2")


@pytest.fixture
def base_propre():
    """Crée les tables si besoin, puis efface les questions de test avant et après."""
    with connexion() as conn:
        conn.execute(Path("bloc1_donnees/schema.sql").read_text(encoding="utf-8"))
        conn.execute(Path("bloc3_application/schema_application.sql").read_text(encoding="utf-8"))
        conn.execute("DELETE FROM question WHERE reference = ANY(%s)", (list(REFERENCES),))
    yield
    with connexion() as conn:
        conn.execute("DELETE FROM question WHERE reference = ANY(%s)", (list(REFERENCES),))


def test_charger_puis_relire(base_propre):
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
    assert collecte.charger(tableau) == 2  # relancer ne copie rien deux fois

    une = api_donnees.lire_une_question("SEQTEST2")
    assert une["ministere_depot"] == "Intérieur (MD)"
    assert une["ministere_reponse"] is None

    recentes = api_donnees.lire_questions(limite=2, perimetre="Transports")
    assert recentes[0]["reference"] == "SEQTEST1"
    assert recentes[0]["perimetre"] == "Transports"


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
