"""Tests de l'API de données (bloc 1). La base est remplacée par de fausses fonctions."""

from fastapi.testclient import TestClient

from bloc1_donnees import api_donnees
from commun.securite import creer_jeton

client = TestClient(api_donnees.app)


def entete():
    return {"Authorization": f"Bearer {creer_jeton('testeur')}"}


def test_sante_sans_jeton():
    assert client.get("/sante").json() == {"statut": "ok"}


def test_questions_sans_jeton_renvoie_401():
    assert client.get("/questions").status_code == 401


def test_questions_avec_un_faux_jeton_renvoie_401():
    reponse = client.get("/questions", headers={"Authorization": "Bearer faux"})
    assert reponse.status_code == 401


def test_questions_avec_jeton(monkeypatch):
    appels = []

    def fausse_lecture(limite, perimetre, decalage):
        appels.append((limite, perimetre, decalage))
        return [{"reference": "SEQ1", "titre": "Un titre"}]

    monkeypatch.setattr(api_donnees, "lire_questions", fausse_lecture)
    reponse = client.get("/questions?limite=5&perimetre=Culture", headers=entete())
    assert reponse.status_code == 200
    assert reponse.json() == [{"reference": "SEQ1", "titre": "Un titre"}]
    assert appels == [(5, "Culture", 0)]  # sans décalage : les plus récentes


def test_questions_avec_un_decalage(monkeypatch):
    appels = []
    monkeypatch.setattr(api_donnees, "lire_questions", lambda *args: appels.append(args) or [])
    reponse = client.get("/questions?limite=100&decalage=200", headers=entete())
    assert reponse.status_code == 200
    assert appels == [(100, None, 200)]


def test_questions_avec_un_decalage_negatif_renvoie_422():
    assert client.get("/questions?decalage=-1", headers=entete()).status_code == 422


def test_questions_avec_un_decalage_qui_n_est_pas_un_nombre_renvoie_422():
    assert client.get("/questions?decalage=dix", headers=entete()).status_code == 422


def test_questions_avec_un_decalage_trop_grand_renvoie_422():
    assert client.get("/questions?decalage=1000001", headers=entete()).status_code == 422


def test_questions_au_dela_de_la_fin_rend_une_liste_vide(monkeypatch):
    monkeypatch.setattr(api_donnees, "lire_questions", lambda *args: [])
    reponse = client.get("/questions?decalage=1000000", headers=entete())
    assert reponse.status_code == 200
    assert reponse.json() == []


def test_questions_limite_trop_grande_renvoie_422():
    assert client.get("/questions?limite=1000", headers=entete()).status_code == 422


def test_une_question_introuvable_renvoie_404(monkeypatch):
    monkeypatch.setattr(api_donnees, "lire_une_question", lambda reference: None)
    assert client.get("/questions/SEQ0", headers=entete()).status_code == 404


def test_une_question_trouvee(monkeypatch):
    monkeypatch.setattr(
        api_donnees, "lire_une_question", lambda reference: {"reference": reference}
    )
    assert client.get("/questions/SEQ1", headers=entete()).json() == {"reference": "SEQ1"}


def test_une_question_rend_son_texte(monkeypatch):
    # La route rend le texte lu en base sans le retirer ni le changer.
    question = {"reference": "SEQ1", "texte": "M. X attire l'attention sur la gare."}
    monkeypatch.setattr(api_donnees, "lire_une_question", lambda reference: question)
    assert client.get("/questions/SEQ1", headers=entete()).json()["texte"] == question["texte"]


def test_une_question_sans_texte_rend_null(monkeypatch):
    # Une question venue du fichier CSV seul n'a pas de texte en base.
    question = {"reference": "SEQ1", "texte": None}
    monkeypatch.setattr(api_donnees, "lire_une_question", lambda reference: question)
    assert client.get("/questions/SEQ1", headers=entete()).json() == question


def test_seule_la_requete_d_une_question_lit_le_texte():
    # La liste reste légère : le texte ne vient qu'avec une question demandée seule.
    assert "q.texte" in api_donnees.REQUETE_UNE_QUESTION
    assert "texte" not in api_donnees.REQUETE_QUESTIONS


def test_metrics_pour_prometheus():
    reponse = client.get("/metrics")
    assert reponse.status_code == 200
    assert "http_requests_total" in reponse.text


def test_une_question_sans_jeton_renvoie_401():
    assert client.get("/questions/SEQ1").status_code == 401
