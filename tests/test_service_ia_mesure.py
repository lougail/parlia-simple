"""Tests de la mesure du service d'IA (bloc 2), sans réseau ni base.

La base est remplacée par de petites tables inventées, et le service par une
fausse API : la mesure tourne de bout en bout contre une API simulée.
"""

import json
import logging
import sys

import pandas as pd
import pytest

from bloc2_service_ia import client_mistral, mesurer
from bloc2_service_ia.client_mistral import ErreurServiceIA, Reponse, ServiceInutilisable


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch, tmp_path):
    """Une clé d'essai, pas d'attente réelle, et le fichier des appels dans un dossier temporaire."""
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-de-test")
    monkeypatch.setattr(client_mistral.time, "sleep", lambda secondes: None)
    monkeypatch.setattr(client_mistral, "FICHIER_DES_APPELS", tmp_path / "appels.csv")


@pytest.fixture
def questions_inventees(petits_exemples) -> pd.DataFrame:
    """Les trente-six documents de conftest.py, vus comme des questions de la base."""
    return pd.DataFrame(
        {
            "reference": [f"SEQ{i:03d}" for i in range(len(petits_exemples))],
            "titre": petits_exemples["document"],
            "texte": None,
            "perimetre": petits_exemples["perimetre"],
        }
    )


def reponse(statut="étiquette", portefeuille="Culture") -> Reponse:
    """Une réponse du service, inventée."""
    return Reponse(statut, portefeuille, "{}", 1000, 8, 0.5, "id")


# --- mesurer : le tirage et les scores ---


def test_tirer_l_echantillon(questions_inventees):
    echantillon = mesurer.tirer_l_echantillon(questions_inventees, par_portefeuille=2, graine=1)
    assert len(echantillon) == 6
    assert echantillon["perimetre"].value_counts().to_dict() == {
        "Culture": 2,
        "Intérieur": 2,
        "Transports": 2,
    }


def test_le_tirage_est_le_meme_avec_la_meme_graine(questions_inventees):
    premier = mesurer.tirer_l_echantillon(questions_inventees, 3, graine=7)
    second = mesurer.tirer_l_echantillon(questions_inventees, 3, graine=7)
    assert list(premier["reference"]) == list(second["reference"])


def test_un_petit_portefeuille_donne_toutes_ses_questions(questions_inventees):
    une_seule = questions_inventees[questions_inventees["perimetre"] != "Culture"]
    une_seule = pd.concat(
        [une_seule, questions_inventees[questions_inventees["perimetre"] == "Culture"].head(1)]
    )
    echantillon = mesurer.tirer_l_echantillon(une_seule, 4, graine=1)
    assert echantillon["perimetre"].value_counts()["Culture"] == 1


def test_tirer_dans_une_table_vide():
    vide = pd.DataFrame(columns=["reference", "titre", "texte", "perimetre"])
    assert mesurer.tirer_l_echantillon(vide, 4, graine=1).empty


def test_calculer_les_scores():
    attendus = ["Culture", "Culture", "Intérieur", "Transports"]
    proposes = ["Culture", None, "Intérieur", "Intérieur"]
    scores = mesurer.calculer_les_scores(attendus, proposes)
    assert scores["exactitude"] == 0.5
    assert scores["pire_portefeuille"] == "Transports"
    assert scores["f1_du_pire"] == 0
    # F1 : Culture 2/3, Intérieur 2/3, Transports 0 ; la moyenne fait 0,444.
    assert scores["f1_macro"] == 0.444


def test_confusions_frequentes():
    attendus = ["Travail et solidarités"] * 3 + ["Culture"]
    proposes = ["Santé, familles et autonomie"] * 2 + [None, "Culture"]
    assert mesurer.confusions_frequentes(attendus, proposes) == [
        (("Travail et solidarités", "Santé, familles et autonomie"), 2)
    ]


def test_calculer_les_scores_sans_question():
    assert mesurer.calculer_les_scores([], [])["exactitude"] is None


def test_le_modele_maison_n_apprend_pas_les_questions_tirees(questions_inventees):
    echantillon = mesurer.tirer_l_echantillon(questions_inventees, 2, graine=1)
    modele = mesurer.entrainer_le_modele_maison(questions_inventees, echantillon)
    assert sorted(modele.classes_) == ["Culture", "Intérieur", "Transports"]


# --- mesurer : les questions envoyées au service ---


def test_interroger_le_service_compte_les_erreurs(monkeypatch, questions_inventees):
    reponses = [reponse(), ErreurServiceIA("Erreur 503"), reponse("refus", None)]

    def faux_service(titre, texte, commande):
        suivante = reponses.pop(0)
        if isinstance(suivante, Exception):
            raise suivante
        return suivante

    monkeypatch.setattr(mesurer, "proposer_un_portefeuille", faux_service)
    lignes, recues = mesurer.interroger_le_service(questions_inventees.head(3))
    assert [ligne["statut"] for ligne in lignes] == ["étiquette", "erreur", "refus"]
    assert len(recues) == 2


def test_interroger_le_service_s_arrete_sur_une_cle_refusee(monkeypatch, questions_inventees):
    def faux_service(titre, texte, commande):
        raise ServiceInutilisable("Service d'IA : erreur 401")

    monkeypatch.setattr(mesurer, "proposer_un_portefeuille", faux_service)
    with pytest.raises(ServiceInutilisable):
        mesurer.interroger_le_service(questions_inventees.head(3))


# --- mesurer : de bout en bout, contre une API simulée ---


class FausseAPI:
    """Imite l'API de Mistral : bonne réponse en général, puis un 429, un hors liste, un refus."""

    def __init__(self, bonnes: dict[str, str]):
        self.bonnes = bonnes  # le titre → le bon portefeuille
        self.appels = 0

    def post(self, adresse, **options):
        """Reçoit les mêmes arguments que requests.post : json, headers, timeout."""
        self.appels += 1
        titre = options["json"]["messages"][1]["content"].split("\n")[0].removeprefix("Titre : ")
        contenu = json.dumps({"portefeuille": self.bonnes[titre]})
        if self.appels == 1:
            return FausseReponseHTTP(429, {})
        if self.appels == 2:
            contenu = '{"portefeuille": "Ministère de la Magie"}'
        if self.appels == 3:
            contenu = "Je ne sais pas."
        corps = {
            "id": f"appel-{self.appels}",
            "usage": {"prompt_tokens": 900, "completion_tokens": 9},
            "choices": [{"message": {"content": contenu}}],
        }
        return FausseReponseHTTP(200, corps)


class FausseReponseHTTP:
    """Une réponse HTTP inventée."""

    def __init__(self, statut, corps):
        self.status_code = statut
        self.corps = corps

    def json(self):
        return self.corps


def test_la_mesure_de_bout_en_bout(monkeypatch, tmp_path, questions_inventees, caplog):
    api = FausseAPI(dict(zip(questions_inventees["titre"], questions_inventees["perimetre"])))
    monkeypatch.setattr(client_mistral.requests, "post", api.post)
    monkeypatch.setattr(mesurer, "lire_les_questions_repondues", lambda: questions_inventees)
    monkeypatch.setattr(mesurer, "DOSSIER_RESULTATS", tmp_path)
    monkeypatch.setattr(sys, "argv", ["mesurer", "--par-portefeuille", "2", "--graine", "3"])
    caplog.set_level(logging.INFO)

    mesurer.main()

    # 6 questions tirées, 7 appels (un 429 puis son nouvel essai).
    # Le modèle maison apprend sur les 10 questions qui restent par portefeuille.
    assert api.appels == 7
    resume = next(tmp_path.glob("mesure-*.md")).read_text(encoding="utf-8")
    assert "Questions : 6 (2 au plus par portefeuille, graine 3)" in resume
    assert "Étiquettes : 4, refus : 1, hors liste : 1, erreurs : 0" in resume
    assert "| Exactitude | 0.667 |" in resume
    bruts = next(tmp_path.glob("mesure-*.jsonl")).read_text(encoding="utf-8").splitlines()
    assert len(bruts) == 6
    premiere = json.loads(bruts[0])
    assert {"reference", "attendu", "statut", "propose", "brut", "modele_maison"} <= set(premiere)
    assert "Exactitude" in caplog.text


def test_la_mesure_s_arrete_sans_cle(monkeypatch, tmp_path, questions_inventees):
    monkeypatch.delenv("MISTRAL_API_KEY")
    monkeypatch.setattr(mesurer, "lire_les_questions_repondues", lambda: questions_inventees)
    monkeypatch.setattr(mesurer, "DOSSIER_RESULTATS", tmp_path)
    monkeypatch.setattr(sys, "argv", ["mesurer"])
    with pytest.raises(SystemExit) as sortie:
        mesurer.main()
    assert sortie.value.code == 1
    assert not list(tmp_path.glob("mesure-*"))


def test_la_mesure_sur_une_base_vide(monkeypatch, tmp_path):
    vide = pd.DataFrame(columns=["reference", "titre", "texte", "perimetre"])
    monkeypatch.setattr(mesurer, "lire_les_questions_repondues", lambda: vide)
    with pytest.raises(ValueError, match="collecte"):
        mesurer.mesurer(4, 1, tmp_path)
