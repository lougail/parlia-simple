"""Tests des deux gardes de la chaîne du modèle : le contrôle des données et la validation."""

import json
from datetime import date

import pandas as pd
import pytest

from bloc2_modele import entrainer, valider_le_modele, verifier_les_donnees


def bonnes_mesures() -> dict:
    """Des mesures qui passent les quatre contrôles : 22 périmètres de 100 exemples."""
    return {
        "exemples_par_perimetre": {f"Périmètre {i}": 100 for i in range(22)},
        "titres_vides": 0,
        "ministeres_sans_perimetre": [],
    }


def test_des_donnees_valides_ne_donnent_aucun_probleme():
    assert verifier_les_donnees.trouver_les_problemes(bonnes_mesures()) == []


def test_trop_peu_d_exemples():
    mesures = bonnes_mesures()
    mesures["exemples_par_perimetre"] = {f"Périmètre {i}": 40 for i in range(22)}  # 880
    problemes = verifier_les_donnees.trouver_les_problemes(mesures)
    assert problemes == ["880 exemples, il en faut au moins 1000"]


def test_une_base_vide():
    mesures = bonnes_mesures()
    mesures["exemples_par_perimetre"] = {}
    problemes = verifier_les_donnees.trouver_les_problemes(mesures)
    assert len(problemes) == 2  # pas assez d'exemples, pas assez de périmètres


def test_un_titre_vide():
    mesures = bonnes_mesures()
    mesures["titres_vides"] = 3
    assert verifier_les_donnees.trouver_les_problemes(mesures) == ["3 questions ont un titre vide"]


def test_un_ministere_sans_perimetre_est_nomme():
    mesures = bonnes_mesures()
    mesures["ministeres_sans_perimetre"] = ["Ministère inventé"]
    problemes = verifier_les_donnees.trouver_les_problemes(mesures)
    assert problemes == ["le ministère « Ministère inventé » n'a pas de périmètre (perimetres.csv)"]


def test_trop_peu_de_perimetres_ont_assez_d_exemples():
    mesures = bonnes_mesures()
    # 19 périmètres de 100 exemples, et 3 qui n'en ont que 5 : 19 < 20.
    mesures["exemples_par_perimetre"] = {f"Grand {i}": 100 for i in range(19)}
    mesures["exemples_par_perimetre"].update({f"Petit {i}": 5 for i in range(3)})
    problemes = verifier_les_donnees.trouver_les_problemes(mesures)
    assert problemes == ["19 périmètres ont au moins 10 exemples, il en faut au moins 20"]


def test_main_s_arrete_quand_les_donnees_sont_mauvaises(monkeypatch):
    mesures = bonnes_mesures()
    mesures["titres_vides"] = 1
    monkeypatch.setattr(verifier_les_donnees, "lire_les_mesures", lambda: mesures)
    with pytest.raises(SystemExit) as sortie:
        verifier_les_donnees.main()
    assert sortie.value.code == 1


def test_main_passe_quand_les_donnees_sont_bonnes(monkeypatch, caplog):
    monkeypatch.setattr(verifier_les_donnees, "lire_les_mesures", bonnes_mesures)
    with caplog.at_level("INFO"):
        verifier_les_donnees.main()
    assert "Données valides" in caplog.text


def test_le_modele_au_seuil_est_accepte():
    assert valider_le_modele.modele_accepte({"exactitude_top_3": 0.65}, 0.65)
    assert valider_le_modele.modele_accepte({"exactitude_top_3": 0.94}, 0.65)


def test_le_modele_sous_le_seuil_est_refuse():
    assert not valider_le_modele.modele_accepte({"exactitude_top_3": 0.649}, 0.65)


def test_le_seuil_vient_du_code_par_defaut(monkeypatch):
    monkeypatch.delenv("SEUIL_FORCE", raising=False)
    assert valider_le_modele.lire_le_seuil() == valider_le_modele.SEUIL_TOP_3
    monkeypatch.setenv("SEUIL_FORCE", "")  # l'entrée vide de la chaîne lancée à la main
    assert valider_le_modele.lire_le_seuil() == valider_le_modele.SEUIL_TOP_3


def test_le_seuil_peut_etre_force(monkeypatch):
    monkeypatch.setenv("SEUIL_FORCE", "0.99")
    assert valider_le_modele.lire_le_seuil() == 0.99


def test_le_seuil_force_ne_peut_pas_baisser(monkeypatch):
    monkeypatch.setenv("SEUIL_FORCE", "0")
    assert valider_le_modele.lire_le_seuil() == valider_le_modele.SEUIL_TOP_3


def test_le_controle_compte_les_memes_exemples_que_l_entrainement():
    # Si l'une des deux requêtes change sans l'autre, le contrôle mentirait.
    def condition(requete: str) -> str:
        return " ".join(
            requete.split("WHERE", 1)[1].split("GROUP BY")[0].split("ORDER BY")[0].split()
        )

    assert condition(verifier_les_donnees.REQUETE_EXEMPLES_PAR_PERIMETRE) == condition(
        entrainer.REQUETE_EXEMPLES
    )


@pytest.fixture
def scores_ecrits(tmp_path, monkeypatch):
    """Écrit un fichier de scores d'essai, et le donne au script à la place du vrai."""
    chemin = tmp_path / "scores.json"
    chemin.write_text(json.dumps({"exactitude_top_3": 0.74}), encoding="utf-8")
    monkeypatch.setattr(valider_le_modele, "FICHIER_SCORES", chemin)
    return chemin


def test_main_accepte_un_bon_modele(scores_ecrits, monkeypatch, caplog):
    monkeypatch.delenv("SEUIL_FORCE", raising=False)
    with caplog.at_level("INFO"):
        valider_le_modele.main()
    assert "Modèle accepté" in caplog.text


def test_main_refuse_un_modele_sous_le_seuil_force(scores_ecrits, monkeypatch):
    monkeypatch.setenv("SEUIL_FORCE", "0.99")
    with pytest.raises(SystemExit) as sortie:
        valider_le_modele.main()
    assert sortie.value.code == 1


def test_main_refuse_un_seuil_qui_n_est_pas_un_nombre(scores_ecrits, monkeypatch):
    monkeypatch.setenv("SEUIL_FORCE", "beaucoup")
    with pytest.raises(SystemExit) as sortie:
        valider_le_modele.main()
    assert sortie.value.code == 1


def test_main_sans_scores_s_arrete(tmp_path, monkeypatch):
    monkeypatch.setattr(valider_le_modele, "FICHIER_SCORES", tmp_path / "absent.json")
    with pytest.raises(SystemExit) as sortie:
        valider_le_modele.main()
    assert sortie.value.code == 1


def test_lire_les_scores(tmp_path):
    chemin = tmp_path / "scores.json"
    chemin.write_text('{"exactitude_top_3": 0.5}', encoding="utf-8")
    assert valider_le_modele.lire_les_scores(chemin) == {"exactitude_top_3": 0.5}


@pytest.mark.parametrize(
    ("ancien", "nouveau", "refuse"),
    [
        (0.946, 0.95, False),  # meilleur
        (0.946, 0.936, False),  # un point de moins, tout juste accepté
        (0.946, 0.935, True),  # plus d'un point de moins
    ],
)
def test_moins_bon_que_l_ancien(tmp_path, ancien, nouveau, refuse):
    chemin = tmp_path / "scores.json"
    chemin.write_text(json.dumps({"exactitude_top_3": ancien}), encoding="utf-8")
    assert entrainer.moins_bon_que_l_ancien({"exactitude_top_3": nouveau}, chemin) is refuse


def test_le_premier_modele_n_a_pas_d_ancien(tmp_path):
    scores = {"exactitude_top_3": 0.7}
    assert not entrainer.moins_bon_que_l_ancien(scores, tmp_path / "absent.json")


def test_le_jour_de_l_entrainement_est_ecrit_avec_les_scores(tmp_path, monkeypatch):
    exemples = pd.DataFrame({"document": ["gare"] * 10, "perimetre": ["Transports"] * 10})
    monkeypatch.setattr(entrainer, "DOSSIER_MODELE", tmp_path)
    monkeypatch.setattr(entrainer, "lire_les_exemples", lambda: exemples)
    monkeypatch.setattr(
        entrainer, "entrainer_et_evaluer", lambda _: ("le modèle", {"exactitude_top_3": 0.9})
    )
    entrainer.main()
    scores = json.loads((tmp_path / "scores.json").read_text(encoding="utf-8"))
    assert scores == {"exactitude_top_3": 0.9, "entraine_le": date.today().isoformat()}


def test_un_moins_bon_modele_ne_remplace_pas_l_ancien(tmp_path, monkeypatch):
    (tmp_path / "modele.joblib").write_text("l'ancien modèle", encoding="utf-8")
    (tmp_path / "scores.json").write_text('{"exactitude_top_3": 0.946}', encoding="utf-8")
    exemples = pd.DataFrame({"document": ["gare"] * 10, "perimetre": ["Transports"] * 10})
    monkeypatch.setattr(entrainer, "DOSSIER_MODELE", tmp_path)
    monkeypatch.setattr(entrainer, "lire_les_exemples", lambda: exemples)
    monkeypatch.setattr(
        entrainer, "entrainer_et_evaluer", lambda _: ("le nouveau", {"exactitude_top_3": 0.7})
    )
    with pytest.raises(SystemExit) as sortie:
        entrainer.main()
    assert sortie.value.code == 1
    assert (tmp_path / "modele.joblib").read_text(encoding="utf-8") == "l'ancien modèle"
    assert "0.946" in (tmp_path / "scores.json").read_text(encoding="utf-8")
