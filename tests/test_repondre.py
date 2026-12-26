"""Tests de la commande repondre (bloc 2), sans base et sans réseau.

La recherche dans la base est remplacée par une fausse fonction, et
requests.post par une fausse réponse : aucun appel ne part chez Mistral.
Le test de la recherche sur une vraie base est dans test_repondre_base.py, et
les vecteurs (embeddings) de Mistral sont testés dans test_embeddings.py.
"""

import datetime

import numpy as np
import psycopg
import pytest
import requests

from bloc2_service_ia import client_mistral, configuration, repondre
from bloc2_service_ia.client_mistral import ErreurServiceIA, ServiceInutilisable
from bloc2_service_ia.repondre import QuestionVide, Resultat, Source


class FausseReponse:
    """Imite la réponse de requests.post, sans passer par Internet."""

    def __init__(self, statut=200, donnees=None):
        self.status_code = statut
        self._donnees = donnees

    def json(self):
        if self._donnees is None:
            raise ValueError("pas du JSON")
        return self._donnees


def reponse_de_mistral(contenu, entree: int = 2000, sortie: int = 120) -> dict:
    """Le JSON que rend Mistral, avec le texte donné."""
    return {
        "id": "rep123",
        "usage": {"prompt_tokens": entree, "completion_tokens": sortie},
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"content": contenu}}],
    }


def une_source(reference: str = "SEQ230305618", score: float = 0.06, **champs) -> Source:
    """Une question proche inventée, avec sa réponse."""
    valeurs = {
        "reference": reference,
        "titre": "Lutte contre le frelon asiatique",
        "date_question": datetime.date(2023, 3, 2),
        "url": None,
        "texte_question": "M. Jean Dupont attire l'attention de M. le ministre sur le frelon.",
        "date_reponse": datetime.date(2023, 6, 1),
        "texte_reponse": "Un plan national de lutte a été publié.",
        "score": score,
    }
    valeurs.update(champs)
    return Source(**valeurs)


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


def trouver(monkeypatch, sources):
    """Remplace la recherche dans la base : elle rend les sources données."""
    monkeypatch.setattr(repondre, "chercher_les_questions_proches", lambda question: sources)


# --- Les réglages et la consigne ---


def test_la_consigne_demande_de_citer_les_references():
    consigne = configuration.lire_la_consigne(configuration.FICHIER_CONSIGNE_REPONSE)
    assert "uniquement à partir de ces extraits" in consigne
    assert "référence" in consigne
    assert configuration.VERSION_CONSIGNE_REPONSE == "consigne-reponse-v1"


# --- tronquer ---


def test_tronquer_un_texte_court_le_garde():
    assert repondre.tronquer("  Bonjour  ", 10) == "Bonjour"


def test_tronquer_un_texte_long_le_coupe_et_le_marque():
    assert repondre.tronquer("a" * 20, 5) == "aaaaa …"


def test_tronquer_none_rend_un_texte_vide():
    assert repondre.tronquer(None, 5) == ""


# --- chercher_les_questions_proches, sans base ---


class FausseConnexion:
    """Imite connexion() : rend les lignes données, et garde la requête et ses valeurs."""

    def __init__(self, lignes):
        self.lignes = lignes

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        return False

    def execute(self, requete, valeurs):
        self.requete, self.valeurs = requete, valeurs
        return self

    def fetchall(self):
        return self.lignes


def vecteur(*debut: float) -> np.ndarray:
    """Un vecteur de DIMENSION nombres qui commence par « debut », normalisé."""
    v = np.zeros(configuration.DIMENSION, dtype=np.float32)
    v[: len(debut)] = debut
    return v / np.linalg.norm(v)


def reponse_de_vecteurs(*vecteurs, entree: int = 30) -> dict:
    """Le JSON que rend Mistral pour des embeddings."""
    return {
        "id": "emb1",
        "data": [{"index": i, "embedding": list(map(float, v))} for i, v in enumerate(vecteurs)],
        "usage": {"prompt_tokens": entree, "total_tokens": entree},
    }


def base_de_vecteurs(monkeypatch, references, vecteurs):
    """Remplace la lecture des vecteurs de la base, et la lecture des sources."""
    monkeypatch.setattr(
        repondre, "lire_les_vecteurs", lambda: (references, np.array(vecteurs, dtype=np.float32))
    )
    monkeypatch.setattr(
        repondre,
        "lire_les_sources",
        lambda similarites: [une_source(r, score=s) for r, s in similarites.items()],
    )


def test_chercher_garde_les_plus_proches_au_dessus_du_seuil(monkeypatch, caplog):
    caplog.set_level("INFO")
    base_de_vecteurs(
        monkeypatch,
        ["SEQ1", "SEQ2", "SEQ3"],
        [vecteur(1, 0), vecteur(0, 1), vecteur(1, 1)],
    )
    appels = simuler(monkeypatch, FausseReponse(200, reponse_de_vecteurs(vecteur(1, 0.1))))
    sources = repondre.chercher_les_questions_proches("le frelon", nombre=2, seuil=0.5)
    assert [s.reference for s in sources] == ["SEQ1", "SEQ3"]  # SEQ2 n'est pas dans les deux
    assert sources[0].score == pytest.approx(0.995, abs=0.001)
    assert appels[0]["json"] == {"model": "mistral-embed-2312", "input": ["le frelon"]}
    assert "Source SEQ1 : similarité 0.995" in caplog.text
    assert "le frelon" not in caplog.text  # jamais la question dans le journal


def test_chercher_sous_le_seuil_ne_trouve_rien(monkeypatch):
    base_de_vecteurs(monkeypatch, ["SEQ1"], [vecteur(1, 0)])
    simuler(monkeypatch, FausseReponse(200, reponse_de_vecteurs(vecteur(0, 1))))
    assert repondre.chercher_les_questions_proches("wifi", seuil=0.5) == []


@pytest.mark.parametrize(
    ("similarite", "gardee"),
    [(0.797, False), (0.814, True)],  # les deux mesures qui encadrent le seuil
)
def test_le_seuil_ecarte_le_hors_sujet_et_garde_le_sujet(monkeypatch, similarite, gardee):
    base_de_vecteurs(monkeypatch, ["SEQ1"], [vecteur(similarite, (1 - similarite**2) ** 0.5)])
    simuler(monkeypatch, FausseReponse(200, reponse_de_vecteurs(vecteur(1, 0))))
    sources = repondre.chercher_les_questions_proches("une question")  # le seuil par défaut
    assert bool(sources) is gardee


def test_chercher_sans_vecteur_en_base_n_appelle_pas_mistral(monkeypatch):
    monkeypatch.setattr(
        repondre, "lire_les_vecteurs", lambda: ([], np.zeros((0, configuration.DIMENSION)))
    )
    appels = simuler(monkeypatch)
    with pytest.raises(repondre.AucunVecteur, match="calculer_les_embeddings"):
        repondre.chercher_les_questions_proches("frelon")
    assert appels == []


def test_lire_les_vecteurs_relit_les_octets(monkeypatch):
    lignes = [("SEQ1", vecteur(1, 0).tobytes()), ("SEQ2", vecteur(0, 1).tobytes())]
    conn = FausseConnexion(lignes)
    monkeypatch.setattr(repondre, "connexion", lambda: conn)
    references, vecteurs = repondre.lire_les_vecteurs()
    assert references == ["SEQ1", "SEQ2"]
    assert vecteurs.shape == (2, configuration.DIMENSION)
    assert vecteurs[1][1] == pytest.approx(1.0)
    assert conn.valeurs == ("mistral-embed-2312",)  # seulement les vecteurs du modèle d'aujourd'hui


def test_lire_les_vecteurs_d_une_base_vide(monkeypatch):
    monkeypatch.setattr(repondre, "connexion", lambda: FausseConnexion([]))
    references, vecteurs = repondre.lire_les_vecteurs()
    assert references == []
    assert vecteurs.shape == (0, configuration.DIMENSION)


def test_lire_les_sources_les_range_par_similarite(monkeypatch):
    date = datetime.date(2023, 1, 1)
    lignes = [
        ("SEQ1", "Frelon", date, None, "Texte", date, "Réponse"),
        ("SEQ2", "Abeilles", date, None, "Texte", date, "Réponse"),
    ]
    conn = FausseConnexion(lignes)
    monkeypatch.setattr(repondre, "connexion", lambda: conn)
    sources = repondre.lire_les_sources({"SEQ1": 0.2, "SEQ2": 0.9})
    assert [(s.reference, s.score) for s in sources] == [("SEQ2", 0.9), ("SEQ1", 0.2)]
    assert conn.valeurs == (["SEQ1", "SEQ2"],)


# --- preparer_les_extraits ---


def test_les_extraits_portent_la_reference_sans_le_nom_de_l_auteur():
    message = repondre.preparer_les_extraits("Que faire contre le frelon ?", [une_source()])
    assert message.startswith("Question : Que faire contre le frelon ?")
    assert "[SEQ230305618] question publiée le 2023-03-02" in message
    assert "Un plan national de lutte a été publié." in message
    assert "Dupont" not in message  # le nom de l'auteur ne part pas chez Mistral


def test_les_extraits_sont_coupes(monkeypatch):
    monkeypatch.setattr(configuration, "LONGUEUR_MAX_D_UN_EXTRAIT", 30)
    message = repondre.preparer_les_extraits("Q", [une_source(texte_reponse="x" * 500)])
    assert "x" * 31 not in message
    assert "x" * 30 + " …" in message


def test_un_extrait_sans_texte_de_reponse(monkeypatch):
    source = une_source(texte_reponse="", texte_question=None, date_reponse=None)
    message = repondre.preparer_les_extraits("Q", [source])
    assert "(pas de texte)" in message
    assert "date inconnue" in message


# --- repondre ---


def test_une_question_vide_est_refusee(monkeypatch):
    appels = simuler(monkeypatch)
    with pytest.raises(QuestionVide):
        repondre.repondre("   ")
    assert appels == []


def test_sans_question_proche_on_ne_sait_pas_et_ne_demande_pas_de_reponse(monkeypatch):
    appels = simuler(monkeypatch)
    trouver(monkeypatch, [])
    resultat = repondre.repondre("Quelle est la recette de la tarte aux pommes ?")
    assert resultat == Resultat(repondre.REPONSE_SANS_SOURCE, [])
    assert appels == []


def test_repondre_envoie_la_question_et_les_extraits(monkeypatch):
    texte = "Un plan national a été publié [SEQ230305618]."
    appels = simuler(monkeypatch, FausseReponse(200, reponse_de_mistral(texte)))
    trouver(monkeypatch, [une_source()])
    resultat = repondre.repondre("Que faire contre le frelon ?")
    assert resultat.texte == texte
    assert [s.reference for s in resultat.sources] == ["SEQ230305618"]
    corps = appels[0]["json"]
    assert corps["temperature"] == 0
    assert "response_format" not in corps  # une réponse en texte, pas en JSON
    assert "uniquement à partir de ces extraits" in corps["messages"][0]["content"]
    assert "[SEQ230305618]" in corps["messages"][1]["content"]


def test_repondre_note_l_appel_avec_sa_consigne(monkeypatch, tmp_path):
    simuler(monkeypatch, FausseReponse(200, reponse_de_mistral("Oui [SEQ1].")))
    trouver(monkeypatch, [une_source("SEQ1")])
    repondre.repondre("Q ?")
    lignes = (tmp_path / "appels.csv").read_text(encoding="utf-8").splitlines()
    assert "consigne-reponse-v1" in lignes[1]
    assert ",réponse," in lignes[1]
    assert "Q ?" not in lignes[1]  # jamais la question dans le fichier des appels


def test_une_reponse_vide_de_mistral_est_une_erreur(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, reponse_de_mistral("   ")))
    trouver(monkeypatch, [une_source()])
    with pytest.raises(ErreurServiceIA, match="vide"):
        repondre.repondre("Q ?")


def test_une_reponse_coupee_par_la_limite_de_jetons_est_signalee(monkeypatch, caplog):
    donnees = reponse_de_mistral("Un plan national a été")
    donnees["choices"][0]["finish_reason"] = "length"
    simuler(monkeypatch, FausseReponse(200, donnees))
    trouver(monkeypatch, [une_source()])
    resultat = repondre.repondre("Q ?")
    assert resultat.texte == "Un plan national a été"
    assert "réponse coupée" in caplog.text


def test_une_reponse_sans_texte_est_une_erreur(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, {"id": "x", "choices": []}))
    trouver(monkeypatch, [une_source()])
    with pytest.raises(ErreurServiceIA, match="vide"):
        repondre.repondre("Q ?")


def test_une_cle_refusee_401(monkeypatch):
    simuler(monkeypatch, FausseReponse(401))
    trouver(monkeypatch, [une_source()])
    with pytest.raises(ServiceInutilisable, match="401"):
        repondre.repondre("Q ?")


def test_trop_de_requetes_429_deux_fois(monkeypatch):
    appels = simuler(monkeypatch, FausseReponse(429), FausseReponse(429))
    trouver(monkeypatch, [une_source()])
    with pytest.raises(ErreurServiceIA, match="429"):
        repondre.repondre("Q ?")
    assert len(appels) == 2  # un seul nouvel essai


def test_le_reseau_coupe(monkeypatch):
    simuler(monkeypatch, requests.ConnectionError("réseau coupé"))
    trouver(monkeypatch, [une_source()])
    with pytest.raises(ErreurServiceIA, match="injoignable"):
        repondre.repondre("Q ?")


def test_sans_cle_on_n_appelle_pas(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY")
    appels = simuler(monkeypatch)
    trouver(monkeypatch, [une_source()])
    with pytest.raises(ServiceInutilisable, match="MISTRAL_API_KEY"):
        repondre.repondre("Q ?")
    assert appels == []


# --- adresse_au_senat ---

ADRESSE_EN_BASE = "http://www.senat.fr/questions/base/2026/qSEQ260207752.html"


@pytest.mark.parametrize(
    ("reference", "url_de_la_base", "attendue"),
    [
        # Sans adresse web en base, elle se déduit de la référence, l'année sur deux chiffres.
        ("SEQ190309589", None, "https://www.senat.fr/questions/base/2019/qSEQ190309589.html"),
        ("SEQ250504540", "", "https://www.senat.fr/questions/base/2025/qSEQ250504540.html"),
        (
            "SEQ230305832",
            "javascript:alert(1)",
            "https://www.senat.fr/questions/base/2023/qSEQ230305832.html",
        ),
        # L'adresse de la base est gardée telle quelle.
        ("SEQ260207752", ADRESSE_EN_BASE, ADRESSE_EN_BASE),
        # Une référence d'une autre forme : pas d'adresse inventée.
        ("", None, None),
        ("SEQ", None, None),
        ("SEQ2", None, None),
        ("SEQRAG1", None, None),
        ("190309589", None, None),
        ("SEQ1903095891", None, None),
        ("SEQ190309589/../x", None, None),
        ("SEQ190309589\n", None, None),
    ],
)
def test_adresse_au_senat(reference, url_de_la_base, attendue):
    assert repondre.adresse_au_senat(reference, url_de_la_base) == attendue


# --- mettre_en_forme ---


def test_mettre_en_forme_liste_les_sources_avec_leur_adresse():
    adresse = "http://www.senat.fr/questions/base/2023/qSEQ230305618.html"
    resultat = Resultat("La réponse.", [une_source(url=adresse), une_source("SEQ2")])
    texte = repondre.mettre_en_forme(resultat)
    assert texte.startswith("La réponse.\n\nSources :")
    assert (
        "- SEQ230305618 · Lutte contre le frelon asiatique · question du 2023-03-02"
        f", réponse du 2023-06-01 · {adresse}" in texte
    )
    assert texte.endswith("réponse du 2023-06-01")  # SEQ2 n'a pas d'adresse


def test_mettre_en_forme_sans_date():
    source = une_source(date_question=None, date_reponse=None)
    texte = repondre.mettre_en_forme(Resultat("R.", [source]))
    assert "question du date inconnue, réponse du date inconnue" in texte


def test_mettre_en_forme_sans_source():
    assert repondre.mettre_en_forme(Resultat("Je ne sais pas.", [])) == "Je ne sais pas."


# --- main ---


def lancer(monkeypatch, *arguments):
    """Lance main() avec les arguments donnés, comme depuis le terminal."""
    monkeypatch.setattr(repondre.sys, "argv", ["repondre", *arguments])
    repondre.main()


def test_main_affiche_la_reponse(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    monkeypatch.setattr(repondre, "repondre", lambda question: Resultat(f"Vu : {question}", []))
    lancer(monkeypatch, "le", "frelon")
    assert capsys.readouterr().out == "Vu : le frelon\n"


def test_main_sans_question(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch)
    assert sortie.value.code == 1


def test_main_sans_adresse_de_la_base(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch, "frelon")
    assert sortie.value.code == 1


def test_main_quand_la_base_ne_repond_pas(monkeypatch, caplog):
    def panne(question):
        raise psycopg.OperationalError('could not translate host name "secret@db"')

    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    monkeypatch.setattr(repondre, "repondre", panne)
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch, "frelon")
    assert sortie.value.code == 1
    assert "OperationalError" in caplog.text
    assert "secret" not in caplog.text


def test_main_sans_vecteur_en_base(monkeypatch, caplog):
    def sans_vecteur(question):
        raise repondre.AucunVecteur("lancer d'abord calculer_les_embeddings")

    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    monkeypatch.setattr(repondre, "repondre", sans_vecteur)
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch, "frelon")
    assert sortie.value.code == 1
    assert "calculer_les_embeddings" in caplog.text


def test_main_quand_le_service_echoue(monkeypatch, caplog):
    def echec(question):
        raise ErreurServiceIA("Service d'IA : erreur 503")

    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    monkeypatch.setattr(repondre, "repondre", echec)
    with pytest.raises(SystemExit) as sortie:
        lancer(monkeypatch, "frelon")
    assert sortie.value.code == 1
    assert "503" in caplog.text
