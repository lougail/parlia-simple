"""Tests du blocage des connexions : cinq échecs d'affilée, quinze minutes d'attente.

L'heure est une fausse horloge (tests/conftest.py) : aucun test n'attend.
"""

from commun import blocage


def echouer(identifiant: str, fois: int) -> None:
    for _ in range(fois):
        blocage.noter_un_echec(identifiant)


def test_un_identifiant_jamais_vu_peut_essayer():
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 0


def test_quatre_echecs_ne_bloquent_pas(horloge):
    echouer("louis@exemple.fr", 4)
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 0


def test_cinq_echecs_bloquent_quinze_minutes(horloge):
    echouer("louis@exemple.fr", 5)
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 15 * 60


def test_un_succes_remet_le_compteur_a_zero(horloge):
    echouer("louis@exemple.fr", 4)
    blocage.noter_un_succes("louis@exemple.fr")
    echouer("louis@exemple.fr", 4)  # huit échecs en tout, mais jamais cinq d'affilée
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 0


def test_un_succes_sans_echec_avant_ne_plante_pas():
    blocage.noter_un_succes("louis@exemple.fr")
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 0


def test_le_blocage_finit_apres_quinze_minutes(horloge):
    echouer("louis@exemple.fr", 5)
    horloge.avancer(minutes=14, secondes=59)
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 1
    horloge.avancer(secondes=1)
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 0


def test_apres_le_blocage_le_compteur_repart_de_zero(horloge):
    echouer("louis@exemple.fr", 5)
    horloge.avancer(minutes=15)
    echouer("louis@exemple.fr", 4)
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 0
    echouer("louis@exemple.fr", 1)
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 15 * 60


def test_deux_identifiants_sont_independants(horloge):
    echouer("louis@exemple.fr", 5)
    assert blocage.secondes_a_attendre("louis@exemple.fr") > 0
    assert blocage.secondes_a_attendre("autre@exemple.fr") == 0


def test_des_echecs_espaces_de_quinze_minutes_ne_s_additionnent_pas(horloge):
    echouer("louis@exemple.fr", 4)
    horloge.avancer(minutes=15)
    echouer("louis@exemple.fr", 1)
    assert blocage.secondes_a_attendre("louis@exemple.fr") == 0


def test_les_echecs_de_plus_de_quinze_minutes_quittent_la_memoire(horloge):
    for numero in range(100):
        blocage.noter_un_echec(f"inconnu-{numero}@exemple.fr")
    assert len(blocage.echecs) == 100
    horloge.avancer(minutes=15)
    blocage.noter_un_echec("louis@exemple.fr")
    assert len(blocage.echecs) == 1


def test_la_memoire_garde_une_empreinte_pas_l_identifiant(horloge):
    echouer("louis@exemple.fr", 1)
    echouer("x" * 100_000, 1)  # un identifiant géant ne prend pas plus de place
    assert all(len(cle) == 64 for cle in blocage.echecs)
    assert "louis@exemple.fr" not in str(blocage.echecs)


def test_un_identifiant_vide_se_compte_comme_un_autre(horloge):
    echouer("", 5)
    assert blocage.secondes_a_attendre("") == 15 * 60


def test_le_blocage_est_journalise_une_fois_sans_l_identifiant(horloge, caplog):
    with caplog.at_level("WARNING", logger="blocage"):
        echouer("louis@exemple.fr", 4)
        assert "Identifiant bloqué" not in caplog.text
        echouer("louis@exemple.fr", 1)
    assert caplog.text.count("Identifiant bloqué pour 15 minutes après 5 échecs d'affilée") == 1
    assert "louis@exemple.fr" not in caplog.text
    assert blocage.empreinte("louis@exemple.fr") not in caplog.text


def test_l_heure_par_defaut_est_celle_de_l_ordinateur():
    assert blocage.maintenant().tzinfo is not None  # une heure avec son fuseau (UTC)
    echouer("louis@exemple.fr", 5)
    assert 0 < blocage.secondes_a_attendre("louis@exemple.fr") <= 15 * 60
