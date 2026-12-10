"""Tests des vecteurs (embeddings) : la demande à Mistral et la commande de calcul, sans réseau.

requests.post est remplacé par une fausse fonction, et la clé est une valeur
d'essai : aucun appel ne part chez Mistral. La base est remplacée par de fausses
fonctions ; le test sur une vraie base est dans test_repondre_base.py.
"""

import sys

import numpy as np
import psycopg
import pytest
import requests

from bloc2_service_ia import calculer_les_embeddings, client_mistral, configuration
from bloc2_service_ia.client_mistral import ErreurServiceIA, ServiceInutilisable

DIMENSION = configuration.DIMENSION


class FausseReponse:
    """Imite la réponse de requests.post, sans passer par Internet."""

    def __init__(self, statut=200, donnees=None):
        self.status_code = statut
        self._donnees = donnees

    def json(self):
        if self._donnees is None:
            raise ValueError("pas du JSON")
        return self._donnees


def vecteurs_de_mistral(nombre: int, dimension: int = DIMENSION, entree: int = 400) -> dict:
    """Le JSON que rend Mistral : un vecteur par texte, rendus dans le désordre exprès."""
    data = [
        {"object": "embedding", "index": i, "embedding": [float(i + 1)] * dimension}
        for i in range(nombre)
    ]
    return {"id": "emb1", "data": list(reversed(data)), "usage": {"prompt_tokens": entree}}


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch, tmp_path):
    """Une clé d'essai, pas d'attente réelle, et le fichier des appels dans un dossier temporaire."""
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-de-test")
    monkeypatch.setattr(client_mistral.time, "sleep", lambda secondes: None)
    monkeypatch.setattr(client_mistral, "FICHIER_DES_APPELS", tmp_path / "appels.csv")


def simuler(monkeypatch, *reponses):
    """Remplace requests.post : chaque appel rend la réponse suivante. Rend la liste des appels."""
    appels = []
    file = list(reponses)

    def faux_post(adresse, json, headers, timeout):
        appels.append({"adresse": adresse, "json": json})
        suivante = file.pop(0)
        if isinstance(suivante, Exception):
            raise suivante
        return suivante

    monkeypatch.setattr(client_mistral.requests, "post", faux_post)
    return appels


# --- La configuration ---


def test_les_reglages_des_embeddings():
    assert configuration.ADRESSE_DES_EMBEDDINGS == "https://api.eu.mistral.ai/v1/embeddings"
    assert configuration.DIMENSION == 1024
    assert configuration.cout_estime(1_000_000, 0, configuration.MODELE_D_EMBEDDINGS) == (
        pytest.approx(0.11)
    )


# --- demander_des_vecteurs ---


def test_demander_des_vecteurs_rend_des_vecteurs_normalises_dans_l_ordre(monkeypatch, tmp_path):
    appels = simuler(monkeypatch, FausseReponse(200, vecteurs_de_mistral(2)))
    vecteurs = client_mistral.demander_des_vecteurs(["frelon-secret", "deux"], "essai")
    assert appels[0]["adresse"] == "https://api.eu.mistral.ai/v1/embeddings"
    assert appels[0]["json"] == {"model": "mistral-embed-2312", "input": ["frelon-secret", "deux"]}
    assert vecteurs.shape == (2, DIMENSION)
    assert vecteurs.dtype == np.float32
    assert np.linalg.norm(vecteurs, axis=1) == pytest.approx([1.0, 1.0])
    lignes = (tmp_path / "appels.csv").read_text(encoding="utf-8").splitlines()
    assert "mistral-embed-2312" in lignes[1]
    assert ",vecteurs," in lignes[1]
    assert "0.000044" in lignes[1]  # 400 jetons à 0,11 $ le million
    assert "frelon-secret" not in "\n".join(lignes)  # jamais le texte dans le fichier des appels


def test_un_lot_vide_n_appelle_pas_mistral(monkeypatch):
    appels = simuler(monkeypatch)
    assert client_mistral.demander_des_vecteurs([], "essai").shape == (0, DIMENSION)
    assert appels == []


def test_vecteurs_cle_refusee_401(monkeypatch):
    simuler(monkeypatch, FausseReponse(401))
    with pytest.raises(ServiceInutilisable, match="401"):
        client_mistral.demander_des_vecteurs(["un"], "essai")


def test_vecteurs_trop_de_requetes_429_deux_fois(monkeypatch):
    appels = simuler(monkeypatch, FausseReponse(429), FausseReponse(429))
    with pytest.raises(ErreurServiceIA, match="429"):
        client_mistral.demander_des_vecteurs(["un"], "essai")
    assert len(appels) == 2


def test_vecteurs_429_puis_reussite(monkeypatch):
    simuler(monkeypatch, FausseReponse(429), FausseReponse(200, vecteurs_de_mistral(1)))
    assert client_mistral.demander_des_vecteurs(["un"], "essai").shape == (1, DIMENSION)


def test_vecteurs_reseau_coupe(monkeypatch):
    simuler(monkeypatch, requests.ConnectionError("réseau coupé"))
    with pytest.raises(ErreurServiceIA, match="injoignable"):
        client_mistral.demander_des_vecteurs(["un"], "essai")


@pytest.mark.parametrize(
    "donnees", [{"id": "x"}, {"data": None}, {"data": [{"index": 0}]}, {"data": [{"x": 1}]}]
)
def test_une_reponse_sans_vecteur(monkeypatch, tmp_path, donnees):
    simuler(monkeypatch, FausseReponse(200, donnees))
    with pytest.raises(ErreurServiceIA, match="pas de vecteurs"):
        client_mistral.demander_des_vecteurs(["un"], "essai")
    assert ",erreur," in (tmp_path / "appels.csv").read_text(encoding="utf-8")


def test_un_vecteur_de_mauvaise_dimension(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, vecteurs_de_mistral(1, dimension=512)))
    with pytest.raises(ErreurServiceIA, match="attendus"):
        client_mistral.demander_des_vecteurs(["un"], "essai")


def test_un_vecteur_manquant(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, vecteurs_de_mistral(1)))
    with pytest.raises(ErreurServiceIA, match="pas de vecteurs"):
        client_mistral.demander_des_vecteurs(["frelon-secret", "deux"], "essai")


def test_un_vecteur_nul(monkeypatch):
    donnees = {"data": [{"index": 0, "embedding": [0.0] * DIMENSION}]}
    simuler(monkeypatch, FausseReponse(200, donnees))
    with pytest.raises(ErreurServiceIA, match="nul"):
        client_mistral.demander_des_vecteurs(["un"], "essai")


# --- La commande calculer_les_embeddings ---


def test_le_texte_envoye_n_a_pas_l_auteur_et_il_est_coupe(monkeypatch):
    monkeypatch.setattr(configuration, "LONGUEUR_MAX_DU_TEXTE_POUR_LE_VECTEUR", 60)
    texte = "M. Jean Dupont attire l'attention de M. le ministre sur " + "le frelon " * 50
    envoye = calculer_les_embeddings.texte_pour_le_vecteur("Frelon asiatique", texte)
    assert envoye.startswith("Titre : Frelon asiatique")
    assert "Dupont" not in envoye
    assert len(envoye) <= 62  # 60 caractères, puis « … »


class FausseBase:
    """Les questions sans vecteur, et ce qui est rangé : une base en mémoire."""

    def __init__(self, nombre: int):
        self.questions = [(f"SEQ{i:03d}", f"Titre {i}", None) for i in range(nombre)]
        self.ranges: dict[str, bytes] = {}

    def lire(self, nombre):
        restantes = [q for q in self.questions if q[0] not in self.ranges]
        return restantes[:nombre] if nombre else restantes

    def ranger(self, references, vecteurs):
        for reference, vecteur in zip(references, vecteurs, strict=True):
            self.ranges[reference] = vecteur.tobytes()


@pytest.fixture
def fausse_base(monkeypatch):
    base = FausseBase(20)
    monkeypatch.setattr(calculer_les_embeddings, "lire_les_questions_a_calculer", base.lire)
    monkeypatch.setattr(calculer_les_embeddings, "ranger_les_vecteurs", base.ranger)
    return base


def test_calculer_par_lots_de_seize(monkeypatch, fausse_base):
    appels = simuler(
        monkeypatch,
        FausseReponse(200, vecteurs_de_mistral(16)),
        FausseReponse(200, vecteurs_de_mistral(4)),
    )
    assert calculer_les_embeddings.calculer() == 20
    assert [len(a["json"]["input"]) for a in appels] == [16, 4]
    assert len(fausse_base.ranges["SEQ000"]) == 4 * DIMENSION  # 1 024 nombres de 4 octets


def test_calculer_rien_a_faire(monkeypatch, fausse_base):
    fausse_base.questions = []
    appels = simuler(monkeypatch)
    assert calculer_les_embeddings.calculer() == 0
    assert appels == []


def test_calculer_avec_un_nombre(monkeypatch, fausse_base):
    simuler(monkeypatch, FausseReponse(200, vecteurs_de_mistral(5)))
    assert calculer_les_embeddings.calculer(5) == 5


def test_calculer_reprend_la_ou_il_s_est_arrete(monkeypatch, fausse_base):
    # Premier passage : le premier lot passe, le second reçoit deux 429 et s'arrête.
    simuler(
        monkeypatch,
        FausseReponse(200, vecteurs_de_mistral(16)),
        FausseReponse(429),
        FausseReponse(429),
    )
    with pytest.raises(ErreurServiceIA):
        calculer_les_embeddings.calculer()
    assert len(fausse_base.ranges) == 16  # le premier lot est rangé
    # Second passage : seules les 4 questions restantes partent.
    appels = simuler(monkeypatch, FausseReponse(200, vecteurs_de_mistral(4)))
    assert calculer_les_embeddings.calculer() == 4
    assert appels[0]["json"]["input"] == [
        f"Titre : Titre {i}\nTexte : (pas de texte)" for i in range(16, 20)
    ]
    assert len(fausse_base.ranges) == 20


def lancer(monkeypatch, *arguments):
    """Lance main() avec les arguments donnés, comme depuis le terminal."""
    monkeypatch.setattr(sys, "argv", ["calculer_les_embeddings", *arguments])
    calculer_les_embeddings.main()


def test_main_reussit(monkeypatch, caplog):
    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    monkeypatch.setattr(calculer_les_embeddings, "calculer", lambda nombre: nombre)
    caplog.set_level("INFO")
    lancer(monkeypatch, "--nombre", "7")
    assert "Terminé : 7 vecteurs rangés" in caplog.text


def test_main_refuse_un_nombre_nul(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch, "--nombre", "0")
    assert sortie.value.code == 2  # l'erreur d'argparse


def test_main_sans_adresse_de_la_base(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch)
    assert sortie.value.code == 1


def test_main_quand_mistral_echoue_dit_comment_reprendre(monkeypatch, caplog):
    def echec(nombre):
        raise ErreurServiceIA("Service d'IA : erreur 429, trop de requêtes")

    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    monkeypatch.setattr(calculer_les_embeddings, "calculer", echec)
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch)
    assert sortie.value.code == 1
    assert "relancer la commande pour continuer" in caplog.text


def test_main_quand_la_base_ne_repond_pas(monkeypatch, caplog):
    def panne(nombre):
        raise psycopg.OperationalError('could not translate host name "secret@db"')

    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    monkeypatch.setattr(calculer_les_embeddings, "calculer", panne)
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch)
    assert sortie.value.code == 1
    assert "secret" not in caplog.text


def test_des_numeros_de_vecteurs_en_double(monkeypatch):
    donnees = vecteurs_de_mistral(2)
    for ligne in donnees["data"]:
        ligne["index"] = 0
    simuler(monkeypatch, FausseReponse(200, donnees))
    with pytest.raises(ErreurServiceIA, match="pas de vecteurs"):
        client_mistral.demander_des_vecteurs(["un", "deux"], "essai")
