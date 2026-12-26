"""Tests de la comparaison du modèle avec les réponses arrivées après son entraînement."""

import datetime
import logging

import joblib
import pandas as pd
import pytest

from bloc2_modele import comparer_aux_reponses, entrainer

JOUR = "2026-12-09"


class FauxModele:
    """Un modèle de quatre ministères, qui range toujours ses propositions pareil : A, B, C, D."""

    def __init__(self):
        self.classes_ = pd.Series(["D", "C", "B", "A"]).to_numpy()

    def predict_proba(self, documents):
        return pd.DataFrame([[0.1, 0.2, 0.3, 0.4]] * len(documents)).to_numpy()


class FausseConnexion:
    """Remplace la base : rend les lignes données et garde les paramètres de la requête."""

    def __init__(self, lignes):
        self.lignes = lignes
        self.parametres = None

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        return None

    def execute(self, requete, parametres):
        self.parametres = parametres
        return self

    def fetchall(self):
        return self.lignes


@pytest.fixture
def dossier_du_modele(tmp_path, petits_exemples, monkeypatch):
    """Range un petit modèle dans un dossier d'essai, à la place de modele/."""
    modele = entrainer.creer_le_modele().fit(
        petits_exemples["document"], petits_exemples["perimetre"]
    )
    joblib.dump(modele, tmp_path / "modele.joblib")
    monkeypatch.setattr(comparer_aux_reponses, "DOSSIER_MODELE", tmp_path)
    return tmp_path


def prete_la_base(monkeypatch, lignes):
    connexion = FausseConnexion(lignes)
    monkeypatch.setattr(comparer_aux_reponses, "connexion", lambda: connexion)
    return connexion


def test_compter_les_bonnes_propositions():
    questions = pd.DataFrame({"document": ["a", "b", "c", "d"], "repondant": ["A", "C", "D", "Z"]})
    compte = comparer_aux_reponses.compter_les_bonnes_propositions(FauxModele(), questions)
    # A est premier, C est troisième, D est quatrième, et le modèle ne connaît pas Z.
    assert compte == {"questions": 4, "premier": 1, "dans_les_trois": 2}


def test_lire_les_reponses_laisse_passer_une_semaine(monkeypatch):
    texte = "M. Jean Dupont interroge M. le ministre des transports sur la gare."
    connexion = prete_la_base(monkeypatch, [("Une gare", texte, None, "Transports")])
    questions = comparer_aux_reponses.lire_les_reponses(datetime.date(2026, 12, 9))
    assert connexion.parametres == (datetime.date(2026, 12, 16),)
    assert "Dupont" not in questions.loc[0, "document"]  # préparé comme à l'entraînement
    assert questions.loc[0, "repondant"] == "Transports"


def test_main_ecrit_le_total_puis_les_questions_readressees(monkeypatch, caplog, dossier_du_modele):
    prete_la_base(
        monkeypatch,
        [
            ("fermeture de la ligne de train", None, "Transports", "Transports"),
            ("fermeture de la ligne de train", "", "Culture", "Transports"),
            ("fermeture de la ligne de train", None, None, "Culture"),
        ],
    )
    with caplog.at_level(logging.INFO):
        comparer_aux_reponses.main([JOUR])
    # Le petit modèle répond Transports en premier ; Culture est plus bas dans ses trois.
    assert (
        "Questions : 3 ; bon ministère en premier 2 (67 %), dans les trois 3 (100 %)" in caplog.text
    )
    assert (
        "Dont réadressées : 1 ; bon ministère en premier 1 (100 %), dans les trois 1 (100 %)"
        in caplog.text
    )


def test_main_sans_question_readressee_n_ecrit_que_le_total(monkeypatch, caplog, dossier_du_modele):
    prete_la_base(
        monkeypatch, [("fermeture de la ligne de train", None, "Transports", "Transports")]
    )
    with caplog.at_level(logging.INFO):
        comparer_aux_reponses.main([JOUR])
    assert "Questions : 1" in caplog.text
    assert "réadressées" not in caplog.text


def test_main_sans_reponse_nouvelle_le_dit(monkeypatch, caplog, dossier_du_modele):
    prete_la_base(monkeypatch, [])
    with caplog.at_level(logging.INFO):
        comparer_aux_reponses.main([JOUR])
    assert "rien à comparer" in caplog.text


def test_main_sans_modele_s_arrete(monkeypatch, caplog, tmp_path):
    monkeypatch.setattr(comparer_aux_reponses, "DOSSIER_MODELE", tmp_path)
    with pytest.raises(SystemExit) as arret:
        comparer_aux_reponses.main([JOUR])
    assert arret.value.code == 1
    assert "lancez d'abord l'entraînement" in caplog.text


@pytest.mark.parametrize("arguments", [[], ["hier"], ["09/12/2026"]])
def test_main_refuse_une_date_absente_ou_illisible(arguments):
    with pytest.raises(SystemExit) as arret:
        comparer_aux_reponses.main(arguments)
    assert arret.value.code == 2
