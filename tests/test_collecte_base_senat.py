"""Tests de la collecte depuis la base du Sénat (bloc 1), sans base : les connexions sont simulées.

Le test sur une vraie base PostgreSQL est dans test_base.py.
"""

import datetime
import re

import psycopg
import pytest

from bloc1_donnees import collecte_base_senat

# Les colonnes de l'auteur et de son groupe politique, que la requête ne doit jamais lire.
COLONNES_DE_L_AUTEUR = [
    "matricule",
    "nom",
    "prenom",
    "nomtechnique",
    "codequalite",
    "cirnum",
    "circonscription",
    "groupe",
    "ratgrp",
]


class FauxCurseur:
    """Imite un curseur nommé : rend les lignes par lots, puis une liste vide."""

    def __init__(self, lignes):
        self.lots = [lignes[i : i + 2] for i in range(0, len(lignes), 2)]

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        return False

    def execute(self, requete):
        self.requete = requete

    def fetchmany(self, taille):
        return self.lots.pop(0) if self.lots else []


class FausseConnexion:
    def __init__(self, lignes):
        self.lignes = lignes

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        return False

    def cursor(self, name):
        assert name, "le curseur doit avoir un nom : il lit par lots, côté serveur"
        return FauxCurseur(self.lignes)


def une_ligne(reference, titre="Un titre", ministere=" Intérieur ", rappelee=None):
    """Une ligne telle que la requête la rend, dans l'ordre de COLONNES."""
    date = datetime.date(2020, 1, 2)
    return (reference, titre, "Un texte", "QE", date, ministere, ministere, rappelee, None, None)


def test_la_requete_ne_lit_pas_l_auteur():
    requete = collecte_base_senat.lire_la_requete()
    select = requete.split("SELECT", 1)[1].split("FROM", 1)[0]  # la liste des colonnes lues
    for colonne in COLONNES_DE_L_AUTEUR:
        assert re.search(rf"\b{colonne}\b", select) is None, colonne
    assert "txtque AS texte" in select


def test_la_requete_filtre_les_questions_ecrites_depuis_2017():
    requete = collecte_base_senat.lire_la_requete()
    assert "natquecod = 'QE'" in requete
    assert "datejodepot >= '2017-01-01'" in requete


def test_collecter_range_chaque_lot_nettoye(monkeypatch):
    lignes = [une_ligne("SEQ1"), une_ligne("SEQ2"), une_ligne("SEQ3", titre="   ")]
    ranges = []
    monkeypatch.setattr(collecte_base_senat.psycopg, "connect", lambda url: FausseConnexion(lignes))
    monkeypatch.setattr(
        collecte_base_senat, "charger", lambda tableau: ranges.append(tableau) or len(tableau)
    )
    assert collecte_base_senat.collecter("postgresql://source") == 2  # SEQ3 n'a pas de titre
    assert len(ranges) == 2  # deux lots
    assert ranges[0].iloc[0]["ministere_reponse"] == "Intérieur"  # espaces enlevés
    assert ranges[0].iloc[0]["texte"] == "Un texte"


def test_collecter_ecarte_les_questions_de_rappel(monkeypatch):
    lignes = [une_ligne("SEQ1"), une_ligne("SEQ2", rappelee="SEQ1")]
    ranges = []
    monkeypatch.setattr(collecte_base_senat.psycopg, "connect", lambda url: FausseConnexion(lignes))
    monkeypatch.setattr(
        collecte_base_senat, "charger", lambda tableau: ranges.append(tableau) or len(tableau)
    )
    assert collecte_base_senat.collecter("postgresql://source") == 1
    assert list(ranges[0]["reference"]) == ["SEQ1"]


def test_la_requete_lit_la_reponse_du_ministre():
    requete = collecte_base_senat.lire_la_requete()
    assert "LEFT JOIN questions.tam_reponses" in requete  # une question sans réponse reste
    assert "AS texte_reponse" in requete
    assert "datejorep::date AS date_reponse" in requete


def test_collecter_garde_la_reponse_nettoyee(monkeypatch):
    reponse = (
        "SEQ1",
        "Un titre",
        "Un texte",
        "QE",
        datetime.date(2020, 1, 2),
        "Intérieur",
        "Intérieur",
        None,
        "  La réponse.  ",
        datetime.date(2020, 3, 1),
    )
    ranges = []
    monkeypatch.setattr(
        collecte_base_senat.psycopg, "connect", lambda url: FausseConnexion([reponse])
    )
    monkeypatch.setattr(
        collecte_base_senat, "charger", lambda tableau: ranges.append(tableau) or len(tableau)
    )
    collecte_base_senat.collecter("postgresql://source")
    assert ranges[0].iloc[0]["texte_reponse"] == "La réponse."  # espaces enlevés
    assert ranges[0].iloc[0]["date_reponse"] == datetime.date(2020, 3, 1)


def test_la_requete_lit_la_reference_de_la_question_rappelee():
    requete = collecte_base_senat.lire_la_requete()
    assert "refquerappelee AS reference_rappelee" in requete


def test_collecter_une_base_vide(monkeypatch):
    monkeypatch.setattr(collecte_base_senat.psycopg, "connect", lambda url: FausseConnexion([]))
    assert collecte_base_senat.collecter("postgresql://source") == 0


def test_main_sans_la_variable_s_arrete(monkeypatch):
    monkeypatch.delenv("SENAT_SOURCE_URL", raising=False)
    with pytest.raises(SystemExit) as sortie:
        collecte_base_senat.main()
    assert sortie.value.code == 1


def test_main_sans_l_adresse_de_la_base_de_parlia_s_arrete(monkeypatch):
    monkeypatch.setenv("SENAT_SOURCE_URL", "postgresql://source")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as sortie:
        collecte_base_senat.main()
    assert sortie.value.code == 1


def test_la_base_du_senat_est_lue_en_lecture_seule(monkeypatch):
    connexion = FausseConnexion([])
    monkeypatch.setattr(collecte_base_senat.psycopg, "connect", lambda url: connexion)
    collecte_base_senat.collecter("postgresql://source")
    assert connexion.read_only is True


def test_main_quand_la_base_ne_repond_pas(monkeypatch, caplog):
    def panne(url):
        raise psycopg.OperationalError('could not translate host name "secret@db"')

    monkeypatch.setenv("SENAT_SOURCE_URL", "postgresql://source")
    monkeypatch.setenv("DATABASE_URL", "postgresql://parlia")
    monkeypatch.setattr(collecte_base_senat.psycopg, "connect", panne)
    with pytest.raises(SystemExit) as sortie:
        collecte_base_senat.main()
    assert sortie.value.code == 1
    assert "Connexion impossible (OperationalError)" in caplog.text
    assert "secret" not in caplog.text  # un morceau de mot de passe n'arrive pas au journal


def test_main_quand_le_dump_n_est_pas_restaure(monkeypatch):
    def table_absente(url):
        raise psycopg.errors.UndefinedTable('relation "questions.tam_questions" does not exist')

    monkeypatch.setenv("SENAT_SOURCE_URL", "postgresql://source")
    monkeypatch.setenv("DATABASE_URL", "postgresql://parlia")
    monkeypatch.setattr(collecte_base_senat, "collecter", table_absente)
    with pytest.raises(SystemExit) as sortie:
        collecte_base_senat.main()
    assert sortie.value.code == 1


def test_main_qui_reussit(monkeypatch, caplog):
    monkeypatch.setenv("SENAT_SOURCE_URL", "postgresql://source")
    monkeypatch.setenv("DATABASE_URL", "postgresql://parlia")
    monkeypatch.setattr(collecte_base_senat, "collecter", lambda url: 3)
    with caplog.at_level("INFO"):
        collecte_base_senat.main()
    assert "3 questions" in caplog.text
