"""Tests du blocage des connexions : cinq échecs d'affilée, quinze minutes d'attente.

L'heure est une fausse horloge (tests/conftest.py) : aucun test n'attend.
Les adresses sont celles que les documentations réservent aux exemples.
"""

from concurrent.futures import ThreadPoolExecutor

from commun import blocage

ICI = "192.0.2.1"
AILLEURS = "192.0.2.2"


def essayer(identifiant: str, juste: bool = False, adresse: str = ICI) -> int:
    """Joue un essai entier, comme une route, et rend l'attente annoncée (0 : essai vérifié)."""
    attente = blocage.compter_un_essai(adresse, identifiant)
    if attente == 0 and juste:
        blocage.noter_un_succes(adresse, identifiant)
    elif attente == 0:
        blocage.noter_un_echec(adresse, identifiant)
    return attente


def echouer(identifiant: str, fois: int, adresse: str = ICI) -> None:
    for _ in range(fois):
        assert essayer(identifiant, adresse=adresse) == 0


def test_un_couple_jamais_vu_peut_essayer():
    assert essayer("louis@exemple.fr", juste=True) == 0


def test_quatre_echecs_puis_le_bon_mot_de_passe_passent(horloge):
    echouer("louis@exemple.fr", 4)
    assert essayer("louis@exemple.fr", juste=True) == 0


def test_cinq_echecs_bloquent_quinze_minutes_meme_le_bon_mot_de_passe(horloge):
    echouer("louis@exemple.fr", 5)
    assert essayer("louis@exemple.fr", juste=True) == 15 * 60


def test_un_succes_remet_le_compteur_a_zero(horloge):
    echouer("louis@exemple.fr", 4)
    assert essayer("louis@exemple.fr", juste=True) == 0
    echouer("louis@exemple.fr", 4)  # huit échecs en tout, mais jamais cinq d'affilée
    assert essayer("louis@exemple.fr", juste=True) == 0


def test_un_succes_sans_essai_avant_ne_plante_pas():
    blocage.noter_un_succes(ICI, "louis@exemple.fr")
    blocage.noter_un_echec(ICI, "louis@exemple.fr")
    assert blocage.essais == {}


def test_le_blocage_finit_apres_quinze_minutes(horloge):
    echouer("louis@exemple.fr", 5)
    horloge.avancer(minutes=14, secondes=59)
    assert essayer("louis@exemple.fr", juste=True) == 1
    horloge.avancer(secondes=1)
    assert essayer("louis@exemple.fr", juste=True) == 0


def test_apres_le_blocage_le_compteur_repart_de_zero(horloge):
    echouer("louis@exemple.fr", 5)
    horloge.avancer(minutes=15)
    echouer("louis@exemple.fr", 4)
    assert essayer("louis@exemple.fr", juste=True) == 0


def test_un_essai_pendant_le_blocage_ne_le_rallonge_pas(horloge):
    echouer("louis@exemple.fr", 5)
    horloge.avancer(minutes=10)
    assert essayer("louis@exemple.fr") == 5 * 60  # un mot de passe faux
    assert essayer("louis@exemple.fr", juste=True) == 5 * 60  # puis le bon
    horloge.avancer(minutes=5)
    assert essayer("louis@exemple.fr", juste=True) == 0


def test_deux_identifiants_sont_independants(horloge):
    echouer("louis@exemple.fr", 5)
    assert essayer("louis@exemple.fr", juste=True) > 0
    assert essayer("autre@exemple.fr", juste=True) == 0


def test_un_intrus_ne_bloque_que_sa_propre_adresse(horloge):
    echouer("louis@exemple.fr", 5, adresse=AILLEURS)
    assert essayer("louis@exemple.fr", juste=True, adresse=AILLEURS) > 0
    assert essayer("louis@exemple.fr", juste=True, adresse=ICI) == 0


def test_le_succes_d_une_autre_adresse_ne_remet_pas_le_compteur_de_l_intrus(horloge):
    echouer("louis@exemple.fr", 4, adresse=AILLEURS)
    assert essayer("louis@exemple.fr", juste=True, adresse=ICI) == 0  # la vraie personne
    echouer("louis@exemple.fr", 1, adresse=AILLEURS)  # le cinquième échec de l'intrus
    assert essayer("louis@exemple.fr", juste=True, adresse=AILLEURS) == 15 * 60


def test_l_essai_est_compte_avant_la_verification(horloge):
    # Cinq essais dont la vérification n'est pas finie : le sixième est déjà refusé.
    for _ in range(5):
        assert blocage.compter_un_essai(ICI, "louis@exemple.fr") == 0
    assert blocage.compter_un_essai(ICI, "louis@exemple.fr") == 15 * 60


def test_des_essais_lances_en_meme_temps_ne_passent_pas_a_plus_de_cinq():
    with ThreadPoolExecutor(max_workers=50) as fils:
        attentes = list(
            fils.map(lambda _: blocage.compter_un_essai(ICI, "louis@exemple.fr"), range(200))
        )
    assert attentes.count(0) == 5


def test_des_echecs_espaces_de_quinze_minutes_ne_s_additionnent_pas(horloge):
    echouer("louis@exemple.fr", 4)
    horloge.avancer(minutes=15)
    echouer("louis@exemple.fr", 1)
    assert essayer("louis@exemple.fr", juste=True) == 0


def test_les_essais_de_plus_de_quinze_minutes_quittent_la_memoire(horloge):
    for numero in range(100):
        echouer(f"inconnu-{numero}@exemple.fr", 1)
    assert len(blocage.essais) == 100
    horloge.avancer(minutes=15)
    echouer("louis@exemple.fr", 1)
    assert len(blocage.essais) == 1


def test_la_memoire_ne_garde_ni_l_adresse_ni_l_identifiant(horloge):
    echouer("louis@exemple.fr", 1)
    echouer("x" * 100_000, 1)  # un identifiant géant ne prend pas plus de place
    assert all(len(cle) == 64 for cle in blocage.essais)
    assert "louis@exemple.fr" not in str(blocage.essais)
    assert ICI not in str(blocage.essais)


def test_une_memoire_pleine_oublie_le_plus_ancien_essai_non_bloque(horloge, monkeypatch):
    monkeypatch.setattr(blocage, "COUPLES_AU_PLUS", 3)
    echouer("intrus@exemple.fr", 5)  # un couple bloqué, le plus ancien de tous
    horloge.avancer(minutes=1)
    echouer("a@exemple.fr", 1)
    horloge.avancer(minutes=1)
    echouer("b@exemple.fr", 1)
    assert essayer("nouveau@exemple.fr") == 0  # le nouveau couple entre (un mot de passe faux)
    assert len(blocage.essais) == 3
    assert blocage.empreinte(ICI, "a@exemple.fr") not in blocage.essais  # le plus ancien non bloqué
    assert blocage.empreinte(ICI, "b@exemple.fr") in blocage.essais
    assert essayer("intrus@exemple.fr", juste=True) == 13 * 60  # toujours bloqué


def test_une_memoire_pleine_de_blocages_refuse_un_nouveau_couple(horloge, monkeypatch):
    monkeypatch.setattr(blocage, "COUPLES_AU_PLUS", 2)
    echouer("a@exemple.fr", 5)
    horloge.avancer(minutes=5)
    echouer("b@exemple.fr", 5)
    # Le nouveau couple attend la fin du plus ancien blocage, dans 10 minutes.
    assert essayer("nouveau@exemple.fr", juste=True) == 10 * 60
    assert len(blocage.essais) == 2
    horloge.avancer(minutes=10)
    assert essayer("nouveau@exemple.fr", juste=True) == 0


def test_une_memoire_pleine_d_entrees_expirees_accepte_un_nouveau_couple(horloge, monkeypatch):
    monkeypatch.setattr(blocage, "COUPLES_AU_PLUS", 3)
    for identifiant in ("a@exemple.fr", "b@exemple.fr", "c@exemple.fr"):
        echouer(identifiant, 1)
    horloge.avancer(minutes=15)
    assert essayer("nouveau@exemple.fr", juste=True) == 0


def test_une_memoire_pleine_est_journalisee_sans_l_identifiant(horloge, monkeypatch, caplog):
    monkeypatch.setattr(blocage, "COUPLES_AU_PLUS", 1)
    echouer("a@exemple.fr", 5)
    with caplog.at_level("WARNING", logger="blocage"):
        assert essayer("nouveau@exemple.fr") > 0
    assert "la mémoire du blocage est pleine" in caplog.text
    assert "nouveau@exemple.fr" not in caplog.text


def test_une_memoire_pleine_garde_le_compteur_d_un_couple_deja_suivi(horloge, monkeypatch):
    monkeypatch.setattr(blocage, "COUPLES_AU_PLUS", 3)
    for identifiant in ("a@exemple.fr", "b@exemple.fr", "c@exemple.fr"):
        echouer(identifiant, 1)
    echouer("a@exemple.fr", 4)  # déjà suivi : personne ne laisse sa place
    assert len(blocage.essais) == 3
    assert essayer("a@exemple.fr", juste=True) == 15 * 60


def test_un_identifiant_vide_se_compte_comme_un_autre(horloge):
    echouer("", 5)
    assert essayer("", juste=True) == 15 * 60


def test_le_blocage_est_journalise_une_fois_sans_l_adresse_ni_l_identifiant(horloge, caplog):
    with caplog.at_level("WARNING", logger="blocage"):
        echouer("louis@exemple.fr", 4)
        assert "Identifiant bloqué" not in caplog.text
        echouer("louis@exemple.fr", 1)
        essayer("louis@exemple.fr")  # refusé : pas de seconde ligne
    assert caplog.text.count("Identifiant bloqué pour 15 minutes après 5 échecs d'affilée") == 1
    assert "louis@exemple.fr" not in caplog.text
    assert ICI not in caplog.text
    assert blocage.empreinte(ICI, "louis@exemple.fr") not in caplog.text


def test_l_heure_par_defaut_est_celle_de_l_ordinateur():
    assert blocage.maintenant().tzinfo is not None  # une heure avec son fuseau (UTC)
    echouer("louis@exemple.fr", 5)
    assert 0 < essayer("louis@exemple.fr", juste=True) <= 15 * 60
