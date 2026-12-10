"""Tests des vecteurs (embeddings) et de la recherche sur une vraie base PostgreSQL.

Ces tests ne tournent que si DATABASE_URL est donnée (sur GitHub Actions, ou
avec une base jetable). Aucun appel ne part chez Mistral : les vecteurs sont
inventés par demander_des_vecteurs, remplacée par une fausse fonction.
"""

import os
from pathlib import Path

import numpy as np
import pytest

from bloc2_service_ia import calculer_les_embeddings, configuration, repondre
from commun.base_de_donnees import connexion

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="pas de base PostgreSQL"),
]

REFERENCES = ["SEQRAG1", "SEQRAG2", "SEQRAG3"]

# Un faux vecteur par sujet : le frelon et la gare n'ont rien en commun.
FRELON = np.zeros(configuration.DIMENSION, dtype=np.float32)
FRELON[0] = 1.0
GARE = np.zeros(configuration.DIMENSION, dtype=np.float32)
GARE[1] = 1.0


def faux_vecteurs(textes: list[str], commande: str) -> np.ndarray:
    """Un faux vecteur par texte : FRELON si le texte parle du frelon, GARE sinon."""
    return np.array([FRELON if "frelon" in t.lower() else GARE for t in textes])


def effacer() -> None:
    """Efface les vecteurs, les réponses, puis les questions de ce test."""
    with connexion() as conn:
        conn.execute("DELETE FROM embedding_question WHERE reference = ANY(%s)", (REFERENCES,))
        conn.execute("DELETE FROM reponse WHERE reference = ANY(%s)", (REFERENCES,))
        conn.execute("DELETE FROM question WHERE reference = ANY(%s)", (REFERENCES,))


@pytest.fixture
def trois_questions(monkeypatch):
    """Deux questions répondues, sur le frelon et sur une gare, et une sans réponse.

    Le calcul ne voit que les questions de ce test : la base de test peut en
    contenir d'autres, qu'un vecteur empêcherait ensuite d'effacer.
    """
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
    lire = calculer_les_embeddings.lire_les_questions_a_calculer
    monkeypatch.setattr(
        calculer_les_embeddings,
        "lire_les_questions_a_calculer",
        lambda nombre: [q for q in lire(None) if q[0] in REFERENCES],
    )
    monkeypatch.setattr(calculer_les_embeddings, "demander_des_vecteurs", faux_vecteurs)
    monkeypatch.setattr(repondre, "demander_des_vecteurs", faux_vecteurs)
    yield
    effacer()


def vecteurs_ranges() -> dict[str, tuple[str, int]]:
    """Pour chaque question de ce test qui a un vecteur : le modèle et la taille en octets."""
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT reference, modele, length(vecteur) FROM embedding_question"
            " WHERE reference = ANY(%s)",
            (REFERENCES,),
        ).fetchall()
    return {reference: (modele, taille) for reference, modele, taille in lignes}


def test_calculer_range_un_vecteur_par_question_repondue_une_seule_fois(trois_questions):
    assert calculer_les_embeddings.calculer() == 2
    assert vecteurs_ranges() == {
        "SEQRAG1": ("mistral-embed-2312", 4096),
        "SEQRAG2": ("mistral-embed-2312", 4096),
    }  # SEQRAG3 n'a pas de réponse : pas de vecteur
    assert calculer_les_embeddings.calculer() == 0  # relancé : rien à refaire


def test_un_vecteur_d_un_autre_modele_est_recalcule(trois_questions):
    with connexion() as conn:
        conn.execute(
            "INSERT INTO embedding_question VALUES ('SEQRAG1', 'ancien-modele', %s)",
            (GARE.tobytes(),),
        )
    assert calculer_les_embeddings.calculer() == 2
    assert vecteurs_ranges()["SEQRAG1"] == ("mistral-embed-2312", 4096)


def test_chercher_trouve_la_question_de_meme_sens(trois_questions):
    calculer_les_embeddings.calculer()
    references, vecteurs = repondre.lire_les_vecteurs()
    assert vecteurs.shape[1] == configuration.DIMENSION
    assert "SEQRAG1" in references
    sources = repondre.chercher_les_questions_proches(
        "Que faire contre le frelon ?", nombre=1, seuil=0.5
    )
    assert [s.reference for s in sources] == ["SEQRAG1"]
    assert sources[0].score == pytest.approx(1.0)
    assert sources[0].texte_reponse == "Un plan national de lutte est publié."


def test_calculer_avec_un_nombre_sur_la_vraie_requete(trois_questions):
    questions = calculer_les_embeddings.REQUETE_A_CALCULER
    with connexion() as conn:
        lignes = conn.execute(
            questions, {"modele": configuration.MODELE_D_EMBEDDINGS, "nombre": 1}
        ).fetchall()
    assert len(lignes) == 1  # LIMIT avec un nombre


def test_un_vecteur_abime_est_ignore_a_la_lecture(trois_questions):
    with connexion() as conn:
        conn.execute(
            "INSERT INTO embedding_question VALUES ('SEQRAG1', %s, %s)",
            (configuration.MODELE_D_EMBEDDINGS, b"trop court"),
        )
    references, vecteurs = repondre.lire_les_vecteurs()
    assert "SEQRAG1" not in references
    assert vecteurs.shape[1] == configuration.DIMENSION
