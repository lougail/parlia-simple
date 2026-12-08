"""Tests de l'incident du remaniement (ticket #4).

Un remaniement crée un ministère dont le nom n'est pas dans perimetres.csv.
Avant le correctif, ses questions étaient ignorées en silence. Ces tests
vérifient que la collecte le dit, que l'API de données publie le nombre de
ministères sans portefeuille pour Prometheus, et que l'alerte existe.
"""

import math
from pathlib import Path

import pandas as pd
import psycopg
from fastapi.testclient import TestClient

from bloc1_donnees import api_donnees, collecte

NOUVEAU_NOM = "Santé, solidarités et territoires"  # inventé, sur le modèle d'un remaniement


class FausseConnexion:
    """Imite une connexion : chaque requête rend la ligne (valeur,)."""

    def __init__(self, valeur=1):
        self.valeur = valeur

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        return False

    def execute(self, requete, parametres=None):
        return self

    def fetchone(self):
        return (self.valeur,)


def une_question(ministere: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "reference": "SEQINCIDENT1",
                "titre": "Fermeture des maternités en zone rurale",
                "nature": "QE",
                "date_publication": "2026-12-08",
                "ministere_depot": ministere,
                "ministere_reponse": ministere,
                "url": None,
            }
        ]
    )


def test_ministeres_inconnus_les_nomme_une_fois_chacun():
    perimetres = {"Culture": "Culture"}
    tableau = pd.concat([une_question(NOUVEAU_NOM), une_question("Culture")])
    assert collecte.ministeres_inconnus(tableau, perimetres) == [NOUVEAU_NOM]


def test_ministeres_inconnus_ignore_les_cases_vides():
    tableau = une_question("Culture")
    tableau["ministere_reponse"] = None  # une question sans réponse
    assert collecte.ministeres_inconnus(tableau, {"Culture": "Culture"}) == []


def test_ministeres_inconnus_d_un_tableau_vide():
    vide = pd.DataFrame(columns=["ministere_depot", "ministere_reponse"])
    assert collecte.ministeres_inconnus(vide, {}) == []


def test_la_collecte_previent_quand_un_ministere_n_a_pas_de_portefeuille(monkeypatch, caplog):
    monkeypatch.setattr(collecte, "connexion", FausseConnexion)
    with caplog.at_level("WARNING"):
        collecte.charger(une_question(NOUVEAU_NOM))
    assert NOUVEAU_NOM in caplog.text
    assert "perimetres.csv" in caplog.text


def test_la_collecte_se_tait_quand_tout_est_rattache(monkeypatch, caplog):
    monkeypatch.setattr(collecte, "connexion", FausseConnexion)
    with caplog.at_level("WARNING"):
        collecte.charger(une_question("Culture"))
    assert caplog.text == ""


def test_l_api_de_donnees_publie_le_nombre_de_ministeres_sans_portefeuille(monkeypatch):
    monkeypatch.setattr(api_donnees, "connexion", lambda: FausseConnexion(valeur=2))
    texte = TestClient(api_donnees.app).get("/metrics").text
    assert "parlia_ministeres_sans_perimetre 2.0" in texte


def test_sans_base_la_mesure_est_inconnue_et_metrics_repond(monkeypatch, caplog):
    def panne():
        raise psycopg.OperationalError("la base ne répond pas")

    monkeypatch.setattr(api_donnees, "connexion", panne)
    with caplog.at_level("ERROR", logger="api_donnees"):
        assert math.isnan(api_donnees.compter_les_ministeres_sans_perimetre())
    assert "nombre de ministères sans portefeuille inconnu" in caplog.text
    assert TestClient(api_donnees.app).get("/metrics").status_code == 200


def test_la_regle_d_alerte_existe():
    # Que la règle sonne vraiment, on l'a vu dans un Prometheus jetable :
    # docs/executions/2026-12-08-incident-remaniement.md
    racine = Path(__file__).parent.parent
    regles = (racine / "monitoring" / "alertes.yml").read_text(encoding="utf-8")
    assert "alert: MinistereSansPortefeuille" in regles
    assert "parlia_ministeres_sans_perimetre > 0" in regles
