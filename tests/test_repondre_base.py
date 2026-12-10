"""Tests de la recherche des questions proches sur une vraie base PostgreSQL.

Ces tests ne tournent que si DATABASE_URL est donnée (sur GitHub Actions, ou
avec une base jetable). Aucun appel ne part chez Mistral.
"""

import os
from pathlib import Path

import pytest

from bloc2_service_ia import repondre
from commun.base_de_donnees import connexion

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="pas de base PostgreSQL"),
]

REFERENCES = ["SEQRAG1", "SEQRAG2", "SEQRAG3"]


def effacer() -> None:
    """Efface les réponses, puis les questions de ce test."""
    with connexion() as conn:
        conn.execute("DELETE FROM reponse WHERE reference = ANY(%s)", (REFERENCES,))
        conn.execute("DELETE FROM question WHERE reference = ANY(%s)", (REFERENCES,))


@pytest.fixture
def trois_questions():
    """Deux questions répondues, sur le frelon et sur une gare, et une sans réponse."""
    with connexion() as conn:
        conn.execute(Path("bloc1_donnees/schema.sql").read_text(encoding="utf-8"))
    effacer()
    with connexion() as conn:
        conn.execute(
            "INSERT INTO question (reference, titre, nature, date_publication, texte) VALUES"
            " ('SEQRAG1', 'Lutte contre le frelon asiatique', 'QE', '2099-01-01',"
            "  'Les apiculteurs subissent les attaques du frelon asiatique.'),"
            " ('SEQRAG2', 'Fermeture de la gare de Trifouilly', 'QE', '2099-01-02',"
            "  'La gare de Trifouilly va fermer.'),"
            " ('SEQRAG3', 'Frelon asiatique et ruchers', 'QE', '2099-01-03',"
            "  'Le frelon asiatique détruit les ruchers.')"
        )
        conn.execute(
            "INSERT INTO reponse (reference, date_publication, texte) VALUES"
            " ('SEQRAG1', '2099-02-01', 'Un plan national de lutte est publié.'),"
            " ('SEQRAG2', '2099-02-02', 'La gare restera ouverte.')"
        )
    yield
    effacer()


def test_chercher_trouve_la_question_proche_qui_a_une_reponse(trois_questions):
    sources = repondre.chercher_les_questions_proches("Que faire contre le frelon asiatique ?")
    references = [s.reference for s in sources]
    assert references[0] == "SEQRAG1"
    assert "SEQRAG3" not in references  # sans réponse : rien à citer
    assert sources[0].texte_reponse == "Un plan national de lutte est publié."


def test_chercher_une_question_hors_sujet_ne_trouve_rien(trois_questions):
    sources = repondre.chercher_les_questions_proches("Recette de la tarte aux pommes", seuil=0.04)
    assert [s for s in sources if s.reference in REFERENCES] == []


def test_chercher_une_question_faite_de_mots_vides(trois_questions):
    # plainto_tsquery ne garde aucun mot : la recherche ne trouve rien, sans erreur.
    assert repondre.chercher_les_questions_proches("de la du ?!") == []
