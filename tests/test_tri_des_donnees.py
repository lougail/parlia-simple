"""Tests du tri des données personnelles (bloc 3), sans base : la connexion est simulée.

Les tests sur une vraie base PostgreSQL sont dans test_base.py.
"""

import logging

import psycopg
import pytest

from bloc3_application import tri_des_donnees


class FauxCurseur:
    def __init__(self, lignes_touchees: int) -> None:
        self.rowcount = lignes_touchees


class FausseConnexion:
    """Imite une connexion : note chaque requête, et dit combien de lignes elle a touchées."""

    def __init__(self, lignes_touchees: int = 0) -> None:
        self.lignes_touchees = lignes_touchees
        self.requetes: list[tuple[str, tuple]] = []

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        return False

    def execute(self, requete: str, parametres: tuple) -> FauxCurseur:
        self.requetes.append((requete, parametres))
        return FauxCurseur(self.lignes_touchees)


@pytest.fixture
def fausse_base(monkeypatch):
    conn = FausseConnexion(lignes_touchees=3)
    monkeypatch.setattr(tri_des_donnees, "connexion", lambda: conn)
    return conn


def test_effacer_l_historique_ancien_garde_12_mois(fausse_base):
    assert tri_des_donnees.effacer_l_historique_ancien() == 3
    requete, parametres = fausse_base.requetes[0]
    assert requete.startswith("DELETE FROM prediction")
    assert parametres == (12,)


def test_effacer_l_historique_avec_une_autre_duree(fausse_base):
    tri_des_donnees.effacer_l_historique_ancien(6)
    assert fausse_base.requetes[0][1] == (6,)


@pytest.mark.parametrize("mois", [0, -1])
def test_une_duree_nulle_ou_negative_est_refusee(fausse_base, mois):
    with pytest.raises(ValueError):
        tri_des_donnees.effacer_l_historique_ancien(mois)
    assert fausse_base.requetes == []  # rien n'est parti vers la base


def test_effacer_un_compte_cherche_l_email_en_minuscules(fausse_base):
    fausse_base.lignes_touchees = 1
    assert tri_des_donnees.effacer_un_compte("Louis@Exemple.fr") is True
    requete, parametres = fausse_base.requetes[0]
    assert requete.startswith("DELETE FROM utilisateur")
    assert parametres == ("louis@exemple.fr",)


def test_effacer_un_compte_inconnu(fausse_base):
    fausse_base.lignes_touchees = 0
    assert tri_des_donnees.effacer_un_compte("personne@exemple.fr") is False


def test_main_sans_argument_fait_le_tri_du_mois(fausse_base, monkeypatch, caplog):
    monkeypatch.setattr("sys.argv", ["tri_des_donnees"])
    with caplog.at_level(logging.INFO):
        tri_des_donnees.main()
    assert "3 prédiction(s) effacée(s)" in caplog.text


def test_main_efface_un_compte_sans_ecrire_son_email(fausse_base, monkeypatch, caplog):
    fausse_base.lignes_touchees = 1
    monkeypatch.setattr("sys.argv", ["tri_des_donnees", "--compte", "louis@exemple.fr"])
    with caplog.at_level(logging.INFO):
        tri_des_donnees.main()
    assert "Compte effacé" in caplog.text
    assert "louis@exemple.fr" not in caplog.text


def test_main_avec_un_compte_inconnu_previent(fausse_base, monkeypatch, caplog):
    fausse_base.lignes_touchees = 0
    monkeypatch.setattr("sys.argv", ["tri_des_donnees", "--compte", "personne@exemple.fr"])
    tri_des_donnees.main()
    assert "Aucun compte" in caplog.text
    assert "personne@exemple.fr" not in caplog.text


@pytest.mark.parametrize("arguments", [["--compte"], ["louis@exemple.fr"], ["--tout", "x"]])
def test_main_avec_de_mauvais_arguments_s_arrete(fausse_base, monkeypatch, arguments):
    monkeypatch.setattr("sys.argv", ["tri_des_donnees", *arguments])
    with pytest.raises(SystemExit, match="Usage"):
        tri_des_donnees.main()
    assert fausse_base.requetes == []


def test_sans_base_l_erreur_remonte(monkeypatch):
    def base_injoignable():
        raise psycopg.OperationalError("connexion refusée")

    monkeypatch.setattr(tri_des_donnees, "connexion", base_injoignable)
    with pytest.raises(psycopg.OperationalError):
        tri_des_donnees.effacer_l_historique_ancien()
