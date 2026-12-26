"""Tests du modèle et de son API (bloc 2), avec un petit modèle entraîné sur des titres inventés."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from bloc2_modele import api_modele, entrainer
from commun.securite import creer_jeton, lire_jeton

client = TestClient(api_modele.app)


def entete():
    return {"Authorization": f"Bearer {creer_jeton('testeur')}"}


@pytest.fixture
def petit_modele(petits_exemples, monkeypatch):
    """Entraîne un modèle sur les exemples inventés, et le prête à l'API."""
    modele = entrainer.creer_le_modele().fit(
        petits_exemples["document"], petits_exemples["perimetre"]
    )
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


def test_predire_avec_le_texte(petit_modele):
    question = {
        "titre": "Une question sur un sujet",
        "texte": "M. Jean Dupont attire l'attention de M. le ministre sur le musée et le patrimoine.",
    }
    reponse = client.post("/predire", json=question, headers=entete())
    assert reponse.status_code == 200
    assert reponse.json()["propositions"][0]["perimetre"] == "Culture"


def test_predire_avec_un_texte_vide_ou_absent(petit_modele):
    for texte in ["", None]:
        question = {"titre": "fermeture de la ligne de train", "texte": texte}
        reponse = client.post("/predire", json=question, headers=entete())
        assert reponse.json()["propositions"][0]["perimetre"] == "Transports"


def test_mots_qui_ont_compte_du_plus_au_moins_influent(petit_modele):
    document = "fermeture de la ligne de train à la gare, travaux sur la route"
    position = list(petit_modele.classes_).index("Transports")
    mots = api_modele.mots_qui_ont_compte(petit_modele, document, position)
    # Le même calcul, refait ici sur tous les mots que le modèle connaît.
    notes = petit_modele.named_steps["tfidf"].transform([document]).toarray()[0]
    produits = notes * petit_modele.named_steps["classifieur"].coef_[position]
    poids = dict(
        zip(petit_modele.named_steps["tfidf"].get_feature_names_out(), produits, strict=True)
    )
    assert len(mots) == 3  # le document a plus de trois mots qui comptent
    trois_plus_lourds = sorted(poids.values(), reverse=True)[:3]
    assert [m.poids for m in mots] == [round(p, 2) for p in trois_plus_lourds]  # arrondis
    assert [poids[m.mot] for m in mots] == trois_plus_lourds  # chaque poids va avec son mot


def test_mots_qui_ont_compte_ecarte_un_mot_qui_fait_baisser(petit_modele):
    position = list(petit_modele.classes_).index("Transports")
    mots = api_modele.mots_qui_ont_compte(petit_modele, "musée et train", position)
    assert [m.mot for m in mots] == ["train"]


def test_mots_qui_ont_compte_cache_un_mot_sous_le_poids_minimal(petit_modele, monkeypatch):
    position = list(petit_modele.classes_).index("Transports")
    coefficients = petit_modele.named_steps["classifieur"].coef_.copy()
    monkeypatch.setattr(petit_modele.named_steps["classifieur"], "coef_", coefficients)
    colonne = petit_modele.named_steps["tfidf"].vocabulary_["train"]
    # Le document n'a qu'un mot connu : sa note TF-IDF vaut 1, et son poids est son coefficient.
    for coefficient, attendu in [
        (0.099, []),
        (0.101, [("train", 0.1)]),
        (0.126, [("train", 0.13)]),
    ]:
        coefficients[position, colonne] = coefficient
        mots = api_modele.mots_qui_ont_compte(petit_modele, "train", position)
        assert [(m.mot, m.poids) for m in mots] == attendu


def test_mots_qui_ont_compte_sans_aucun_mot_connu(petit_modele):
    for document in ["xylophone zygomatique", ""]:
        assert api_modele.mots_qui_ont_compte(petit_modele, document, 0) == []


def test_predire_rend_les_mots_avec_ou_sans_texte(petit_modele):
    for texte in ["", None]:
        question = {"titre": "Le train", "texte": texte}
        premier = client.post("/predire", json=question, headers=entete()).json()["propositions"][0]
        assert [m["mot"] for m in premier["mots"]] == ["train"]
    question = {"titre": "Le train", "texte": "La gare."}
    premier = client.post("/predire", json=question, headers=entete()).json()["propositions"][0]
    assert {m["mot"] for m in premier["mots"]} == {"train", "gare"}  # le texte apporte ses mots


def test_predire_rend_trois_mots_au_plus_pour_chaque_proposition(petit_modele):
    question = {"titre": "fermeture de la ligne de train et du musée, travaux sur la route"}
    reponse = client.post("/predire", json=question, headers=entete())
    propositions = reponse.json()["propositions"]
    assert len(propositions) == 3
    for proposition in propositions:
        assert len(proposition["mots"]) <= 3
        assert all(set(mot) == {"mot", "poids"} for mot in proposition["mots"])
        poids = [mot["poids"] for mot in proposition["mots"]]
        assert poids == sorted(poids, reverse=True)
        assert all(p >= 0.10 for p in poids)


def test_predire_sans_aucun_mot_connu_rend_des_listes_vides(petit_modele):
    question = {"titre": "xylophone zygomatique"}
    reponse = client.post("/predire", json=question, headers=entete())
    assert reponse.status_code == 200
    assert [p["mots"] for p in reponse.json()["propositions"]] == [[], [], []]


def test_predire_un_texte_trop_long_renvoie_422(petit_modele):
    question = {"titre": "Fermeture d'une gare", "texte": "x" * 10_001}
    assert client.post("/predire", json=question, headers=entete()).status_code == 422


def test_lire_les_exemples_prepare_le_titre_et_le_texte(monkeypatch):
    class FausseConnexion:
        def __enter__(self):
            return self

        def __exit__(self, *erreur):
            return False

        def execute(self, requete):
            return self

        def fetchall(self):
            texte = "M. Jean Dupont attire l'attention de M. le ministre sur les trains."
            return [("Gare fermée", texte, "Transports"), ("Police", None, "Intérieur")]

    monkeypatch.setattr(entrainer, "connexion", FausseConnexion)
    exemples = entrainer.lire_les_exemples()
    assert list(exemples["document"]) == ["Gare fermée les trains.", "Police"]
    assert list(exemples["perimetre"]) == ["Transports", "Intérieur"]


def test_les_exemples_sont_lus_dans_un_ordre_fixe():
    # Sans ordre fixe, le tirage au hasard change quand l'ordre des lignes sur le disque change.
    assert "ORDER BY q.reference" in entrainer.REQUETE_EXEMPLES


def test_predire_compte_dans_metrics(petit_modele):
    client.post("/predire", json={"titre": "musée et patrimoine"}, headers=entete())
    texte = client.get("/metrics").text
    assert 'parlia_predictions_total{perimetre="Culture"}' in texte
    assert "parlia_confiance_count" in texte


def test_metrics_publie_la_derniere_comparaison(tmp_path, monkeypatch):
    fichier = tmp_path / "comparaison.json"
    monkeypatch.setattr(api_modele, "CHEMIN_COMPARAISON", fichier)
    fichier.write_text('{"questions": 157, "premier": 114, "dans_les_trois": 150}')
    texte = client.get("/metrics").text
    assert "parlia_reponses_comparees 157.0" in texte
    assert "parlia_reponses_dans_les_trois 150.0" in texte
    assert api_modele.dater_la_comparaison() == fichier.stat().st_mtime


def test_sans_comparaison_la_date_est_inconnue(tmp_path, monkeypatch):
    monkeypatch.setattr(api_modele, "CHEMIN_COMPARAISON", tmp_path / "absent.json")
    assert "parlia_comparaison_date_seconds NaN" in client.get("/metrics").text


@pytest.mark.parametrize("contenu", [None, "", "{}"])
def test_sans_comparaison_lisible_la_mesure_est_inconnue(tmp_path, monkeypatch, contenu):
    fichier = tmp_path / "comparaison.json"
    if contenu is not None:
        fichier.write_text(contenu)
    monkeypatch.setattr(api_modele, "CHEMIN_COMPARAISON", fichier)
    reponse = client.get("/metrics")
    assert reponse.status_code == 200
    assert "parlia_reponses_comparees NaN" in reponse.text


def test_sante_dit_si_le_modele_est_charge(petit_modele):
    assert client.get("/sante").json() == {"statut": "ok", "modele_charge": True}


def test_predire_un_titre_trop_long_renvoie_422(petit_modele):
    reponse = client.post("/predire", json={"titre": "x" * 501}, headers=entete())
    assert reponse.status_code == 422


def test_entrainer_sur_une_base_vide_s_arrete_avec_un_message(monkeypatch):
    monkeypatch.setattr(
        entrainer, "lire_les_exemples", lambda: pd.DataFrame(columns=["document", "perimetre"])
    )
    with pytest.raises(SystemExit) as sortie:
        entrainer.main()
    assert "collecte" in str(sortie.value.code)


def test_token_de_l_api_du_modele():
    formulaire = {"username": "testeur", "password": "mot-de-passe-de-test"}
    reponse = client.post("/token", data=formulaire)
    assert reponse.status_code == 200
    assert reponse.json()["token_type"] == "bearer"
    assert lire_jeton(reponse.json()["access_token"]) == "testeur"
    faux = {"username": "testeur", "password": "faux"}
    assert client.post("/token", data=faux).status_code == 401


def test_token_de_l_api_du_modele_bloque_apres_cinq_echecs():
    faux = {"username": "testeur", "password": "faux"}
    for _ in range(5):
        assert client.post("/token", data=faux).status_code == 401
    bon = {"username": "testeur", "password": "mot-de-passe-de-test"}
    reponse = client.post("/token", data=bon)
    assert reponse.status_code == 429
    assert int(reponse.headers["retry-after"]) > 0
