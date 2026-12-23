"""Tests de la page « Interroger les réponses des ministres » (bloc 3).

La base est simulée, et repondre() est remplacée : aucun appel ne part chez Mistral.
La fonction repondre() elle-même est testée dans test_repondre.py.
"""

import datetime
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from types import SimpleNamespace

import psycopg
import pytest
from fastapi.testclient import TestClient

from bloc2_service_ia import configuration
from bloc2_service_ia import repondre as commande_repondre
from bloc2_service_ia.client_mistral import ErreurServiceIA, ServiceInutilisable
from bloc2_service_ia.repondre import (
    REPONSE_SANS_SOURCE,
    AucunVecteur,
    QuestionVide,
    Resultat,
    Source,
)
from bloc3_application import app as application
from commun import limite_de_questions
from commun.limite_de_questions import QUESTIONS_PAR_HEURE
from commun.securite import creer_jeton

QUESTION = "Que fait l'État contre le frelon asiatique ?"
LIEN_DU_MENU = '<a href="/reponses" aria-current="page">Interroger les réponses</a>'


def une_source(**champs) -> Source:
    """Une source inventée, avec ses dates et l'adresse de sa page."""
    valeurs = {
        "reference": "SEQ230607026",
        "titre": "Lutte contre le frelon asiatique",
        "date_question": datetime.date(2023, 6, 1),
        "url": "https://www.senat.fr/questions/base/2023/qSEQ230607026.html",
        "texte_question": "Texte de la question.",
        "date_reponse": datetime.date(2023, 9, 14),
        "texte_reponse": "Texte de la réponse.",
        "score": 0.9,
    }
    return Source(**(valeurs | champs))


@pytest.fixture
def client(monkeypatch) -> TestClient:
    """Un navigateur connecté avec un compte « utilisateur »."""
    monkeypatch.setattr(application, "lire_le_role", lambda email: (1, "utilisateur"))
    navigateur = TestClient(application.app)
    navigateur.cookies.set("session", creer_jeton("louis@exemple.fr", audience="application"))
    return navigateur


@pytest.fixture
def questions_recues(monkeypatch) -> list[str]:
    """Remplace repondre() : elle rend une réponse et une source, et note ce qu'elle reçoit."""
    recues = []

    def fausse_reponse(question):
        recues.append(question)
        return Resultat("Un plan national existe [SEQ230607026].", [une_source()])

    monkeypatch.setattr(application, "repondre", fausse_reponse)
    return recues


def rendre(monkeypatch, resultat: Resultat) -> None:
    """Remplace repondre() par une fonction qui rend le résultat donné."""
    monkeypatch.setattr(application, "repondre", lambda question: resultat)


def echouer(monkeypatch, erreur: Exception) -> None:
    """Remplace repondre() par une fonction qui lève l'erreur donnée."""

    def panne(question):
        raise erreur

    monkeypatch.setattr(application, "repondre", panne)


# --- L'accès ---


def test_sans_connexion_la_page_renvoie_vers_la_connexion(questions_recues):
    anonyme = TestClient(application.app)
    for reponse in (
        anonyme.get("/reponses", follow_redirects=False),
        anonyme.post("/reponses", data={"question": QUESTION}, follow_redirects=False),
    ):
        assert reponse.status_code == 303
        assert reponse.headers["location"] == "/connexion"
    assert questions_recues == []  # rien ne part chez Mistral


@pytest.mark.parametrize("role", ["utilisateur", "administrateur"])
def test_les_deux_roles_ont_droit_a_la_page(client, questions_recues, monkeypatch, role):
    monkeypatch.setattr(application, "lire_le_role", lambda email: (1, role))
    assert client.get("/reponses").status_code == 200
    page = client.post("/reponses", data={"question": QUESTION})
    assert page.status_code == 200
    assert ('href="/administration"' in page.text) == (role == "administrateur")


# --- La page, avant toute question ---


def test_la_page_vide_montre_le_formulaire_et_le_menu(client):
    reponse = client.get("/reponses")
    assert reponse.status_code == 200
    assert '<label for="question">Votre question</label>' in reponse.text
    assert 'aria-describedby="aide-question aide-envoi"' in reponse.text
    assert LIEN_DU_MENU in reponse.text
    assert '<a href="/">Adresser une question</a>' in reponse.text  # l'autre lien n'est pas actif
    assert "La réponse</h2>" not in reponse.text and "Les sources" not in reponse.text


def test_les_limites_du_formulaire_viennent_des_reglages(client):
    page = client.get("/reponses").text
    assert f'maxlength="{configuration.LONGUEUR_MAX_DE_LA_QUESTION}"' in page
    assert f'minlength="{application.LONGUEUR_MIN_DE_LA_QUESTION}"' in page


def test_la_page_dit_ou_part_la_question(client):
    page = " ".join(client.get("/reponses").text.split())
    assert "envoyée à Mistral AI, qui la traite dans l'Union européenne et l'AELE" in page
    assert "seulement à partir des réponses déjà publiées des ministres" in page


def test_chaque_exemple_est_un_formulaire_qui_pose_la_question(client, questions_recues):
    page = client.get("/reponses").text
    assert len(application.EXEMPLES_DE_QUESTIONS) == 3
    for exemple in application.EXEMPLES_DE_QUESTIONS:
        neutralise = exemple.replace("'", "&#39;")
        formulaire = (
            '<form method="post" action="/reponses">\n'
            f'            <input type="hidden" name="question" value="{neutralise}">\n'
            f'            <button type="submit" class="comme-un-lien">{neutralise}</button>'
        )
        assert formulaire in page
        assert client.post("/reponses", data={"question": exemple}).status_code == 200
    assert questions_recues == list(application.EXEMPLES_DE_QUESTIONS)


# --- Une question, une réponse ---


def test_une_question_affiche_la_reponse_et_sa_source(client, questions_recues):
    reponse = client.post("/reponses", data={"question": f"  {QUESTION}  "})
    assert reponse.status_code == 200
    assert questions_recues == [QUESTION]  # espaces enlevés
    assert '<p class="reponse">Un plan national existe [SEQ230607026].</p>' in reponse.text
    assert "<strong>SEQ230607026</strong> · Lutte contre le frelon asiatique" in reponse.text
    assert "Question : 01/06/2023." in reponse.text and "Réponse : 14/09/2023." in reponse.text
    assert (
        '<a href="https://www.senat.fr/questions/base/2023/qSEQ230607026.html">'
        "Lire SEQ230607026 sur le site du Sénat</a>"
    ) in reponse.text
    assert "Pour essayer" not in reponse.text
    assert LIEN_DU_MENU in reponse.text
    assert "Que fait l&#39;État contre le frelon asiatique ?</textarea>" in reponse.text


def test_une_source_sans_adresse_ni_dates(client, monkeypatch):
    source = une_source(url=None, date_question=None, date_reponse=None)
    rendre(monkeypatch, Resultat("Une réponse.", [source]))
    page = client.post("/reponses", data={"question": QUESTION}).text
    assert page.count("date inconnue") == 2
    assert "sur le site du Sénat</a>" not in page
    # Une adresse qui n'est pas une adresse web ne devient pas un lien non plus.
    rendre(monkeypatch, Resultat("Une réponse.", [une_source(url="javascript:alert(1)")]))
    page = client.post("/reponses", data={"question": QUESTION}).text
    assert "javascript:" not in page
    assert "sur le site du Sénat</a>" not in page


@pytest.mark.parametrize(
    ("reference", "url_de_la_base", "adresse"),
    [
        (
            "SEQ190309589",
            None,
            "https://www.senat.fr/questions/base/2019/qSEQ190309589.html",
        ),
        (
            "SEQ260207752",
            "http://www.senat.fr/questions/base/2026/qSEQ260207752.html",
            "http://www.senat.fr/questions/base/2026/qSEQ260207752.html",
        ),
        ("SEQRAG1", None, None),
    ],
    ids=["sans adresse en base", "avec adresse en base", "référence d'une autre forme"],
)
def test_le_lien_d_une_source_lue_dans_la_base(
    client, monkeypatch, reference, url_de_la_base, adresse
):
    # La base est simulée : elle rend une ligne, que lire_les_sources() transforme en source.
    ligne = (reference, "Un titre", None, url_de_la_base, "Question.", None, "Réponse.")
    curseur = SimpleNamespace(fetchall=lambda: [ligne])
    base = SimpleNamespace(execute=lambda requete, parametres: curseur)
    monkeypatch.setattr(commande_repondre, "connexion", lambda: nullcontext(base))
    sources = commande_repondre.lire_les_sources({reference: 0.9})
    rendre(monkeypatch, Resultat("Une réponse.", sources))
    page = client.post("/reponses", data={"question": QUESTION}).text
    assert f"<strong>{reference}</strong>" in page
    if adresse:
        assert f'<a href="{adresse}">Lire {reference} sur le site du Sénat</a>' in page
    else:
        assert "sur le site du Sénat</a>" not in page


def test_chaque_source_est_affichee_dans_l_ordre(client, monkeypatch):
    sources = [une_source(reference="SEQ1"), une_source(reference="SEQ2")]
    rendre(monkeypatch, Resultat("Une réponse.", sources))
    page = client.post("/reponses", data={"question": QUESTION}).text
    assert page.index("<strong>SEQ1</strong>") < page.index("<strong>SEQ2</strong>")


def test_je_ne_sais_pas_sans_liste_de_sources(client, monkeypatch):
    rendre(monkeypatch, Resultat(REPONSE_SANS_SOURCE, []))
    reponse = client.post("/reponses", data={"question": "Quelle est la recette de la tarte ?"})
    assert reponse.status_code == 200
    assert "Je ne sais pas : aucune question écrite du Sénat" in reponse.text
    assert "Les sources" not in reponse.text


def test_le_html_d_une_reponse_et_d_une_source_est_echappe(client, monkeypatch):
    source = une_source(titre="<b>Titre</b>")
    rendre(monkeypatch, Resultat("<script>alert(1)</script>", [source]))
    page = client.post("/reponses", data={"question": "<i>Le frelon</i>"}).text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page and "<script>" not in page
    assert "&lt;b&gt;Titre&lt;/b&gt;" in page and "<b>" not in page
    assert "&lt;i&gt;Le frelon&lt;/i&gt;</textarea>" in page


def test_un_retour_a_la_ligne_du_navigateur_compte_pour_un(client, questions_recues):
    client.post("/reponses", data={"question": "Ligne 1\r\nLigne 2"})
    assert questions_recues == ["Ligne 1\nLigne 2"]


# --- Les refus et les pannes ---

TROP_LONGUE = "x" * (configuration.LONGUEUR_MAX_DE_LA_QUESTION + 1)


@pytest.mark.parametrize("question", ["", "   \r\n ", "abc", TROP_LONGUE])
def test_une_question_hors_limites_est_refusee(client, questions_recues, question):
    reponse = client.post("/reponses", data={"question": question})
    assert reponse.status_code == 400
    message = "La question doit faire entre 5 et 1500 caractères."
    assert f'<p class="erreur" role="alert">{message}</p>' in reponse.text
    assert "Pour essayer" in reponse.text
    assert questions_recues == []  # rien ne part chez Mistral


def test_un_formulaire_sans_question_est_refuse(client, questions_recues):
    assert client.post("/reponses").status_code == 400
    assert questions_recues == []


def test_une_question_a_la_longueur_maximale_passe(client, questions_recues):
    longue = "x" * configuration.LONGUEUR_MAX_DE_LA_QUESTION
    assert client.post("/reponses", data={"question": longue}).status_code == 200
    assert questions_recues == [longue]


@pytest.mark.parametrize(
    ("erreur", "code", "message"),
    [
        (QuestionVide("La question est vide"), 400, "La question est vide."),
        (AucunVecteur("Aucun vecteur"), 503, "n&#39;est pas encore prête"),
        (ServiceInutilisable("clé vide"), 503, "sa clé manque ou il refuse les demandes"),
        (ErreurServiceIA("erreur 500"), 503, "Réessayez dans un instant."),
    ],
)
def test_une_erreur_du_service_donne_un_message(client, monkeypatch, erreur, code, message):
    echouer(monkeypatch, erreur)
    reponse = client.post("/reponses", data={"question": QUESTION})
    assert reponse.status_code == code
    assert '<p class="erreur" role="alert">' in reponse.text and message in reponse.text
    assert "frelon asiatique ?</textarea>" in reponse.text  # la question reste dans le champ


def test_la_base_en_panne_pendant_la_recherche_repond_503(client, monkeypatch):
    echouer(monkeypatch, psycopg.OperationalError("connection refused"))
    reponse = client.post("/reponses", data={"question": QUESTION})
    assert reponse.status_code == 503
    assert "connection refused" not in reponse.text


# --- La limite de questions par heure ---


def poser(client, fois: int) -> list[int]:
    """Pose la même question plusieurs fois, et rend les codes de réponse."""
    return [client.post("/reponses", data={"question": QUESTION}).status_code for _ in range(fois)]


def test_la_page_dit_la_limite_de_questions(client):
    assert QUESTIONS_PAR_HEURE == 20
    assert "20 questions par heure au plus." in client.get("/reponses").text


def test_la_vingtieme_question_passe_et_la_suivante_est_refusee(client, questions_recues):
    assert poser(client, 20) == [200] * 20
    reponse = client.post("/reponses", data={"question": QUESTION})
    assert reponse.status_code == 429
    message = "Vous avez posé 20 questions en une heure. Réessayez plus tard."
    assert f'<p class="erreur" role="alert">{message}</p>' in reponse.text
    assert "frelon asiatique ?</textarea>" in reponse.text  # la question reste dans le champ
    assert len(questions_recues) == 20  # la 21e n'est pas partie chez Mistral


def test_un_autre_compte_n_est_pas_gene(client, questions_recues, monkeypatch):
    assert poser(client, 21)[-1] == 429
    monkeypatch.setattr(application, "lire_le_role", lambda email: (2, "utilisateur"))
    assert poser(client, 1) == [200]


def test_une_question_hors_limites_de_longueur_ne_compte_pas(client, questions_recues):
    for question in ["abc", TROP_LONGUE] * 15:
        assert client.post("/reponses", data={"question": question}).status_code == 400
    assert poser(client, 21) == [200] * 20 + [429]


def test_apres_une_heure_le_compte_peut_reposer(client, questions_recues, horloge):
    assert poser(client, 20) == [200] * 20
    horloge.avancer(minutes=59, secondes=59)
    assert poser(client, 1) == [429]
    horloge.avancer(secondes=1)
    # Le refus de tout à l'heure n'a pas compté : les vingt questions sont de nouveau là.
    assert poser(client, 21) == [200] * 20 + [429]


def test_une_question_compte_meme_si_mistral_est_en_panne(client, monkeypatch):
    echouer(monkeypatch, ErreurServiceIA("erreur 500"))
    assert poser(client, 21) == [503] * 20 + [429]


def test_les_questions_de_plus_d_une_heure_quittent_la_memoire(horloge):
    for compte in range(100):
        limite_de_questions.compter_une_question(compte)
    horloge.avancer(minutes=60)
    limite_de_questions.compter_une_question(1)
    assert limite_de_questions.questions == [(1, horloge.heure)]


def test_des_questions_envoyees_en_meme_temps_ne_passent_pas_a_plus_de_vingt():
    with ThreadPoolExecutor(max_workers=50) as fils:
        acceptees = list(fils.map(limite_de_questions.compter_une_question, [1] * 200))
    assert sum(acceptees) == 20


def test_l_heure_de_la_limite_est_celle_de_l_ordinateur():
    assert limite_de_questions.maintenant().tzinfo is not None  # une heure avec son fuseau (UTC)


# --- Le journal ---


def test_le_journal_dit_le_refus_sans_l_email_ni_la_question(client, questions_recues, caplog):
    poser(client, 20)
    with caplog.at_level("WARNING", logger="application"):
        poser(client, 1)
    assert "Question refusée : un compte a atteint la limite par heure" in caplog.text
    assert "frelon" not in caplog.text and "louis@exemple.fr" not in caplog.text


def test_le_journal_n_ecrit_ni_la_question_ni_la_reponse(client, questions_recues, caplog):
    with caplog.at_level("INFO"):
        client.post("/reponses", data={"question": QUESTION})
    assert "frelon" not in caplog.text and "plan national" not in caplog.text


def test_le_journal_dit_la_panne_sans_la_question(client, monkeypatch, caplog):
    echouer(monkeypatch, ErreurServiceIA("Service d'IA injoignable : ConnectTimeout"))
    with caplog.at_level("ERROR", logger="application"):
        client.post("/reponses", data={"question": QUESTION})
    assert "Appel au service d'IA en erreur" in caplog.text
    assert "ConnectTimeout" in caplog.text
    assert "frelon" not in caplog.text and "louis@exemple.fr" not in caplog.text
