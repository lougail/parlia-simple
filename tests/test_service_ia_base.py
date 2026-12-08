"""Tests du service d'IA sur une vraie base PostgreSQL : étiqueter, puis valider.

Le service est simulé ; la base est vraie. Ces tests ne tournent que si
DATABASE_URL est donnée (sur GitHub Actions, ou avec une base jetable).
"""

import os
from pathlib import Path

import psycopg
import pytest

from bloc2_service_ia import client_mistral, etiqueter, mesurer, valider
from bloc2_service_ia.client_mistral import Reponse
from commun.base_de_donnees import connexion

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="pas de base PostgreSQL"),
]

REFERENCES = ["SEQIA1", "SEQIA2", "SEQIA3"]


def effacer() -> None:
    """Efface les propositions et les questions de ce test."""
    with connexion() as conn:
        conn.execute("DELETE FROM proposition_service_ia WHERE reference = ANY(%s)", (REFERENCES,))
        conn.execute("DELETE FROM question WHERE reference = ANY(%s)", (REFERENCES,))


@pytest.fixture
def trois_questions(monkeypatch, tmp_path):
    """Deux questions sans réponse, très récentes, et une avec réponse."""
    monkeypatch.setattr(client_mistral, "FICHIER_DES_APPELS", tmp_path / "appels.csv")
    with connexion() as conn:
        conn.execute(Path("bloc1_donnees/schema.sql").read_text(encoding="utf-8"))
    effacer()
    with connexion() as conn:
        conn.execute(
            "INSERT INTO ministere (nom, perimetre) VALUES ('Culture', 'Culture') "
            "ON CONFLICT (nom) DO NOTHING"
        )
        culture = conn.execute("SELECT id FROM ministere WHERE nom = 'Culture'").fetchone()[0]
        conn.execute(
            "INSERT INTO question (reference, titre, nature, date_publication, ministere_reponse_id)"
            " VALUES ('SEQIA1', 'Musée fermé', 'QE', '2999-01-02', NULL),"
            " ('SEQIA2', 'Théâtre fermé', 'QE', '2999-01-01', NULL),"
            " ('SEQIA3', 'Bibliothèque', 'QE', '2999-01-03', %s)",
            (culture,),
        )
    yield
    effacer()


def test_etiqueter_puis_valider(monkeypatch, trois_questions):
    monkeypatch.setattr(
        etiqueter,
        "proposer_un_portefeuille",
        lambda titre, texte, commande: Reponse("étiquette", "Culture", "{}", 900, 8, 0.4, "x"),
    )
    resultat = etiqueter.etiqueter(2)
    assert resultat["etiquettes"] == 2

    with connexion() as conn:
        rangees = conn.execute(
            "SELECT reference, portefeuille, modele, version_consigne, statut"
            " FROM proposition_service_ia WHERE reference = ANY(%s) ORDER BY reference",
            (REFERENCES,),
        ).fetchall()
    assert rangees == [
        ("SEQIA1", "Culture", "mistral-small-2603", "consigne-v1", "à valider"),
        ("SEQIA2", "Culture", "mistral-small-2603", "consigne-v1", "à valider"),
    ]

    # Une question déjà proposée n'est pas reproposée.
    assert "SEQIA1" not in [r for r, _, _ in etiqueter.lire_les_questions_a_etiqueter(1000)]

    a_valider = [p for p in valider.lire_les_propositions_a_valider() if p[1] in REFERENCES]
    assert [p[2] for p in a_valider] == ["Musée fermé", "Théâtre fermé"]
    valider.enregistrer_la_decision(a_valider[0][0], "validée")
    valider.enregistrer_la_decision(a_valider[1][0], "refusée")
    with connexion() as conn:
        statuts = conn.execute(
            "SELECT statut, decide_le IS NOT NULL FROM proposition_service_ia"
            " WHERE reference = ANY(%s) ORDER BY reference",
            (REFERENCES,),
        ).fetchall()
    assert statuts == [("validée", True), ("refusée", True)]


def test_la_base_refuse_un_statut_inconnu(trois_questions):
    with pytest.raises(psycopg.errors.CheckViolation), connexion() as conn:
        conn.execute(
            "INSERT INTO proposition_service_ia"
            " (reference, portefeuille, modele, version_consigne, statut)"
            " VALUES ('SEQIA1', 'Culture', 'm', 'c', 'peut-être')"
        )


def test_lire_les_questions_repondues(trois_questions):
    questions = mesurer.lire_les_questions_repondues()
    ligne = questions[questions["reference"] == "SEQIA3"].iloc[0]
    assert ligne["perimetre"] == "Culture"
    assert "SEQIA1" not in set(questions["reference"])
