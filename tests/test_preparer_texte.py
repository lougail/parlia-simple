"""Tests de la préparation du texte (bloc 2) : la formule d'ouverture doit partir.

Les noms des exemples sont inventés.
"""

from bloc2_modele.preparer_texte import preparer, retirer_la_formule


def test_retirer_la_formule_classique():
    texte = (
        "M. Jean Dupont attire l'attention de M. le ministre de l'intérieur "
        "sur la fermeture des brigades de gendarmerie."
    )
    assert retirer_la_formule(texte) == "la fermeture des brigades de gendarmerie."


def test_retirer_la_formule_avec_madame_et_un_titre_long():
    texte = (
        "Mme Jeanne Exemple-Essai appelle l'attention de Mme la ministre déléguée auprès "
        "du ministre de l'économie, chargée des PME, au sujet du prix de l'énergie."
    )
    assert retirer_la_formule(texte) == "du prix de l'énergie."


def test_retirer_la_formule_avec_si():
    texte = "M. Jean Exemple demande à M. le ministre d'État, ministre de l'intérieur, si la loi change."
    assert retirer_la_formule(texte) == "la loi change."


def test_retirer_la_formule_apres_une_phrase_d_introduction():
    texte = (
        "Sa question écrite du 4 août 2016 n'ayant pas obtenu de réponse, M. Jean Exemple "
        "attire l'attention de M. le ministre de la culture sur les musées."
    )
    assert retirer_la_formule(texte) == "les musées."


def test_le_ministre_ne_reste_pas_dans_le_texte():
    texte = "Mme Jeanne Exemple interroge Mme la ministre de la culture sur les bibliothèques."
    assert "culture" not in retirer_la_formule(texte)
    assert "Exemple" not in retirer_la_formule(texte)


def test_retirer_la_formule_avec_que():
    texte = (
        "M. Jean Exemple expose à M. le ministre de l'intérieur que les communes rurales "
        "manquent de gendarmes."
    )
    assert retirer_la_formule(texte) == "les communes rurales manquent de gendarmes."


def test_retirer_la_formule_avec_qu_apostrophe():
    for apostrophe in ["'", "’"]:
        texte = (
            f"Mme Jeanne Exemple rappelle à Mme la ministre de la culture qu{apostrophe}en vertu "
            "du code du patrimoine, les églises sont protégées."
        )
        assert retirer_la_formule(texte).startswith("en vertu du code du patrimoine")


def test_que_coupe_avant_un_sur_place_dans_le_sujet():
    # Le « que » de la formule passe avant le « sur » du sujet : le sujet reste entier.
    texte = (
        "M. Jean Exemple expose à M. le ministre du travail que le code du travail "
        "reste muet sur les astreintes."
    )
    assert retirer_la_formule(texte) == "le code du travail reste muet sur les astreintes."


def test_un_mot_qui_commence_par_que_n_ouvre_pas_le_sujet():
    texte = "M. Jean Exemple interroge M. le ministre quelles mesures sur les gares."
    assert retirer_la_formule(texte) == "les gares."


def test_un_texte_sans_formule_reste_entier():
    assert retirer_la_formule("Les maires des communes rurales s'inquiètent.") == (
        "Les maires des communes rurales s'inquiètent."
    )


def test_une_formule_sans_sujet_reconnu_laisse_le_texte_entier():
    texte = "M. Jean Dupont expose à M. le ministre de la justice le cas d'une commune."
    assert retirer_la_formule(texte) == texte


def test_le_m_point_d_un_sigle_n_est_pas_une_civilite():
    texte = "Les P.M.E. sont en difficulté, sur ce point les aides manquent."
    assert retirer_la_formule(texte) == texte


def test_retirer_la_formule_d_un_texte_vide_ou_absent():
    assert retirer_la_formule("") == ""
    assert retirer_la_formule(None) == ""
    assert retirer_la_formule("   ") == ""


def test_preparer_met_le_titre_puis_le_texte():
    texte = "M. Jean Dupont attire l'attention de M. le ministre des transports sur les trains."
    assert preparer("Fermeture de la gare", texte) == "Fermeture de la gare les trains."


def test_preparer_sans_texte_rend_le_titre_seul():
    assert preparer("Fermeture de la gare") == "Fermeture de la gare"
    assert preparer("Fermeture de la gare", None) == "Fermeture de la gare"
    assert preparer("Fermeture de la gare", "") == "Fermeture de la gare"


def test_alors_que_n_ouvre_pas_le_sujet():
    texte = (
        "M. Jean Exemple appelle l'attention de M. le ministre de l'éducation nationale "
        "à la situation des AESH, alors que la rentrée approche."
    )
    assert "situation des AESH" in retirer_la_formule(texte)


def test_ainsi_que_n_ouvre_pas_le_sujet():
    texte = (
        "Mme Jeanne Exemple attire l'attention de Mme la ministre du travail ainsi que "
        "de M. le ministre de l'intérieur sur les saisonniers."
    )
    assert retirer_la_formule(texte) == "les saisonniers."


def test_tandis_que_n_ouvre_pas_le_sujet():
    texte = (
        "M. Jean Exemple expose à M. le ministre des transports, tandis que les gares "
        "ferment, que les trains manquent."
    )
    assert retirer_la_formule(texte) == "les trains manquent."


def test_limite_connue_un_que_relatif_apres_un_nom_coupe_le_sujet():
    # Limite mesurée (docs/executions/2026-12-09-base-du-jour.md) : sans « sur »
    # avant lui, un « que » relatif coupe le sujet au mauvais endroit.
    texte = (
        "M. Jean Exemple interroge M. le ministre des armées le nombre de réservistes "
        "que compte la garde nationale."
    )
    assert retirer_la_formule(texte) == "compte la garde nationale."
