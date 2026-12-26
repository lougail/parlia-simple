"""Tests de l'application web et des comptes (bloc 3). La base et l'API du modèle sont simulées."""

from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
import requests
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from bloc3_application import app as application
from bloc3_application import comptes
from commun import blocage
from commun.securite import creer_jeton

client = TestClient(application.app)
# Un second navigateur, qui appelle depuis une autre adresse (réservée aux exemples).
intrus = TestClient(application.app, client=("192.0.2.66", 50000))
EMPREINTE = comptes.hacher("un-mot-de-passe-solide")


@pytest.fixture
def base_simulee(monkeypatch):
    """Remplace les lectures et écritures en base par des listes en mémoire."""
    enregistrees = []
    monkeypatch.setattr(
        application,
        "trouver_un_compte",
        lambda email: (1, EMPREINTE) if email == "louis@exemple.fr" else None,
    )
    monkeypatch.setattr(
        application,
        "enregistrer_la_prediction",
        lambda email, titre, proposition: enregistrees.append((email, titre, proposition)),
    )
    monkeypatch.setattr(application, "lire_l_historique", lambda email: [])
    monkeypatch.setattr(
        application,
        "lire_le_role",
        lambda email: (1, "utilisateur") if email == "louis@exemple.fr" else None,
    )
    return enregistrees


def connecter():
    client.cookies.set("session", creer_jeton("louis@exemple.fr", audience="application"))


def test_hacher_puis_verifier():
    assert comptes.mot_de_passe_correct("un-mot-de-passe-solide", EMPREINTE)
    assert not comptes.mot_de_passe_correct("un-autre-mot-de-passe", EMPREINTE)


def test_un_mot_de_passe_trop_long_est_refuse_sans_planter():
    assert not comptes.mot_de_passe_correct("x" * 100, EMPREINTE)


def test_creer_un_compte_refuse_un_mot_de_passe_court():
    with pytest.raises(ValueError):
        comptes.creer_un_compte("louis@exemple.fr", "court")


def test_accueil_sans_connexion_renvoie_vers_la_connexion():
    client.cookies.clear()
    reponse = client.get("/", follow_redirects=False)
    assert reponse.status_code == 303
    assert reponse.headers["location"] == "/connexion"


def test_page_de_connexion():
    assert "Se connecter" in client.get("/connexion").text


def test_connexion_reussie_pose_le_cookie(base_simulee):
    client.cookies.clear()
    reponse = client.post(
        "/connexion",
        data={"email": "louis@exemple.fr", "mot_de_passe": "un-mot-de-passe-solide"},
        follow_redirects=False,
    )
    assert reponse.status_code == 303
    cookie = reponse.headers["set-cookie"]
    assert "session=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie


def test_connexion_avec_un_mauvais_mot_de_passe(base_simulee):
    reponse = client.post("/connexion", data={"email": "louis@exemple.fr", "mot_de_passe": "faux"})
    assert reponse.status_code == 401
    assert "Email ou mot de passe incorrect" in reponse.text


def test_connexion_avec_un_email_inconnu(base_simulee):
    reponse = client.post("/connexion", data={"email": "inconnu@exemple.fr", "mot_de_passe": "x"})
    assert reponse.status_code == 401


BON = {"email": "louis@exemple.fr", "mot_de_passe": "un-mot-de-passe-solide"}
FAUX = {"email": "louis@exemple.fr", "mot_de_passe": "faux"}


def test_quatre_echecs_puis_le_bon_mot_de_passe_connectent(base_simulee):
    client.cookies.clear()
    for _ in range(4):
        assert client.post("/connexion", data=FAUX).status_code == 401
    assert client.post("/connexion", data=BON, follow_redirects=False).status_code == 303
    # Le succès a remis le compteur à zéro : quatre nouveaux échecs ne bloquent pas.
    for _ in range(4):
        assert client.post("/connexion", data=FAUX).status_code == 401
    assert client.post("/connexion", data=BON, follow_redirects=False).status_code == 303


def test_cinq_echecs_bloquent_la_connexion_meme_avec_le_bon_mot_de_passe(base_simulee, horloge):
    client.cookies.clear()
    for _ in range(5):
        assert client.post("/connexion", data=FAUX).status_code == 401
    reponse = client.post("/connexion", data=BON, follow_redirects=False)
    assert reponse.status_code == 429
    assert reponse.headers["retry-after"] == "900"  # 15 minutes, en secondes
    assert "set-cookie" not in reponse.headers
    # Le message est annoncé par les lecteurs d'écran, et le formulaire reste là.
    message = "Trop d&#39;essais de connexion avec cet email. Réessayez dans 15 minutes."
    assert f'<p class="erreur" role="alert">{message}</p>' in reponse.text
    assert "Se connecter" in reponse.text


def test_la_connexion_revient_apres_quinze_minutes(base_simulee, horloge):
    client.cookies.clear()
    for _ in range(5):
        client.post("/connexion", data=FAUX)
    horloge.avancer(minutes=14, secondes=30)
    reponse = client.post("/connexion", data=BON, follow_redirects=False)
    assert reponse.status_code == 429
    assert "Réessayez dans 1 minute." in reponse.text  # sans « s » pour une minute
    horloge.avancer(secondes=30)
    assert client.post("/connexion", data=BON, follow_redirects=False).status_code == 303


def test_deux_emails_sont_bloques_independamment(base_simulee):
    client.cookies.clear()
    autre = {"email": "autre@exemple.fr", "mot_de_passe": "faux"}
    for _ in range(5):
        client.post("/connexion", data=autre)
    assert client.post("/connexion", data=autre).status_code == 429
    assert client.post("/connexion", data=BON, follow_redirects=False).status_code == 303


def test_le_blocage_ne_dit_pas_si_l_email_existe(base_simulee, horloge):
    inconnu = {"email": "inconnu@exemple.fr", "mot_de_passe": "faux"}
    for formulaire in (FAUX, inconnu):
        for _ in range(5):
            assert (
                "Email ou mot de passe incorrect."
                in client.post("/connexion", data=formulaire).text
            )
    reponse_connu = client.post("/connexion", data=FAUX)
    reponse_inconnu = client.post("/connexion", data=inconnu)
    assert reponse_connu.status_code == reponse_inconnu.status_code == 429
    assert reponse_connu.text == reponse_inconnu.text


def test_les_majuscules_de_l_email_ne_contournent_pas_le_blocage(base_simulee):
    for email in ("louis@exemple.fr", "Louis@exemple.fr", "LOUIS@EXEMPLE.FR", "louis@Exemple.fr"):
        client.post("/connexion", data={"email": email, "mot_de_passe": "faux"})
    client.post("/connexion", data=FAUX)
    assert client.post("/connexion", data=BON, follow_redirects=False).status_code == 429


def test_un_intrus_ne_bloque_pas_la_personne_qui_se_connecte_d_ailleurs(base_simulee, horloge):
    client.cookies.clear()
    for _ in range(5):
        assert intrus.post("/connexion", data=FAUX).status_code == 401
    assert intrus.post("/connexion", data=BON, follow_redirects=False).status_code == 429
    assert client.post("/connexion", data=BON, follow_redirects=False).status_code == 303


def test_la_connexion_de_la_personne_ne_remet_pas_le_compteur_de_l_intrus(base_simulee, horloge):
    client.cookies.clear()
    for _ in range(4):
        assert intrus.post("/connexion", data=FAUX).status_code == 401
    assert client.post("/connexion", data=BON, follow_redirects=False).status_code == 303
    assert intrus.post("/connexion", data=FAUX).status_code == 401  # son cinquième échec
    assert intrus.post("/connexion", data=BON, follow_redirects=False).status_code == 429


def test_l_essai_est_compte_avant_la_verification_par_bcrypt(base_simulee, monkeypatch):
    comptes_au_moment_de_verifier = []

    def verification_espionnee(mot_de_passe, empreinte):
        comptes_au_moment_de_verifier.append(sum(n for n, _ in blocage.essais.values()))
        return False

    monkeypatch.setattr(application, "mot_de_passe_correct", verification_espionnee)
    assert client.post("/connexion", data=FAUX).status_code == 401
    assert comptes_au_moment_de_verifier == [1]


def test_douze_essais_faux_en_meme_temps_ne_donnent_que_cinq_verifications(base_simulee):
    # bcrypt est lent : sans le comptage avant la vérification, les douze passeraient.
    with ThreadPoolExecutor(max_workers=12) as fils:
        codes = list(
            fils.map(lambda _: client.post("/connexion", data=FAUX).status_code, range(12))
        )
    assert codes.count(401) == 5
    assert codes.count(429) == 7


def test_une_base_en_panne_ne_compte_pas_comme_un_echec(monkeypatch):
    def panne(email):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(application, "trouver_un_compte", panne)
    en_panne = TestClient(application.app, raise_server_exceptions=False)
    for _ in range(6):
        assert en_panne.post("/connexion", data=BON).status_code == 503
    monkeypatch.setattr(application, "trouver_un_compte", lambda email: (1, EMPREINTE))
    assert client.post("/connexion", data=BON, follow_redirects=False).status_code == 303


def test_poser_une_question(base_simulee, monkeypatch):
    propositions = [
        {"perimetre": "Transports", "score": 0.7},
        {"perimetre": "Intérieur", "score": 0.2},
        {"perimetre": "Culture", "score": 0.1},
    ]
    monkeypatch.setattr(application, "proposer_des_ministeres", lambda titre, texte: propositions)
    connecter()
    reponse = client.post("/", data={"titre": "Fermeture de la gare"})
    assert reponse.status_code == 200
    assert "Transports" in reponse.text and "70 %" in reponse.text
    assert base_simulee == [("louis@exemple.fr", "Fermeture de la gare", propositions[0])]


# --- Le ministère que la personne retient ---

TROIS_PROPOSITIONS = [
    {"perimetre": "Transports", "score": 0.7},
    {"perimetre": "Intérieur", "score": 0.2},
    {"perimetre": "Culture", "score": 0.1},
]


@pytest.fixture
def choix_gardes(base_simulee, monkeypatch):
    """Imite la base : « Transports » était proposé en premier pour la question 7, et elle seule."""
    gardes = []

    def faux_enregistrement(identifiant, prediction, choix):
        if prediction != 7 or gardes:
            return None
        gardes.append((identifiant, prediction, choix))
        return "Transports"

    monkeypatch.setattr(application, "enregistrer_le_choix", faux_enregistrement)
    connecter()
    return gardes


def nombre_de_choix(place: str) -> float:
    return REGISTRY.get_sample_value("parlia_choix_total", {"place": place})


def test_la_page_propose_de_retenir_un_ministere_ou_aucun(base_simulee, monkeypatch):
    monkeypatch.setattr(application, "proposer_des_ministeres", lambda *a: TROIS_PROPOSITIONS)
    monkeypatch.setattr(application, "enregistrer_la_prediction", lambda *a: 7)
    connecter()
    page = client.post("/", data={"titre": "Fermeture de la gare"}).text
    assert '<input type="hidden" name="prediction" value="7">' in page
    for choix in ("Transports", "Intérieur", "Culture", "Aucun des trois"):
        assert f'name="choix" value="{choix}"' in page


def test_sans_question_gardee_la_page_ne_propose_pas_de_choix(base_simulee, monkeypatch):
    # Le compte vient d'être supprimé : rien n'a été gardé, il n'y a donc rien à choisir.
    monkeypatch.setattr(application, "proposer_des_ministeres", lambda *a: TROIS_PROPOSITIONS)
    monkeypatch.setattr(application, "enregistrer_la_prediction", lambda *a: None)
    connecter()
    page = client.post("/", data={"titre": "Fermeture de la gare"}).text
    assert "Transports" in page and 'name="choix"' not in page


@pytest.mark.parametrize(
    ("choix", "place"),
    [
        ("Transports", "premier"),
        ("Intérieur", "deuxième ou troisième"),
        ("Aucun des trois", "aucun des trois"),
    ],
)
def test_retenir_un_ministere_le_garde_et_le_compte(choix_gardes, choix, place):
    avant = nombre_de_choix(place)
    reponse = client.post("/choix", data={"prediction": 7, "choix": choix}, follow_redirects=False)
    assert reponse.status_code == 303
    assert reponse.headers["location"] == "/?choix=enregistre"
    assert choix_gardes == [(1, 7, choix)]
    assert nombre_de_choix(place) == avant + 1


def test_l_accueil_confirme_le_choix(base_simulee):
    connecter()
    assert "Votre choix est enregistré." in client.get("/?choix=enregistre").text
    assert "Votre choix est enregistré." not in client.get("/").text


def test_un_second_choix_est_refuse(choix_gardes):
    client.post("/choix", data={"prediction": 7, "choix": "Transports"})
    reponse = client.post("/choix", data={"prediction": 7, "choix": "Culture"})
    assert reponse.status_code == 409
    assert "déjà un choix" in reponse.text
    assert choix_gardes == [(1, 7, "Transports")]


def test_la_question_d_un_autre_compte_est_refusee(choix_gardes):
    reponse = client.post("/choix", data={"prediction": 8, "choix": "Transports"})
    assert reponse.status_code == 409
    assert choix_gardes == []


def test_un_ministere_hors_de_la_liste_est_refuse(choix_gardes):
    reponse = client.post("/choix", data={"prediction": 7, "choix": "Ministère inventé"})
    assert reponse.status_code == 400
    assert choix_gardes == []


def test_retenir_un_ministere_sans_connexion(choix_gardes):
    client.cookies.clear()
    reponse = client.post(
        "/choix", data={"prediction": 7, "choix": "Transports"}, follow_redirects=False
    )
    assert reponse.status_code == 303 and reponse.headers["location"] == "/connexion"
    assert choix_gardes == []


def test_un_choix_incomplet_est_refuse(choix_gardes):
    assert client.post("/choix", data={"prediction": 7}).status_code == 422
    assert client.post("/choix", data={"choix": "Transports"}).status_code == 422
    assert choix_gardes == []


def test_un_choix_quand_la_base_ne_repond_pas(base_simulee, monkeypatch):
    def panne(identifiant, prediction, choix):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(application, "enregistrer_le_choix", panne)
    connecter()
    assert client.post("/choix", data={"prediction": 7, "choix": "Transports"}).status_code == 503


def test_poser_une_question_avec_son_texte(base_simulee, monkeypatch):
    recus = []

    def fausse_api(titre, texte):
        recus.append((titre, texte))
        return [{"perimetre": "Transports", "score": 0.7}]

    monkeypatch.setattr(application, "proposer_des_ministeres", fausse_api)
    connecter()
    client.post("/", data={"titre": "Fermeture de la gare", "texte": "  La gare ferme.  "})
    assert recus == [("Fermeture de la gare", "La gare ferme.")]  # espaces enlevés
    # Seul le titre va dans l'historique, jamais le texte.
    proposition = {"perimetre": "Transports", "score": 0.7}
    assert base_simulee == [("louis@exemple.fr", "Fermeture de la gare", proposition)]


def test_un_retour_a_la_ligne_du_navigateur_compte_pour_un(base_simulee, monkeypatch):
    recus = []
    monkeypatch.setattr(
        application,
        "proposer_des_ministeres",
        lambda titre, texte: recus.append(texte) or [{"perimetre": "Culture", "score": 0.5}],
    )
    connecter()
    client.post("/", data={"titre": "Fermeture de la gare", "texte": "Ligne 1\r\nLigne 2"})
    assert recus == ["Ligne 1\nLigne 2"]


def test_poser_une_question_avec_un_texte_trop_long(base_simulee):
    connecter()
    reponse = client.post("/", data={"titre": "Fermeture de la gare", "texte": "x" * 10_001})
    assert reponse.status_code == 400
    assert "10 000 caractères au plus" in reponse.text
    assert base_simulee == []


def test_poser_une_question_trop_courte(base_simulee):
    connecter()
    reponse = client.post("/", data={"titre": "abc"})
    assert reponse.status_code == 400
    assert "entre 5 et 500 caractères" in reponse.text
    assert base_simulee == []


def test_poser_une_question_quand_l_api_ne_repond_pas(base_simulee, monkeypatch):
    def panne(titre, texte):
        raise requests.ConnectionError("API arrêtée")

    monkeypatch.setattr(application, "proposer_des_ministeres", panne)
    connecter()
    reponse = client.post("/", data={"titre": "Fermeture de la gare"})
    assert reponse.status_code == 503  # l'alerte ErreursServeur compte les 5xx
    assert "indisponible" in reponse.text
    assert base_simulee == []


def test_poser_une_question_sans_connexion():
    client.cookies.clear()
    reponse = client.post("/", data={"titre": "Fermeture de la gare"}, follow_redirects=False)
    assert reponse.status_code == 303


def test_deconnexion_efface_le_cookie():
    reponse = client.post("/deconnexion", follow_redirects=False)
    assert reponse.status_code == 303
    assert 'session=""' in reponse.headers["set-cookie"]


def test_un_jeton_des_api_ne_sert_pas_de_cookie():
    client.cookies.set("session", creer_jeton("louis@exemple.fr", audience="api"))
    assert client.get("/", follow_redirects=False).status_code == 303


def test_un_cookie_abime_renvoie_vers_la_connexion():
    client.cookies.set("session", "pas-un-jeton")
    assert client.get("/", follow_redirects=False).status_code == 303


def test_quand_l_api_du_modele_repond_503(base_simulee, monkeypatch):
    def indisponible(titre, texte):
        raise requests.HTTPError("503 Service Unavailable")

    monkeypatch.setattr(application, "proposer_des_ministeres", indisponible)
    connecter()
    assert "indisponible" in client.post("/", data={"titre": "Fermeture de la gare"}).text


def test_la_deconnexion_ne_se_fait_pas_par_un_simple_lien():
    assert client.get("/deconnexion").status_code == 405


def test_accueil_connecte_montre_l_historique_de_la_personne(base_simulee, monkeypatch):
    historique = [("Fermeture de la gare", "Transports", 0.7, "Intérieur", None)]
    lus = []

    def faux_historique(email):
        lus.append(email)
        return historique

    monkeypatch.setattr(application, "lire_l_historique", faux_historique)
    connecter()
    reponse = client.get("/")
    assert reponse.status_code == 200
    assert "Fermeture de la gare" in reponse.text and "70 %" in reponse.text
    assert "<td>Intérieur</td>" in reponse.text  # le ministère retenu
    assert lus == ["louis@exemple.fr"]  # l'email vient du cookie, pas d'un paramètre


def test_accueil_connecte_sans_historique(base_simulee):
    connecter()
    assert "Aucune question pour l'instant." in client.get("/").text


def test_accueil_sans_proposition_montre_trois_exemples(base_simulee):
    connecter()
    page = client.get("/").text
    for exemple in application.EXEMPLES:
        assert exemple in page
    assert "<meter" not in page  # aucune barre de score tant qu'il n'y a pas de proposition


def test_chaque_exemple_est_un_formulaire_qui_pose_la_question(base_simulee):
    connecter()
    page = client.get("/").text
    for exemple in application.EXEMPLES:
        # Le titre part par POST, dans le formulaire : il ne passe jamais dans l'adresse,
        # que le journal du serveur écrit.
        formulaire = (
            '<form method="post" action="/">\n'
            f'            <input type="hidden" name="titre" value="{exemple}">'
        )
        assert formulaire in page
    assert "?titre=" not in page


def test_chaque_exemple_est_un_titre_que_le_formulaire_accepte():
    for exemple in application.EXEMPLES:
        assert 5 <= len(exemple) <= 500


def test_l_historique_repose_une_question_par_un_formulaire(base_simulee, monkeypatch):
    # Un titre avec les caractères qui cassent du HTML : &, < et le guillemet, qui fermerait value="…".
    historique = [('Gare & <b>trains</b> "express"', "Transports", 0.7, None, None)]
    monkeypatch.setattr(application, "lire_l_historique", lambda email: historique)
    connecter()
    page = client.get("/").text
    titre_neutralise = "Gare &amp; &lt;b&gt;trains&lt;/b&gt; &#34;express&#34;"
    assert f'<input type="hidden" name="titre" value="{titre_neutralise}">' in page
    assert f'<button type="submit" class="comme-un-lien">{titre_neutralise}</button>' in page
    assert "<b>trains</b>" not in page  # le titre s'affiche comme du texte


def test_un_titre_dans_l_adresse_n_est_pas_lu(base_simulee):
    connecter()
    page = client.get("/", params={"titre": "Fermeture de la gare"}).text
    assert "Fermeture de la gare" not in page


def test_les_propositions_ont_une_barre_et_remplacent_les_exemples(base_simulee, monkeypatch):
    propositions = [{"perimetre": "Transports", "score": 0.7}]
    monkeypatch.setattr(application, "proposer_des_ministeres", lambda titre, texte: propositions)
    connecter()
    page = client.post("/", data={"titre": "Fermeture de la gare"}).text
    assert '<meter min="0" max="100" value="70"' in page
    assert "Pour essayer" not in page


def test_la_page_montre_les_mots_qui_ont_compte(base_simulee, monkeypatch):
    mots = [{"mot": "gare", "poids": 1.0}, {"mot": "la gare", "poids": 0.5}]
    propositions = [
        {"perimetre": "Transports", "score": 0.7, "mots": mots},
        {"perimetre": "Culture", "score": 0.1, "mots": []},
    ]
    monkeypatch.setattr(application, "proposer_des_ministeres", lambda titre, texte: propositions)
    connecter()
    page = client.post("/", data={"titre": "Fermeture de la gare"}).text
    # split puis join : les retours à la ligne du HTML deviennent des espaces, comme à l'écran.
    texte = " ".join(page.split())
    assert "Les mots qui ont le plus compté : gare (1,00), la gare (0,50)</p>" in texte
    assert page.count("Les mots qui ont le plus compté") == 1  # rien pour une liste vide


def test_une_saisie_refusee_garde_les_exemples(base_simulee):
    connecter()
    page = client.post("/", data={"titre": "abc"}).text
    assert "Pour essayer" in page and "<meter" not in page


def test_la_page_suit_l_ordre_saisie_resultat_historique(base_simulee, monkeypatch):
    # Sur un téléphone, les zones s'empilent dans l'ordre du HTML : le résultat doit suivre la saisie.
    propositions = [{"perimetre": "Transports", "score": 0.7}]
    monkeypatch.setattr(application, "proposer_des_ministeres", lambda titre, texte: propositions)
    connecter()
    page = client.post("/", data={"titre": "Fermeture de la gare"}).text
    assert page.index("zone-saisie") < page.index("zone-resultat") < page.index("zone-historique")


def test_le_menu_dit_la_page_ou_l_on_est(base_simulee):
    connecter()
    assert '<a href="/" aria-current="page">Adresser une question</a>' in client.get("/").text


def test_sante_de_l_application():
    assert client.get("/sante").json() == {"statut": "ok"}


def test_metrics_de_l_application():
    client.get("/sante")
    reponse = client.get("/metrics")
    assert reponse.status_code == 200
    assert 'handler="/sante"' in reponse.text  # l'appel à /sante est compté


@pytest.mark.parametrize("chemin", ["/connexion", "/static/style.css", "/page-inconnue"])
def test_les_reponses_portent_les_en_tetes_de_securite(chemin):
    en_tetes = client.get(chemin).headers
    assert "default-src 'self'" in en_tetes["content-security-policy"]
    assert "frame-ancestors 'none'" in en_tetes["content-security-policy"]
    assert en_tetes["x-content-type-options"] == "nosniff"
    assert en_tetes["referrer-policy"] == "same-origin"


def test_les_pages_n_ont_ni_script_ni_style_que_le_navigateur_bloquerait():
    # La consigne « default-src 'self' » bloque tout ce qui est écrit dans la page même.
    for page in (application.DOSSIER / "templates").glob("*.html"):
        contenu = page.read_text(encoding="utf-8")
        assert "<script" not in contenu, page.name
        assert "<style" not in contenu, page.name
        assert "style=" not in contenu, page.name


def test_l_application_n_a_pas_de_page_docs():
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
