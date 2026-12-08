"""Tests du modèle et de son API (bloc 2), avec un petit modèle entraîné sur des titres inventés."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from bloc2_modele import api_modele, entrainer
from commun.securite import creer_jeton

client = TestClient(api_modele.app)


def entete():
    return {"Authorization": f"Bearer {creer_jeton('testeur')}"}


@pytest.fixture
def petit_modele(petits_exemples, monkeypatch):
    """Entraîne un modèle sur les exemples inventés, et le prête à l'API."""
    modele = entrainer.creer_le_modele().fit(petits_exemples["titre"], petits_exemples["perimetre"])
    monkeypatch.setattr(api_modele, "modele", modele)
    return modele


def test_garder_les_perimetres_frequents(petits_exemples):
    rare = petits_exemples.iloc[:1].assign(perimetre="Rare")
    exemples = entrainer.garder_les_perimetres_frequents(pd.concat([petits_exemples, rare]))
    assert "Rare" not in set(exemples["perimetre"])
    assert len(exemples) == len(petits_exemples)


def test_entrainer_et_evaluer_rend_des_scores_entre_0_et_1(petits_exemples):
    _, scores = entrainer.entrainer_et_evaluer(petits_exemples)
    assert scores["perimetres"] == 3
    assert scores["exemples_appris"] + scores["exemples_test"] == len(petits_exemples)
    for nom in ["exactitude", "exactitude_top_3", "f1_macro", "confiance_moyenne"]:
        assert 0 <= scores[nom] <= 1
    assert scores["exactitude_top_3"] == 1.0  # trois périmètres : le bon est toujours dans le top 3


def test_predire_sans_jeton_renvoie_401():
    assert client.post("/predire", json={"titre": "Fermeture d'une gare"}).status_code == 401


def test_predire_sans_modele_renvoie_503(monkeypatch):
    monkeypatch.setattr(api_modele, "modele", None)
    reponse = client.post("/predire", json={"titre": "Fermeture d'une gare"}, headers=entete())
    assert reponse.status_code == 503


def test_predire_un_titre_trop_court_renvoie_422(petit_modele):
    assert client.post("/predire", json={"titre": "abc"}, headers=entete()).status_code == 422


def test_predire_sans_titre_renvoie_422(petit_modele):
    assert client.post("/predire", json={}, headers=entete()).status_code == 422


def test_predire_rend_trois_propositions_triees(petit_modele):
    reponse = client.post(
        "/predire", json={"titre": "fermeture de la ligne de train"}, headers=entete()
    )
    assert reponse.status_code == 200
    propositions = reponse.json()["propositions"]
    assert len(propositions) == 3
    assert propositions[0]["perimetre"] == "Transports"
    scores = [p["score"] for p in propositions]
    assert scores == sorted(scores, reverse=True)


def test_predire_compte_dans_metrics(petit_modele):
    client.post("/predire", json={"titre": "musée et patrimoine"}, headers=entete())
    texte = client.get("/metrics").text
    assert 'parlia_predictions_total{perimetre="Culture"}' in texte
    assert "parlia_confiance_count" in texte


def test_sante_dit_si_le_modele_est_charge(petit_modele):
    assert client.get("/sante").json() == {"statut": "ok", "modele_charge": True}


def test_predire_un_titre_trop_long_renvoie_422(petit_modele):
    reponse = client.post("/predire", json={"titre": "x" * 501}, headers=entete())
    assert reponse.status_code == 422


def test_entrainer_sur_une_base_vide_s_arrete_avec_un_message(monkeypatch):
    monkeypatch.setattr(
        entrainer, "lire_les_exemples", lambda: pd.DataFrame(columns=["titre", "perimetre"])
    )
    with pytest.raises(SystemExit) as sortie:
        entrainer.main()
    assert "collecte" in str(sortie.value.code)
