"""Tests du service d'IA (bloc 2) : la configuration et le client, sans réseau.

Aucun appel ne part chez Mistral : requests.post est remplacé par une fausse
fonction, et la clé est une valeur d'essai.
"""

import csv

import pytest
import requests

from bloc2_service_ia import client_mistral, configuration
from bloc2_service_ia.client_mistral import ErreurServiceIA, Reponse, ServiceInutilisable

PERIMETRES = configuration.lire_les_perimetres()


class FausseReponse:
    """Imite la réponse de requests.post, sans passer par Internet."""

    def __init__(self, statut=200, donnees=None):
        self.status_code = statut
        self._donnees = donnees

    def json(self):
        if self._donnees is None:
            raise ValueError("pas du JSON")
        return self._donnees


def reponse_de_mistral(contenu: str, entree: int = 1200, sortie: int = 9) -> dict:
    """Le JSON que rend Mistral, avec le contenu donné."""
    return {
        "id": "abc123",
        "model": "mistral-small-2603",
        "usage": {"prompt_tokens": entree, "completion_tokens": sortie},
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"content": contenu}}],
    }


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
        appels.append({"adresse": adresse, "json": json, "headers": headers, "timeout": timeout})
        suivante = file.pop(0)
        if isinstance(suivante, Exception):
            raise suivante
        return suivante

    monkeypatch.setattr(client_mistral.requests, "post", faux_post)
    return appels


# --- La configuration ---


def test_vingt_quatre_perimetres():
    assert len(PERIMETRES) == 24
    assert "Intérieur" in PERIMETRES


def test_le_point_d_acces_est_europeen_et_le_modele_fige():
    assert configuration.ADRESSE.startswith("https://api.eu.mistral.ai/")
    assert configuration.MODELE == "mistral-small-2603"
    assert configuration.TEMPERATURE == 0


def test_cout_estime():
    # Un million de jetons en entrée : 0,15 $ + 10 % pour l'Europe.
    assert configuration.cout_estime(1_000_000, 0) == pytest.approx(0.165)
    assert configuration.cout_estime(0, 1_000_000) == pytest.approx(0.66)
    assert configuration.cout_estime(0, 0) == 0


# --- Ce qui part chez Mistral ---


def test_nom_de_l_auteur():
    texte = "M. Jean-Pierre de La Tour attire l'attention de M. le ministre sur les gares."
    assert client_mistral.nom_de_l_auteur(texte) == "Jean-Pierre de La Tour"


def test_nom_de_l_auteur_avec_une_particule_d_apostrophe():
    texte = "Mme Anne d'Ornano interroge M. le ministre sur les ports."
    assert client_mistral.nom_de_l_auteur(texte) == "Anne d'Ornano"


def test_nom_de_l_auteur_s_arrete_a_la_virgule():
    texte = "M. Jean Dupont, sénateur du Nord, attire l'attention de M. le ministre sur les ports."
    assert client_mistral.nom_de_l_auteur(texte) == "Jean Dupont"


def test_le_premier_ministre_n_est_pas_un_auteur():
    texte = "M. le Premier ministre est interrogé sur la défense nationale."
    assert client_mistral.nom_de_l_auteur(texte) is None


@pytest.mark.parametrize(
    "texte", [None, "", "Les gares ferment.", "M. le ministre ferme les gares."]
)
def test_nom_de_l_auteur_introuvable(texte):
    assert client_mistral.nom_de_l_auteur(texte) is None


def test_retirer_le_nom():
    texte = "Dès lors, M. Dupont demande si Jean Dupont peut agir."
    assert client_mistral.retirer_le_nom(texte, "Jean Dupont") == "Dès lors, demande si peut agir."


def test_retirer_le_nom_sans_nom():
    assert client_mistral.retirer_le_nom("Un texte.", None) == "Un texte."


def test_le_message_n_a_ni_la_formule_ni_l_auteur():
    texte = (
        "M. Jean Dupont attire l'attention de M. le ministre de l'intérieur sur la police. "
        "Monsieur Dupont rappelle que la commune manque d'agents."
    )
    message = client_mistral.preparer_le_message("Police municipale", texte)
    assert message.startswith("Titre : Police municipale\nTexte : la police.")
    assert "Dupont" not in message
    assert "ministre de l'intérieur" not in message


def test_le_nom_suivi_d_une_virgule_ne_part_pas():
    texte = (
        "M. Jean Dupont, sénateur du Nord, attire l'attention de M. le ministre sur les ports. "
        "M. Dupont rappelle leur rôle."
    )
    assert "Dupont" not in client_mistral.preparer_le_message("Ports", texte)


def test_le_message_d_une_question_sans_texte():
    message = client_mistral.preparer_le_message("Gare fermée", None)
    assert message == "Titre : Gare fermée\nTexte : (pas de texte)"


# --- L'appel complet, et les erreurs ---


def demander() -> Reponse:
    """Un appel ordinaire, avec une consigne et un message d'essai."""
    return client_mistral.demander_un_texte("La consigne", "Le message", "consigne-essai")


def test_la_requete_porte_les_reglages(monkeypatch):
    appels = simuler(monkeypatch, FausseReponse(200, reponse_de_mistral("Une réponse.")))
    assert demander() == Reponse("réponse", "Une réponse.", 1200, 9, 0.0, "abc123")
    assert appels[0]["adresse"] == "https://api.eu.mistral.ai/v1/chat/completions"
    assert appels[0]["headers"] == {"Authorization": "Bearer cle-de-test"}
    assert appels[0]["timeout"] == 30
    corps = appels[0]["json"]
    assert corps["model"] == "mistral-small-2603"
    assert corps["temperature"] == 0
    assert corps["reasoning_effort"] == "none"
    assert corps["messages"][0] == {"role": "system", "content": "La consigne"}
    assert corps["messages"][1] == {"role": "user", "content": "Le message"}


@pytest.mark.parametrize("donnees", [{}, {"choices": ["Culture"]}])
def test_une_reponse_sans_contenu_est_vide(monkeypatch, donnees):
    simuler(monkeypatch, FausseReponse(200, donnees))
    reponse = demander()
    assert reponse.statut == "vide"
    assert reponse.jetons_entree == 0


def test_une_reponse_en_morceaux_est_gardee(monkeypatch):
    donnees = reponse_de_mistral("")
    donnees["choices"][0]["message"]["content"] = [{"type": "text", "text": "Culture"}]
    simuler(monkeypatch, FausseReponse(200, donnees))
    assert "Culture" in demander().brut


def test_chaque_appel_est_note_sans_le_texte(monkeypatch, caplog):
    simuler(monkeypatch, FausseReponse(200, reponse_de_mistral("Une réponse.")))
    caplog.set_level("INFO")
    client_mistral.demander_un_texte("La consigne", "Titre secret", "consigne-essai")
    with client_mistral.FICHIER_DES_APPELS.open(encoding="utf-8") as fichier:
        lignes = list(csv.DictReader(fichier))
    assert lignes[0]["commande"] == "repondre"
    assert lignes[0]["statut"] == "réponse"
    assert lignes[0]["jetons_entree"] == "1200"
    assert lignes[0]["modele"] == "mistral-small-2603"
    journal = caplog.text + client_mistral.FICHIER_DES_APPELS.read_text(encoding="utf-8")
    assert "secret" not in journal
    assert "cle-de-test" not in journal


def test_le_fichier_des_appels_garde_une_seule_entete(monkeypatch):
    contenu = reponse_de_mistral("Une réponse.")
    simuler(monkeypatch, FausseReponse(200, contenu), FausseReponse(200, contenu))
    demander()
    demander()
    lignes = client_mistral.FICHIER_DES_APPELS.read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 3
    assert lignes[0].startswith("date,commande")


def test_sans_cle_on_n_appelle_pas(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY")
    appels = simuler(monkeypatch)
    with pytest.raises(ServiceInutilisable, match="MISTRAL_API_KEY"):
        demander()
    assert appels == []


@pytest.mark.parametrize("code", [400, 401, 402, 403, 404, 422])
def test_une_erreur_4xx_arrete_tout(monkeypatch, code):
    simuler(monkeypatch, FausseReponse(code))
    with pytest.raises(ServiceInutilisable, match=str(code)):
        demander()


def test_le_message_d_erreur_ne_montre_pas_la_cle(monkeypatch):
    simuler(monkeypatch, FausseReponse(401))
    with pytest.raises(ServiceInutilisable) as erreur:
        demander()
    assert "cle-de-test" not in str(erreur.value)


@pytest.mark.parametrize("code", [500, 502, 503])
def test_une_erreur_5xx_ne_touche_que_cette_question(monkeypatch, code):
    simuler(monkeypatch, FausseReponse(code))
    with pytest.raises(ErreurServiceIA) as erreur:
        demander()
    assert not isinstance(erreur.value, ServiceInutilisable)


def test_429_on_attend_puis_on_reessaie_une_fois(monkeypatch):
    attentes = []
    monkeypatch.setattr(client_mistral.time, "sleep", attentes.append)
    appels = simuler(
        monkeypatch,
        FausseReponse(429),
        FausseReponse(200, reponse_de_mistral("Une réponse.")),
    )
    assert demander().brut == "Une réponse."
    assert len(appels) == 2
    assert attentes == [10]


def test_429_deux_fois_la_question_echoue(monkeypatch):
    appels = simuler(monkeypatch, FausseReponse(429), FausseReponse(429))
    with pytest.raises(ErreurServiceIA, match="429") as erreur:
        demander()
    assert not isinstance(erreur.value, ServiceInutilisable)
    assert len(appels) == 2


@pytest.mark.parametrize(
    "panne", [requests.ConnectionError("réseau coupé"), requests.Timeout("trop long")]
)
def test_erreur_reseau(monkeypatch, panne):
    simuler(monkeypatch, panne)
    with pytest.raises(ErreurServiceIA, match=type(panne).__name__):
        demander()


def test_une_reponse_qui_n_est_pas_du_json(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, None))
    with pytest.raises(ErreurServiceIA, match="JSON"):
        demander()


def test_une_reponse_json_qui_n_est_pas_un_objet(monkeypatch):
    simuler(monkeypatch, FausseReponse(200, ["Culture"]))
    with pytest.raises(ErreurServiceIA, match="objet"):
        demander()


def test_un_appel_en_echec_laisse_aussi_sa_ligne(monkeypatch):
    simuler(monkeypatch, FausseReponse(503))
    with pytest.raises(ErreurServiceIA):
        demander()
    with client_mistral.FICHIER_DES_APPELS.open(encoding="utf-8") as fichier:
        lignes = list(csv.DictReader(fichier))
    assert lignes[0]["statut"] == "erreur"
    assert lignes[0]["jetons_entree"] == "0"


def test_la_duree_ne_compte_pas_l_attente_apres_un_429(monkeypatch):
    horloge = iter([0.0, 100.0, 100.5])  # départ, après l'attente, fin
    monkeypatch.setattr(client_mistral.time, "perf_counter", lambda: next(horloge))
    simuler(monkeypatch, FausseReponse(429), FausseReponse(200, {}))
    _, duree = client_mistral.envoyer({}, "cle-de-test")
    assert duree == 0.5


# --- Le bilan d'un passage ---
