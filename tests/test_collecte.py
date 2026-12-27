"""Tests de la collecte (bloc 1), sans réseau : les appels HTTP sont simulés."""

import pandas as pd
import pytest
import requests

from bloc1_donnees import collecte

ENTETE = (
    "Sort;Nature;Numéro;Référence;Titre;Nom;Prénom;Date de publication JO;"
    "Ministère de dépôt;Ministère de réponse;URL Question"
)


class FausseReponse:
    """Imite la réponse de requests.get, sans passer par Internet."""

    def __init__(self, json_rendu=None, contenu=b"", statut=200):
        self._json = json_rendu
        self.content = contenu
        self.status_code = statut

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"Erreur {self.status_code}")


def test_trouver_url_du_fichier(monkeypatch):
    jeu = {
        "resources": [{"url": "https://x/qg.csv"}, {"url": "https://x/questions-depuis-un-an.csv"}]
    }
    monkeypatch.setattr(collecte.requests, "get", lambda *a, **k: FausseReponse(json_rendu=jeu))
    url = collecte.trouver_url_du_fichier("questions-depuis-un-an.csv")
    assert url == "https://x/questions-depuis-un-an.csv"


def test_trouver_url_quand_le_fichier_a_disparu(monkeypatch):
    jeu = {"resources": [{"url": "https://x/qg.csv"}]}
    monkeypatch.setattr(collecte.requests, "get", lambda *a, **k: FausseReponse(json_rendu=jeu))
    with pytest.raises(ValueError):
        collecte.trouver_url_du_fichier("questions-depuis-un-an.csv")


def test_trouver_url_quand_l_api_repond_404(monkeypatch):
    monkeypatch.setattr(collecte.requests, "get", lambda *a, **k: FausseReponse(statut=404))
    with pytest.raises(requests.HTTPError):
        collecte.trouver_url_du_fichier("questions-depuis-un-an.csv")


def test_telecharger_lit_le_windows_1252(monkeypatch):
    ligne = (
        "Réponse reçue;QE;1;SEQ1;Égalité à l'école;Dupont;Jean;2026-01-02;Culture;Culture;http://s"
    )
    contenu = f"{ENTETE}\n{ligne}\n".encode("cp1252")
    monkeypatch.setattr(collecte.requests, "get", lambda *a, **k: FausseReponse(contenu=contenu))
    tableau = collecte.telecharger("https://x/questions-depuis-un-an.csv")
    assert tableau.loc[0, "Titre"] == "Égalité à l'école"


def test_nettoyer_garde_sept_colonnes_sans_le_nom_du_senateur():
    brut = pd.DataFrame(
        [
            ["SEQ1", " Un titre ", "QE", "2026-01-02", "Culture ", None, "http://s", "", "Dupont"],
            ["SEQ1", "Un titre", "QE", "2026-01-02", "Culture", None, "http://s", "", "Dupont"],
            ["SEQ2", None, "QE", "2026-01-03", "Culture", None, "http://s", "", "Martin"],
        ],
        columns=[*collecte.COLONNES, "Nom"],
    )
    propre = collecte.nettoyer(brut)
    # « Nom » a disparu, et la colonne du rappel, qui ne sert qu'au nettoyage.
    assert list(propre.columns) == [
        c for c in collecte.COLONNES.values() if c != "reference_rappelee"
    ]
    assert len(propre) == 1  # le doublon et la ligne sans titre sont partis
    assert propre.iloc[0]["titre"] == "Un titre"  # espaces enlevés
    assert pd.isna(propre.iloc[0]["ministere_reponse"])  # case vide


def test_les_perimetres_regroupent_les_noms_de_ministeres():
    perimetres = collecte.lire_les_perimetres()
    assert perimetres["Intérieur (MD)"] == "Intérieur"
    assert perimetres["Ville et Logement"] == "Logement et ville"


def test_id_du_ministere_sans_nom():
    assert collecte.id_du_ministere(None, None, {}) is None


def test_main_quand_le_reseau_tombe(monkeypatch):
    def panne(*args, **kwargs):
        raise requests.ConnectionError("pas de réseau")

    monkeypatch.setattr(collecte.requests, "get", panne)
    with pytest.raises(SystemExit) as sortie:
        collecte.main()
    assert sortie.value.code == 1


def test_nettoyer_enleve_un_titre_fait_d_espaces():
    brut = pd.DataFrame(
        [["SEQ1", "   ", "QE", "2026-01-02", "Culture", "Culture", "http://s", None]],
        columns=list(collecte.COLONNES),
    )
    assert collecte.nettoyer(brut).empty


def test_nettoyer_un_fichier_vide():
    assert collecte.nettoyer(pd.DataFrame(columns=list(collecte.COLONNES))).empty


def test_nettoyer_les_lignes_d_un_texte_fait_d_espaces():
    brut = pd.DataFrame(
        [{"reference": "SEQ1", "titre": "Un titre", "texte": "   ", "ministere_depot": " Culture"}]
    )
    propre = collecte.nettoyer_les_lignes(brut)
    assert propre.iloc[0]["texte"] is None  # un texte vide devient NULL en base
    assert propre.iloc[0]["ministere_depot"] == "Culture"


def test_nettoyer_ecarte_les_questions_de_rappel():
    brut = pd.DataFrame(
        [
            ["SEQ1", "Gare fermée", "QE", "2026-01-02", "Transports", None, "http://s", ""],
            ["SEQ2", "Gare fermée", "QE", "2026-06-02", "Transports", None, "http://s", "SEQ1"],
            ["SEQ3", "Musées", "QE", "2026-06-03", "Culture", None, "http://s", "   "],
        ],
        columns=list(collecte.COLONNES),
    )
    propre = collecte.nettoyer(brut)
    assert list(propre["reference"]) == ["SEQ1", "SEQ3"]  # SEQ2 rappelle SEQ1
    assert "reference_rappelee" not in propre.columns


def test_nettoyer_les_lignes_sans_la_colonne_du_rappel_garde_tout():
    brut = pd.DataFrame([{"reference": "SEQ1", "titre": "Un titre"}])
    assert len(collecte.nettoyer_les_lignes(brut)) == 1
