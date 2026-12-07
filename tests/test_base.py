"""Tests sur une vraie base PostgreSQL : la collecte écrit, l'API de données relit.

Ces tests ne tournent que si DATABASE_URL est donnée (sur GitHub Actions, ou
avec « docker compose up -d db »). Sinon, pytest les saute.
"""

import os
from pathlib import Path

import pandas as pd
import pytest

from bloc1_donnees import api_donnees, collecte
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
