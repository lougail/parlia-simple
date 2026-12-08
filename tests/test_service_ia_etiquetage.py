"""Tests de l'étiquetage et de la validation (bloc 2), sans réseau ni base.

La base et le service sont remplacés par de fausses fonctions.
"""

import logging
import sys

import pytest

from bloc2_service_ia import client_mistral, etiqueter, valider
from bloc2_service_ia.client_mistral import ErreurServiceIA, Reponse, ServiceInutilisable


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch, tmp_path):
    """Une clé d'essai, pas d'attente réelle, et le fichier des appels dans un dossier temporaire."""
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-de-test")
    monkeypatch.setattr(client_mistral.time, "sleep", lambda secondes: None)
    monkeypatch.setattr(client_mistral, "FICHIER_DES_APPELS", tmp_path / "appels.csv")


def reponse(statut="étiquette", portefeuille="Culture") -> Reponse:
    """Une réponse du service, inventée."""
    return Reponse(statut, portefeuille, "{}", 1000, 8, 0.5, "id")


# --- étiqueter ---


def test_etiqueter_range_seulement_les_etiquettes(monkeypatch):
    questions = [("SEQ1", "Musée", None), ("SEQ2", "Gare", "Texte"), ("SEQ3", "Police", None)]
    reponses = [reponse(), reponse("hors liste", None), ErreurServiceIA("Erreur 500")]
    rangees = []

    def faux_service(titre, texte, commande):
        assert commande == "etiqueter"
        suivante = reponses.pop(0)
        if isinstance(suivante, Exception):
            raise suivante
        return suivante

    monkeypatch.setattr(etiqueter, "lire_les_questions_a_etiqueter", lambda nombre: questions)
    monkeypatch.setattr(etiqueter, "proposer_un_portefeuille", faux_service)
    monkeypatch.setattr(etiqueter, "ranger_la_proposition", lambda r, p: rangees.append((r, p)))
    resultat = etiqueter.etiqueter(3)
    assert rangees == [("SEQ1", "Culture")]
    assert resultat["etiquettes"] == 1
    assert resultat["hors_liste"] == 1
    assert resultat["appels_en_erreur"] == 1


def test_etiqueter_sans_question(monkeypatch):
    monkeypatch.setattr(etiqueter, "lire_les_questions_a_etiqueter", lambda nombre: [])
    assert etiqueter.etiqueter(10)["appels_reussis"] == 0


def test_etiqueter_s_arrete_sur_une_cle_refusee(monkeypatch):
    def faux_service(titre, texte, commande):
        raise ServiceInutilisable("Service d'IA : erreur 403")

    monkeypatch.setattr(etiqueter, "lire_les_questions_a_etiqueter", lambda n: [("S", "T", None)])
    monkeypatch.setattr(etiqueter, "proposer_un_portefeuille", faux_service)
    monkeypatch.setattr(sys, "argv", ["etiqueter", "--nombre", "1"])
    with pytest.raises(SystemExit) as sortie:
        etiqueter.main()
    assert sortie.value.code == 1


def test_etiqueter_main_ecrit_le_bilan(monkeypatch, caplog):
    monkeypatch.setattr(etiqueter, "lire_les_questions_a_etiqueter", lambda nombre: [])
    monkeypatch.setattr(sys, "argv", ["etiqueter", "--nombre", "5"])
    caplog.set_level(logging.INFO)
    etiqueter.main()
    assert "Bilan du passage" in caplog.text


# --- valider ---


def test_valider_range_chaque_decision(monkeypatch):
    propositions = [
        (1, "SEQ1", "Musée fermé", "Culture"),
        (2, "SEQ2", "Gare fermée", "Intérieur"),
        (3, "SEQ3", "Police", "Intérieur"),
    ]
    decisions = []
    lettres = iter(["v", " R ", ""])
    monkeypatch.setattr(valider, "lire_les_propositions_a_valider", lambda: propositions)
    monkeypatch.setattr(valider, "enregistrer_la_decision", lambda i, s: decisions.append((i, s)))
    comptes = valider.valider(demander=lambda invite: next(lettres))
    assert decisions == [(1, "validée"), (2, "refusée")]
    assert comptes == {"validée": 1, "refusée": 1, "passée": 1}


def test_valider_montre_la_proposition(monkeypatch):
    invites = []
    monkeypatch.setattr(
        valider, "lire_les_propositions_a_valider", lambda: [(1, "SEQ1", "Musée", "Culture")]
    )
    valider.valider(demander=lambda invite: invites.append(invite) or "")
    assert "SEQ1" in invites[0] and "Musée" in invites[0] and "Culture" in invites[0]


def test_valider_q_arrete(monkeypatch):
    propositions = [(1, "SEQ1", "Musée", "Culture"), (2, "SEQ2", "Gare", "Transports")]
    monkeypatch.setattr(valider, "lire_les_propositions_a_valider", lambda: propositions)
    comptes = valider.valider(demander=lambda invite: "q")
    assert comptes == {"validée": 0, "refusée": 0, "passée": 0}


def test_valider_sans_proposition(monkeypatch):
    monkeypatch.setattr(valider, "lire_les_propositions_a_valider", list)
    assert valider.valider(demander=lambda invite: "v")["validée"] == 0


def test_un_statut_inconnu_est_refuse():
    with pytest.raises(ValueError):
        valider.enregistrer_la_decision(1, "peut-être")


def test_valider_main(monkeypatch, caplog):
    monkeypatch.setattr(valider, "lire_les_propositions_a_valider", list)
    caplog.set_level(logging.INFO)
    valider.main()
    assert "Décisions" in caplog.text
