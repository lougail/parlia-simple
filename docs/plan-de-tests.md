# Le plan de tests de ParlIA

Cette page liste les tests du projet. Pour chaque fichier de tests, elle dit
ce qu'il vise, ce qu'il couvre et comment il s'y prend. Elle dit ensuite
comment installer l'environnement de test, lancer les tests, calculer la
couverture, et lire le résultat d'un passage.

Le dernier passage complet date du 26 décembre 2026 : 648 tests réussis,
aucun échec, 99 % du code couvert
(`docs/executions/2026-12-26-surveillance-du-modele.md`, partie 5). Sans base, 604 tests réussissent et les 44 tests d'intégration sont écartés.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Test | Un petit programme qui lance le code et vérifie ce qu'il rend |
| pytest | L'outil qui trouve et lance les tests |
| Couverture | La part des lignes du code qu'au moins un test fait tourner |
| Fixture | Une préparation que pytest donne à un test, par exemple un faux objet ou une fausse horloge |
| `monkeypatch` | La fixture de pytest qui remplace une fonction le temps d'un test |
| Marque | Une étiquette posée sur un test, qui permet de le lancer ou de le sauter à part |
| Cas limite | Une entrée extrême : vide, absente, trop longue, ou un service en panne |
| API (Application Programming Interface) | Une interface que d'autres programmes appellent |
| HTTP | Le protocole du web |
| Route | Une adresse d'un service, avec son verbe, par exemple `GET /questions` |
| Jeton JWT (JSON Web Token) | Un jeton signé qui prouve qu'on s'est identifié |
| Code de réponse | Le nombre que rend un service : 200 tout va bien, 303 aller à une autre page, 400 demande refusée, 401 non authentifié, 403 interdit à ce compte, 404 introuvable, 422 entrée invalide, 429 trop d'essais ou trop de questions, 503 service indisponible |
| Couple | L'adresse de l'appelant et l'identifiant essayé, pris ensemble par le blocage des connexions |
| Fausse horloge | Une heure que le test avance à la main, pour ne pas attendre 15 minutes ou une heure pour de vrai |
| Chaîne GitHub | Les contrôles que GitHub lance seul à chaque pull request (`docs/ci-cd.md`) |

## Les trois stratégies

Un test peut s'y prendre de trois façons.

| Stratégie | Ce que c'est | Pourquoi |
|---|---|---|
| Unitaire | Une fonction seule, avec des données inventées dans le test | Rapide, et vise un cas précis |
| Simulé | Le code tourne en entier, mais la base, le réseau ou l'API du modèle sont remplacés par de faux objets (`monkeypatch`) | On teste une route ou un script sans Internet ni base, et on provoque les pannes à volonté |
| Intégration | Le code parle à une vraie base PostgreSQL | Les requêtes SQL, les contraintes et la cascade ne se vérifient que sur une vraie base |

Les routes des API et de l'application se testent avec `TestClient` de
FastAPI. Il envoie de vraies requêtes HTTP à l'application, sans ouvrir de
port.

Les tests d'intégration portent la marque `integration`. Ils ne tournent que
si `DATABASE_URL` est donnée. Sans elle, pytest les saute.

## Les fichiers de tests

| Fichier | Ce qu'il vise | Périmètre | Stratégie | Tests |
|---|---|---|---|---:|
| `tests/test_administration.py` | Les rôles et la page d'administration | Les quatre routes de l'administration : non connecté (303), utilisateur (403), administrateur (200) ; créer, changer le rôle, supprimer, avec leurs refus (400, 404, 422) ; le rôle lu à chaque requête ; le lien du menu ; la base en panne (503) ; les règles de `comptes.py` vérifiées avant d'ouvrir la base ; la commande avec et sans `--admin` | Simulé : la base est remplacée | 48 |
| `tests/test_api_donnees.py` | L'API de données | Ses routes : `/sante`, `/questions` (avec `limite` et `decalage`), `/questions/{reference}` (avec et sans texte), `/metrics` ; 401, 404, 422 | Simulé : la lecture en base est remplacée | 17 |
| `tests/test_application.py` | L'application web et les comptes | Connexion, blocage après cinq échecs, cookie, déconnexion, accueil, question posée, mots qui ont compté et leur poids, ministère retenu, historique, erreurs ; hachage bcrypt ; en-têtes de sécurité | Simulé : la base et l'API du modèle sont remplacées | 62 |
| `tests/test_base.py` | Le SQL sur une vraie base | Collecte puis relecture par l'API, rattachement des ministères, troisième source, comptes et historique, ministère retenu, réponses lues pour la comparaison du modèle, tri RGPD, caractère nul refusé (400) | Intégration | 21 |
| `tests/test_blocage.py` | Le blocage des connexions | Le compteur d'essais par adresse et par identifiant : le seuil de cinq, les 15 minutes, la remise à zéro, les essais en même temps, la mémoire, le journal | Unitaire, avec une fausse horloge | 24 |
| `tests/test_base_de_donnees.py` | La connexion à la base | L'adresse lue dans l'environnement, le délai de 3 secondes | Unitaire | 2 |
| `tests/test_chaine_du_modele.py` | Les deux gardes de la chaîne du modèle | Le contrôle des données avant l'entraînement, la validation du score après, la comparaison avec l'ancien modèle, le jour de l'entraînement | Unitaire et simulé | 25 |
| `tests/test_client_api_modele.py` | L'appel de l'application à l'API du modèle | `POST /token` puis `POST /predire`, avec le jeton ; réseau en panne ; mauvais mot de passe ; vingt jetons de suite pendant qu'un intrus se bloque ; le client face à la vraie API et à un petit modèle, avec et sans texte, puis avec un mauvais mot de passe | Simulé pour les quatre premiers ; les suivants appellent la vraie API, sans réseau | 8 |
| `tests/test_collecte.py` | La collecte du fichier CSV | L'API de data.gouv.fr, le téléchargement, le nettoyage (dont les questions de rappel écartées), les périmètres | Simulé : le réseau est remplacé | 13 |
| `tests/test_collecte_base_senat.py` | La troisième source | La requête (sans l'auteur), la lecture par lots, la lecture seule, les erreurs | Simulé : les connexions sont remplacées | 14 |
| `tests/test_comptes_base.py` | Les rôles et l'inscription sur une vraie base | La colonne `role` ajoutée sans rien effacer, le schéma rejoué, le `CHECK`, l'email en double, le changement de rôle, la suppression avec l'historique, le dernier administrateur, deux changements au même instant, le journal sans email ; l'inscription qui crée un `utilisateur` malgré un champ `role` forgé, puis la connexion, le 403 de l'administration et la seconde inscription refusée | Intégration | 15 |
| `tests/test_inscription.py` | La page « Créer un compte » | Le formulaire (labels, `autocomplete`, aides, aucun champ de rôle, les liens), la phrase sur les données gardées ; la création d'un `utilisateur`, même avec un champ `role` forgé ; les refus (formulaire vide ou incomplet, mots de passe différents, trop court, trop long, email invalide, caractère nul, email déjà pris avec un message général) en 400, l'email gardé, jamais le mot de passe ; la personne déjà connectée ; la base en panne (503) ; le journal sans email ; le frein de cinq envois (429), à part du compteur de la connexion | Simulé : la base est remplacée | 30 |
| `tests/test_mettre_a_jour_base_senat.py` | La mise à jour de la base du Sénat | Téléchargement (réseau en panne, 404), archive sans `questions.sql`, abîmée ou tronquée, restauration ratée, table vide ou absente, ordre des étapes, effacement de la copie et des fichiers même en cas d'erreur, base du projet refusée comme copie, code de sortie 1 | Simulé : le réseau, `docker compose` et les connexions sont remplacés | 34 |
| `tests/test_journaux.py` | Les journaux des trois services | Ce qu'ils écrivent, et jamais un titre, un email ou un nom essayé ; les connexions refusées et les blocages ; une valeur refusée par la base (400) | Simulé | 10 |
| `tests/test_modele.py` | Le modèle et son API | Entraînement, scores, `/predire`, les mots qui ont compté et leur poids, `/token` et son blocage, `/sante`, `/metrics` et la dernière comparaison | Unitaire, sur un petit modèle entraîné dans le test | 30 |
| `tests/test_comparer_aux_reponses.py` | La comparaison du modèle aux réponses arrivées depuis | Le compte en premier et dans les trois, la semaine laissée après l'entraînement, les questions réadressées, aucune réponse nouvelle, le fichier du résultat, modèle, scores ou jour d'entraînement absent | Unitaire et simulé : la base est remplacée | 9 |
| `tests/test_openapi.py` | Les schémas OpenAPI de `docs/openapi/` | Égaux à ce que le code produit, pour les trois services | Unitaire | 3 |
| `tests/test_preparer_texte.py` | La préparation du texte | Le retrait de la formule d'ouverture | Unitaire | 19 |
| `tests/test_remaniement.py` | L'incident du remaniement | Un ministère inconnu signalé, la mesure pour Prometheus, l'alerte | Simulé | 8 |
| `tests/test_embeddings.py` | Les vecteurs du service d'IA | La demande de vecteurs à Mistral, ses erreurs, et la commande qui calcule les vecteurs manquants par lots | Simulé : `requests.post` et la base sont remplacés, la clé est une valeur d'essai | 25 |
| `tests/test_repondre.py` | La fonction `repondre()`, appelée par la page et par la commande | La recherche des questions proches, le seuil, la réponse « je ne sais pas », le message envoyé, les sources citées et l'adresse de leur page, les erreurs | Simulé : la recherche en base et `requests.post` sont remplacés | 47 |
| `tests/test_reponses.py` | La page « Interroger les réponses » | Non connecté en GET et en POST (303), les deux rôles, la page vide et ses exemples, la réponse et ses sources (avec et sans dates), le lien de chaque source (adresse connue de la base, déduite de la référence, ou impossible à déduire), « je ne sais pas », les longueurs refusées (400), le service d'IA en panne, sans clé ou sans vecteurs (503), la base en panne, la limite de 20 questions par heure et par compte (429), le HTML échappé, le journal sans la question ni la réponse | Simulé : la base et `repondre()` sont remplacées, avec une fausse horloge | 39 |
| `tests/test_repondre_base.py` | Les vecteurs et la recherche sur une vraie base | Un vecteur rangé une seule fois par question, recalculé quand le modèle change, la recherche de la question de même sens, un vecteur abîmé ignoré | Intégration : les vecteurs sont inventés, la base est vraie | 5 |
| `tests/test_planification.py` | La collecte du vendredi | L'ordre des étapes, l'arrêt et la notification en cas d'échec, le jour et l'heure | Simulé : docker, uv et les commandes du Mac sont remplacés | 5 |
| `tests/test_securite.py` | Les jetons JWT | Création, lecture, refus (expiré, abîmé, autre secret, autre audience, champ manquant), `/token` et son blocage après cinq échecs | Unitaire et simulé | 23 |
| `tests/test_service_ia.py` | Le service d'IA : sa configuration et son client | Les réglages, le message envoyé, la réponse lue, les erreurs du service | Simulé : `requests.post` est remplacé, la clé est une valeur d'essai | 57 |
| `tests/test_service_ia_acces.py` | La vérification de l'accès au service d'IA | La clé, la liste des modèles, les refus | Simulé : `requests.get` est remplacé | 16 |
| `tests/test_service_ia_base.py` | Le service d'IA sur une vraie base | Étiqueter, puis valider | Intégration : le service est simulé, la base est vraie | 3 |
| `tests/test_service_ia_etiquetage.py` | L'étiquetage et la validation | Les propositions rangées, validées ou refusées | Simulé : la base et le service sont remplacés | 10 |
| `tests/test_service_ia_mesure.py` | La mesure du service d'IA | La mesure de bout en bout, contre une API simulée | Simulé : la base est remplacée par de petites tables inventées | 13 |
| `tests/test_tri_des_donnees.py` | Le tri RGPD | Les requêtes, les arguments, le journal sans email, la base en panne | Simulé : la connexion est remplacée | 13 |

`tests/conftest.py` prépare chaque test. Il lui donne un secret et un compte
de service d'essai. Il donne aussi 36 petits exemples inventés, pour entraîner
un modèle en une seconde. Il vide le compteur d'échecs de connexion avant
chaque test. Il prête enfin une fausse horloge (`horloge`), qu'un test avance
à la main.

## Les tests du modèle, cas par cas

Le modèle est une chaîne de deux pièces. D'abord la préparation du texte, puis
TF-IDF et une régression logistique. Ses tests visent chaque partie.

### La préparation du texte, `tests/test_preparer_texte.py`

**Partie visée.** `bloc2_modele/preparer_texte.py`.

**Stratégie.** Unitaire, sur des textes inventés.

| Cas | Ce qu'il vérifie |
|---|---|
| `test_retirer_la_formule_classique` | « M. X attire l'attention de M. le ministre de… sur » part |
| `test_retirer_la_formule_avec_madame_et_un_titre_long` | La même chose avec « Mme » et un long titre de ministre |
| `test_retirer_la_formule_avec_si` | La formule qui finit par « si » |
| `test_retirer_la_formule_apres_une_phrase_d_introduction` | Une phrase avant la formule |
| `test_le_ministre_ne_reste_pas_dans_le_texte` | Le ministre choisi au dépôt ne reste pas |
| `test_un_texte_sans_formule_reste_entier` | Rien n'est coupé sans formule |
| `test_une_formule_sans_sujet_reconnu_laisse_le_texte_entier` | Dans le doute, on garde tout |
| `test_le_m_point_d_un_sigle_n_est_pas_une_civilite` | « M. » à l'intérieur d'un sigle n'est pas un auteur |
| `test_retirer_la_formule_d_un_texte_vide_ou_absent` | Cas limites : texte vide et `None` |
| `test_preparer_met_le_titre_puis_le_texte` | Le document donné au modèle : titre, puis texte |
| `test_preparer_sans_texte_rend_le_titre_seul` | Sans texte, le titre seul |

### L'entraînement et l'API du modèle, `tests/test_modele.py`

**Partie visée.** `bloc2_modele/entrainer.py` et `bloc2_modele/api_modele.py`,
l'API que l'application appelle.

**Stratégie.** Un petit modèle est entraîné dans le test sur 36 titres
inventés, puis prêté à l'API. Les tests vérifient le comportement, pas le
score réel. Le score réel se mesure à part, sur les vraies données
(`docs/executions/2026-12-09-base-du-jour.md`).

| Cas | Partie visée | Ce qu'il vérifie |
|---|---|---|
| `test_garder_les_perimetres_frequents` | Données d'entraînement | Un périmètre trop rare est écarté |
| `test_entrainer_et_evaluer_rend_des_scores_entre_0_et_1` | Évaluation | Les scores sont entre 0 et 1 ; 80/20 couvre tous les exemples |
| `test_lire_les_exemples_prepare_le_titre_et_le_texte` | Lecture en base | Le texte est préparé comme à la prédiction |
| `test_entrainer_sur_une_base_vide_s_arrete_avec_un_message` | Cas limite | Base vide : arrêt avec un message clair |
| `test_predire_rend_trois_propositions_triees` | Prédiction | Trois propositions, la bonne en premier, scores décroissants |
| `test_predire_avec_le_texte` | Prédiction | Le texte change la proposition |
| `test_predire_avec_un_texte_vide_ou_absent` | Cas limite | Texte vide ou `None` : le titre seul |
| `test_mots_qui_ont_compte_du_plus_au_moins_influent` | Mots qui ont compté | Trois mots et leur poids arrondi, dans l'ordre d'un calcul refait à part |
| `test_mots_qui_ont_compte_ecarte_un_mot_qui_fait_baisser` | Mots qui ont compté | Un mot au produit négatif n'est pas rendu |
| `test_mots_qui_ont_compte_cache_un_mot_sous_le_poids_minimal` | Cas limite | Un mot à 0,099 est caché et la liste est vide ; un mot à 0,101 est gardé ; 0,126 est arrondi à 0,13 |
| `test_mots_qui_ont_compte_sans_aucun_mot_connu` | Cas limite | Mots inconnus du modèle, ou document vide : liste vide |
| `test_predire_rend_les_mots_avec_ou_sans_texte` | Mots qui ont compté | Titre seul, texte vide ou `None`, puis un texte qui apporte ses mots |
| `test_predire_rend_trois_mots_au_plus_pour_chaque_proposition` | Mots qui ont compté | Chacune des trois propositions rend trois mots au plus, du plus lourd au plus léger, jamais sous 0,10 |
| `test_predire_sans_aucun_mot_connu_rend_des_listes_vides` | Cas limite | L'API répond 200, avec trois listes vides |
| `test_predire_sans_jeton_renvoie_401` | Accès | Sans jeton, 401 |
| `test_predire_sans_modele_renvoie_503` | Panne | Sans modèle, 503 |
| `test_predire_un_titre_trop_court_renvoie_422` | Entrée | Moins de 5 caractères : 422 |
| `test_predire_un_titre_trop_long_renvoie_422` | Entrée | Plus de 500 caractères : 422 |
| `test_predire_sans_titre_renvoie_422` | Entrée | Titre absent : 422 |
| `test_predire_un_texte_trop_long_renvoie_422` | Entrée | Plus de 10 000 caractères : 422 |
| `test_predire_compte_dans_metrics` | Surveillance | La prédiction compte dans `/metrics` |
| `test_metrics_publie_la_derniere_comparaison` | Surveillance | Les nombres de `comparaison.json` et sa date sont dans `/metrics` |
| `test_sans_comparaison_lisible_la_mesure_est_inconnue`, `test_sans_comparaison_la_date_est_inconnue` | Cas limite | Fichier absent, vide ou incomplet : la mesure vaut NaN, et `/metrics` répond |
| `test_sante_dit_si_le_modele_est_charge` | Surveillance | `/sante` dit si le modèle est chargé |
| `test_token_de_l_api_du_modele` | Accès | `/token` rend un jeton, ou 401 |

### La comparaison aux réponses, `tests/test_comparer_aux_reponses.py`

**Partie visée.** `bloc2_modele/comparer_aux_reponses.py`, lancé chaque
vendredi après la collecte.

**Stratégie.** Unitaire et simulé : un faux modèle ou un petit modèle entraîné
dans le test, et une fausse base. Un test de plus, dans `tests/test_base.py`,
lance la requête sur une vraie base.

| Cas | Ce qu'il vérifie |
|---|---|
| `test_compter_les_bonnes_propositions` | Un ministère premier, troisième, quatrième, puis inconnu du modèle : un seul en premier, deux dans les trois |
| `test_lire_les_reponses_laisse_passer_une_semaine` | La requête reçoit le jour de l'entraînement plus sept jours, et le texte perd sa formule |
| `test_main_ecrit_le_total_puis_les_questions_readressees` | Deux lignes de résultat, et le fichier `comparaison.json` ; un dépôt inconnu ne compte pas comme réadressé |
| `test_main_lit_le_jour_d_entrainement_dans_les_scores` | Le jour vient de `scores.json` |
| `test_main_sans_question_readressee_n_ecrit_que_le_total` | Aucune question réadressée : une seule ligne |
| `test_main_sans_reponse_nouvelle_efface_l_ancien_resultat` | Cas limite : aucune réponse nouvelle, le résultat de l'ancien modèle est remis à zéro |
| `test_main_sans_modele_ou_sans_scores_previent` | Cas limite : un des deux fichiers absent, un avertissement, et la collecte continue |
| `test_main_sans_date_d_entrainement_previent` | Cas limite : `scores.json` sans le jour de l'entraînement, un avertissement |
| `test_la_comparaison_ne_lit_que_les_reponses_d_apres_l_entrainement` (`test_base.py`) | Une réponse parue huit jours après est lue, une réponse parue sept jours après est écartée |

### Les gardes de la chaîne du modèle, `tests/test_chaine_du_modele.py`

**Partie visée.** `bloc2_modele/verifier_les_donnees.py`, avant
l'entraînement, `bloc2_modele/valider_le_modele.py`, après, et la comparaison
avec l'ancien modèle dans `bloc2_modele/entrainer.py`.

**Stratégie.** Unitaire, sur des mesures et des scores inventés. La base est
simulée.

| Cas | Ce qu'il vérifie |
|---|---|
| `test_des_donnees_valides_ne_donnent_aucun_probleme` | De bonnes données passent |
| `test_trop_peu_d_exemples`, `test_une_base_vide` | Moins de 30 000 exemples, ou aucun : refusé |
| `test_un_titre_vide` | Un titre vide est signalé |
| `test_un_ministere_sans_perimetre_est_nomme` | Le ministère est nommé dans le message |
| `test_trop_peu_de_perimetres_ont_assez_d_exemples` | Un des 24 périmètres a trop peu d'exemples : refusé |
| `test_main_s_arrete_quand_les_donnees_sont_mauvaises`, `test_main_passe_quand_les_donnees_sont_bonnes` | Le script arrête la chaîne, ou la laisse passer |
| `test_le_controle_compte_les_memes_exemples_que_l_entrainement` | Le contrôle et l'entraînement lisent les mêmes lignes |
| `test_le_modele_au_seuil_est_accepte`, `test_le_modele_sous_le_seuil_est_refuse` | Le seuil de 0,90 dans les trois propositions |
| `test_le_seuil_vient_du_code_par_defaut`, `test_le_seuil_peut_etre_force`, `test_le_seuil_force_ne_peut_pas_baisser` | Le seuil forcé pour un essai ne peut que monter |
| `test_main_accepte_un_bon_modele`, `test_main_refuse_un_modele_sous_le_seuil_force` | Le script accepte ou refuse le modèle |
| `test_main_refuse_un_seuil_qui_n_est_pas_un_nombre`, `test_main_sans_scores_s_arrete` | Cas limites : seuil illisible, scores absents |
| `test_lire_les_scores` | La lecture de `scores.json` |
| `test_moins_bon_que_l_ancien`, `test_le_premier_modele_n_a_pas_d_ancien` | Plus d'un point de moins que l'ancien : refusé ; sans ancien, rien à comparer |
| `test_le_jour_de_l_entrainement_est_ecrit_avec_les_scores` | `scores.json` garde le jour de l'entraînement |
| `test_un_moins_bon_modele_ne_remplace_pas_l_ancien` | Le modèle refusé n'est pas enregistré, l'ancien fichier reste |

## Les tests du blocage des connexions, cas par cas

**Partie visée.** `commun/blocage.py`, et son usage par `POST /token`
(`commun/securite.py`) et `POST /connexion` (`bloc3_application/app.py`).

**Stratégie.** Unitaire pour le compteur, simulé pour les routes. L'heure est
une fausse horloge, que le test avance de 15 minutes d'un coup : aucun test
n'attend. Un second client de test appelle depuis une autre adresse, pour
jouer l'intrus.

**Le passage.** Ces 51 tests ont été ajoutés les 8 et 9 décembre 2026. Le
passage de toute la suite avec eux est dans
`docs/executions/2026-12-09-blocage-des-connexions.md` : 308 tests réussis et
97 % de couverture. La section « Lire le dernier passage », plus bas, décrit
un passage plus ancien.

### Le compteur, `tests/test_blocage.py`

| Cas | Ce qu'il vérifie |
|---|---|
| `test_un_couple_jamais_vu_peut_essayer` | Sans essai avant, aucune attente |
| `test_quatre_echecs_puis_le_bon_mot_de_passe_passent` | Quatre échecs : le cinquième essai, juste, passe |
| `test_cinq_echecs_bloquent_quinze_minutes_meme_le_bon_mot_de_passe` | Cinq échecs : 900 secondes à attendre |
| `test_un_succes_remet_le_compteur_a_zero` | Quatre échecs, un succès, quatre échecs : pas de blocage |
| `test_un_succes_sans_essai_avant_ne_plante_pas` | Cas limite : un succès ou un échec noté pour un couple jamais vu |
| `test_le_blocage_finit_apres_quinze_minutes` | À 14 minutes 59, il reste 1 seconde ; à 15 minutes, l'essai passe |
| `test_apres_le_blocage_le_compteur_repart_de_zero` | Après le délai, il faut de nouveau cinq échecs |
| `test_un_essai_pendant_le_blocage_ne_le_rallonge_pas` | À 10 minutes, un essai faux puis un juste : 300 secondes les deux fois |
| `test_deux_identifiants_sont_independants` | Bloquer un email ne bloque pas l'autre |
| `test_un_intrus_ne_bloque_que_sa_propre_adresse` | Cinq échecs depuis une adresse : le bon mot de passe passe depuis une autre |
| `test_le_succes_d_une_autre_adresse_ne_remet_pas_le_compteur_de_l_intrus` | Quatre échecs de l'intrus, un succès de la vraie personne, un cinquième échec : l'intrus est bloqué |
| `test_l_essai_est_compte_avant_la_verification` | Cinq essais pas encore vérifiés : le sixième est déjà refusé |
| `test_des_essais_lances_en_meme_temps_ne_passent_pas_a_plus_de_cinq` | 200 essais lancés par 50 fils d'exécution : 5 passent |
| `test_des_echecs_espaces_de_quinze_minutes_ne_s_additionnent_pas` | Un échec vieux de 15 minutes ne compte plus |
| `test_les_essais_de_plus_de_quinze_minutes_quittent_la_memoire` | Cent couples essayés ne restent pas en mémoire |
| `test_la_memoire_ne_garde_ni_l_adresse_ni_l_identifiant` | Ni l'email, ni l'adresse, ni un identifiant géant ne restent en mémoire |
| `test_une_memoire_pleine_oublie_le_plus_ancien_essai_non_bloque` | Mémoire pleine, avec un couple bloqué et des essais non bloqués : le nouveau couple entre, le plus ancien non bloqué sort, le couple bloqué l'est toujours |
| `test_une_memoire_pleine_de_blocages_refuse_un_nouveau_couple` | Mémoire pleine de blocages en cours : le nouveau couple attend la fin du plus ancien (600 secondes), puis entre |
| `test_une_memoire_pleine_d_entrees_expirees_accepte_un_nouveau_couple` | Mémoire pleine d'entrées de plus de 15 minutes : le nouveau couple passe |
| `test_une_memoire_pleine_est_journalisee_sans_l_identifiant` | Un refus pour mémoire pleine de blocages écrit une ligne, sans l'identifiant |
| `test_une_memoire_pleine_garde_le_compteur_d_un_couple_deja_suivi` | Mémoire pleine : un couple déjà suivi continue d'être compté |
| `test_un_identifiant_vide_se_compte_comme_un_autre` | Cas limite : identifiant vide |
| `test_le_blocage_est_journalise_une_fois_sans_l_adresse_ni_l_identifiant` | Une ligne au cinquième échec, sans l'email, l'adresse ni l'empreinte |
| `test_l_heure_par_defaut_est_celle_de_l_ordinateur` | Sans fausse horloge, l'heure réelle, avec son fuseau |

### Les routes

| Cas | Fichier | Ce qu'il vérifie |
|---|---|---|
| `test_quatre_echecs_puis_le_bon_mot_de_passe_donnent_un_jeton` | `test_securite.py` | `/token` : quatre 401 puis 200, deux fois de suite |
| `test_cinq_echecs_bloquent_meme_le_bon_mot_de_passe` | `test_securite.py` | `/token` : 429, `Retry-After: 900`, pas de jeton |
| `test_le_blocage_du_jeton_finit_apres_quinze_minutes` | `test_securite.py` | 429 à 14 minutes, 200 à 15 |
| `test_un_essai_pendant_le_blocage_ne_le_rallonge_pas` | `test_securite.py` | À 10 minutes, un mot de passe faux puis le bon : 429 et 300 secondes les deux fois ; à 15 minutes, 200 |
| `test_deux_noms_sont_bloques_independamment` | `test_securite.py` | Un nom bloqué, le compte de service passe |
| `test_un_intrus_ne_bloque_pas_les_appels_d_une_autre_adresse` | `test_securite.py` | Cinq échecs depuis une adresse : 429 pour elle, 200 pour une autre |
| `test_un_jeton_donne_a_une_autre_adresse_ne_remet_pas_le_compteur_de_l_intrus` | `test_securite.py` | Quatre échecs de l'intrus, un jeton donné ailleurs, un cinquième échec : 429 pour l'intrus |
| `test_l_essai_est_compte_avant_la_verification_du_mot_de_passe` | `test_securite.py` | Au moment où le mot de passe est comparé, l'essai est déjà compté |
| `test_vingt_essais_faux_en_meme_temps_ne_donnent_que_cinq_verifications` | `test_securite.py` | 20 demandes en même temps : 5 fois 401, 15 fois 429 |
| `test_une_memoire_pleine_de_blocages_repond_429_au_nouveau_venu` | `test_securite.py` | Mémoire pleine de blocages : 429 et `Retry-After: 900` pour un nouveau couple, 200 quinze minutes plus tard |
| `test_le_blocage_ne_dit_pas_si_le_nom_existe` | `test_securite.py` | La même réponse pour le vrai nom et un nom inconnu |
| `test_des_jetons_demandes_en_serie_avec_le_bon_mot_de_passe_ne_bloquent_pas` | `test_securite.py` | Vingt succès de suite ne bloquent pas |
| `test_token_de_l_api_du_modele_bloque_apres_cinq_echecs` | `test_modele.py` | Le même blocage sur l'API du modèle |
| `test_un_intrus_n_enferme_pas_l_application` | `test_client_api_modele.py` | Le client de l'application obtient vingt jetons de la vraie route `/token`, pendant qu'un intrus, depuis une autre adresse, se bloque au cinquième de ses 80 essais faux |
| `test_quatre_echecs_puis_le_bon_mot_de_passe_connectent` | `test_application.py` | `/connexion` : quatre 401 puis 303, deux fois de suite |
| `test_cinq_echecs_bloquent_la_connexion_meme_avec_le_bon_mot_de_passe` | `test_application.py` | 429, pas de cookie, le message dans un paragraphe `role="alert"`, `Retry-After` |
| `test_la_connexion_revient_apres_quinze_minutes` | `test_application.py` | « Réessayez dans 1 minute. » à 14 minutes 30, puis 303 |
| `test_deux_emails_sont_bloques_independamment` | `test_application.py` | Un email bloqué, l'autre compte se connecte |
| `test_le_blocage_ne_dit_pas_si_l_email_existe` | `test_application.py` | La même page pour un email connu et un email inconnu |
| `test_les_majuscules_de_l_email_ne_contournent_pas_le_blocage` | `test_application.py` | `Louis@exemple.fr` et `louis@exemple.fr` : un seul compteur |
| `test_un_intrus_ne_bloque_pas_la_personne_qui_se_connecte_d_ailleurs` | `test_application.py` | Cinq échecs de l'intrus : 429 pour lui, 303 pour la personne, depuis une autre adresse |
| `test_la_connexion_de_la_personne_ne_remet_pas_le_compteur_de_l_intrus` | `test_application.py` | Quatre échecs de l'intrus, la personne se connecte, un cinquième échec : 429 pour l'intrus |
| `test_l_essai_est_compte_avant_la_verification_par_bcrypt` | `test_application.py` | Au moment où bcrypt vérifie, l'essai est déjà compté |
| `test_douze_essais_faux_en_meme_temps_ne_donnent_que_cinq_verifications` | `test_application.py` | 12 connexions en même temps, avec le vrai bcrypt : 5 fois 401, 7 fois 429 |
| `test_une_base_en_panne_ne_compte_pas_comme_un_echec` | `test_application.py` | Panne : six réponses 503 ne bloquent pas le compte |
| `test_un_nom_bloque_est_journalise_sans_le_nom_ni_le_mot_de_passe` | `test_journaux.py` | Cinq échecs, un blocage, un essai refusé : sept lignes, sans le nom |
| `test_une_connexion_refusee_est_journalisee_sans_l_email_ni_le_mot_de_passe` | `test_journaux.py` | La même chose pour l'application, sans l'email |
| `test_le_sixieme_envoi_est_bloque_sans_creer_de_compte` | `test_inscription.py` | `/inscription` : cinq comptes créés, puis 429, `Retry-After: 900`, sans lire la base |
| `test_les_refus_comptent_aussi_et_le_frein_part_apres_quinze_minutes` | `test_inscription.py` | Cinq refus bloquent aussi ; « Réessayez dans 1 minute. » à 14 minutes 30, puis 303 |
| `test_le_blocage_est_journalise_sans_l_email` | `test_inscription.py` | Le début du blocage et l'envoi refusé écrivent une ligne, sans l'email |
| `test_une_autre_adresse_n_est_pas_bloquee` | `test_inscription.py` | Une adresse bloquée, une autre crée son compte |
| `test_cinq_inscriptions_ne_bloquent_pas_la_connexion` | `test_inscription.py` | L'inscription bloquée, la connexion du même poste passe |
| `test_cinq_connexions_ratees_ne_bloquent_pas_l_inscription` | `test_inscription.py` | La connexion bloquée, l'inscription du même poste passe |

## Chaque point d'entrée et son test

### Les API

| Service | Route | Tests |
|---|---|---|
| API de données | `GET /sante` | `test_api_donnees.py`, `test_sante_sans_jeton` |
| API de données | `POST /token` | `test_securite.py`, `test_token_avec_le_bon_mot_de_passe`, `test_token_avec_un_mauvais_mot_de_passe`, `test_token_sans_formulaire` ; le blocage après cinq échecs (429) : douze cas dans `test_securite.py` |
| API de données | `GET /questions` | `test_api_donnees.py` : avec jeton, sans jeton (401), faux jeton (401), `limite` trop grande (422) ; `test_journaux.py` : base en panne (503) ; `test_base.py` : sur une vraie base, sans le texte |
| API de données | `GET /questions/{reference}` | `test_api_donnees.py` : trouvée, la route laisse passer le texte et `null`, la requête lit le texte, introuvable (404), sans jeton (401) ; `test_base.py` : le texte lu et rendu sur une vraie base, `null` pour une question du fichier CSV |
| API de données | `GET /metrics` | `test_api_donnees.py`, `test_metrics_pour_prometheus` ; `test_remaniement.py` |
| API du modèle | `GET /sante` | `test_modele.py`, `test_sante_dit_si_le_modele_est_charge` |
| API du modèle | `POST /token` | `test_modele.py`, `test_token_de_l_api_du_modele`, `test_token_de_l_api_du_modele_bloque_apres_cinq_echecs` |
| API du modèle | `POST /predire` | `test_modele.py` : 13 cas (200, 401, 422, 503) |
| API du modèle | `GET /metrics` | `test_modele.py`, `test_predire_compte_dans_metrics`, `test_metrics_publie_la_derniere_comparaison`, `test_sans_comparaison_lisible_la_mesure_est_inconnue`, `test_sans_comparaison_la_date_est_inconnue` |

### L'application, et son usage de l'API du modèle

| Route | Tests |
|---|---|
| `GET /sante`, `GET /metrics` | `test_application.py`, `test_sante_de_l_application`, `test_metrics_de_l_application` |
| `GET /connexion` | `test_page_de_connexion` ; le lien « Créer un compte », le message après une inscription et son absence sinon (`test_inscription.py`) |
| `POST /connexion` | réussie (cookie `HttpOnly`, `SameSite`), mauvais mot de passe, email inconnu ; base en panne (503, `test_journaux.py`) ; le blocage après cinq échecs (429) : onze cas dans `test_application.py` |
| `POST /deconnexion` | le cookie part ; un simple lien ne déconnecte pas |
| `GET /inscription` | dans `test_inscription.py` : le formulaire et ses labels, la phrase sur les données, déjà connecté (303 vers `/`), cookie d'un compte supprimé (le formulaire), base en panne (503) |
| `POST /inscription` | dans `test_inscription.py` : compte créé (303 vers `/connexion?compte=cree`), champ `role` forgé, sept refus (400), email déjà pris (400, message général), email gardé et échappé, déjà connecté (303), base en panne (503), le journal, le frein (429) ; sur une vraie base, `test_comptes_base.py` |
| `GET /` | sans cookie, cookie abîmé, jeton des API, compte supprimé entre-temps : retour à la connexion ; connecté, avec et sans historique ; le lien « Administration » pour un administrateur seulement (`test_administration.py`) |
| `POST /` | question posée, avec le texte, les mots qui ont compté et leur poids, titre trop court, texte trop long, retour à la ligne, sans connexion, API du modèle en panne ou en 503 |
| `POST /choix` | le premier, un autre des trois ou aucun (303, gardé et compté), un second choix ou la question d'un autre compte (409), un ministère hors de la liste (400), un champ absent (422), sans connexion (303), base en panne (503) ; sur une vraie base, `test_base.py` |
| `GET /reponses` | dans `test_reponses.py` : sans connexion (303), les deux rôles, le formulaire et ses limites, le lien actif du menu, la phrase sur l'envoi à Mistral, les trois exemples |
| `POST /reponses` | dans `test_reponses.py` : sans connexion (303), réponse et sources, « je ne sais pas », question vide, trop courte, trop longue ou absente (400), service d'IA en panne, sans clé ou sans vecteurs (503), base en panne (503), HTML échappé, le journal ; la limite (429) : la 20e question passe, la 21e est refusée sans appeler `repondre()`, un autre compte n'est pas gêné, une question hors longueur ne compte pas, le compte repasse après une heure |
| `GET /administration` | dans `test_administration.py` : sans connexion (303), utilisateur (403, et la ligne du journal), administrateur (200, le tableau et les labels), le rôle relu à chaque requête, compte supprimé entre-temps ; base en panne (503), pour cette route et les trois suivantes |
| `POST /administration/comptes` | sans connexion (303), utilisateur (403), compte créé, email déjà pris, mot de passe trop court, rôle inconnu (400) ; sur une vraie base, `test_comptes_base.py` |
| `POST /administration/comptes/{identifiant}/role` | sans connexion (303), utilisateur (403), rôle changé, compte introuvable (404), dernier administrateur et rôle inconnu (400), l'administrateur qui se retire son rôle (303 vers `/`) |
| `POST /administration/comptes/{identifiant}/suppression` | sans connexion (303), utilisateur (403), compte supprimé, introuvable (404), son propre compte et dernier administrateur (400), numéro qui n'est pas un nombre (422), un simple lien ne supprime pas (405) |

L'application utilise deux routes de l'API du modèle, `POST /token` et
`POST /predire`, par `commun/client_api_modele.py`.
`test_client_api_modele.py` vérifie les deux appels dans l'ordre, avec le
jeton dans l'en-tête et le texte envoyé. Il vérifie aussi le réseau en panne
et un mauvais mot de passe du service.

Ces tests simulent les réponses de l'API. Trois autres lancent la vraie API
dans le programme du test, avec un petit modèle entraîné sur des titres
inventés. Si l'API change le nom d'un champ que le client envoie ou lit, un de
ces tests échoue. Il n'y a pas de réseau entre les deux : l'appel de
l'application à l'API du modèle sur la pile lancée est montré dans
`docs/executions/2026-12-08-owasp.md` (section API1). Les
vraies questions posées à Mistral depuis la page « Interroger les réponses »
sont dans `docs/executions/2026-12-23-page-des-reponses.md` (partie 11).

### Les composants métier et la gestion des accès

**Les composants métier.**

- la collecte : `test_collecte.py`, `test_collecte_base_senat.py`,
  `test_base.py` ;
- la préparation et le modèle : `test_preparer_texte.py`, `test_modele.py` ;
- les gardes de la chaîne : `test_chaine_du_modele.py` ;
- l'incident du remaniement : `test_remaniement.py` ;
- le tri RGPD : `test_tri_des_donnees.py`.

**La gestion des accès.**

- les jetons : `test_securite.py` ;
- le blocage après cinq échecs : `test_blocage.py` ;
- la connexion, le cookie et la déconnexion : `test_application.py` ;
- les deux rôles et la page d'administration : `test_administration.py` ;
- la page « Créer un compte » et son frein : `test_inscription.py` ;
- la page « Interroger les réponses », fermée sans connexion, et sa limite de
  20 questions par heure :
  `test_reponses.py` ;
- les garde-fous des comptes (dernier administrateur, email en double,
  colonne `role` ajoutée sans rien effacer) sur une vraie base :
  `test_comptes_base.py` ;
- le compte et l'historique sur une vraie base : `test_base.py`,
  `test_compte_puis_historique`.

## Installer l'environnement de test

Il faut Python 3.13 et uv, l'outil qui installe Python et les dépendances.

```bash
uv sync
```

`uv sync` installe les dépendances du projet et celles du groupe `dev` de
`pyproject.toml`. Il prend les versions exactes de `uv.lock`.

| Outil | Rôle |
|---|---|
| pytest | lance les tests |
| pytest-cov | mesure la couverture |
| httpx | le client HTTP dont `TestClient` de FastAPI a besoin |
| ruff | vérifie le style |
| bandit | cherche les failles connues dans le code |
| pip-audit | cherche les failles connues dans les bibliothèques |

Les tests d'intégration demandent une base PostgreSQL jetable, sur un port
libre :

```bash
docker run -d --rm --name parlia-test-db -e POSTGRES_DB=parlia -e POSTGRES_USER=parlia -e POSTGRES_PASSWORD=parlia -p 127.0.0.1:5440:5432 postgres:18-alpine
```

Les tests créent eux-mêmes les tables (`schema.sql` et
`schema_application.sql`). Ils effacent ce qu'ils ont écrit.

## Lancer les tests et calculer la couverture

Sans base, les tests d'intégration sont sautés :

```bash
uv run pytest
```

Avec la base, et la couverture :

```bash
DATABASE_URL=postgresql://parlia:parlia@localhost:5440/parlia uv run pytest --cov --cov-report=term-missing --cov-fail-under=80
```

Un seul fichier, pendant le travail :

```bash
uv run pytest tests/test_modele.py
```

**Ce que mesure la couverture.** Elle est réglée dans `pyproject.toml`
(`[tool.coverage.run]`). Elle mesure `commun`, `bloc1_donnees`,
`bloc2_modele`, `bloc2_service_ia` et `bloc3_application`. Elle laisse de côté le prototype
Streamlit, une page d'essai sans logique propre.

**Les deux options.** `--cov-report=term-missing` ajoute la liste des lignes
qu'aucun test ne fait tourner. `--cov-fail-under=80` fait échouer la commande
sous 80 %.

À la fin, arrêter la base :

```bash
docker stop parlia-test-db
```

La chaîne GitHub lance la même commande à chaque pull request, avec sa propre
base, après ruff, bandit et pip-audit (`docs/ci-cd.md`).

## Lire un passage

Le dernier passage date du 26 décembre 2026
(`docs/executions/2026-12-26-surveillance-du-modele.md`, partie 5) : 648 tests réussis, et 99 % de
couverture, soit 23 lignes non couvertes sur 1 783. Sans base, 604
réussissent et les 44 tests d'intégration sont écartés.

La lecture ci-dessous porte sur un passage plus ancien, celui du 8 décembre
2026, avec une base jetable (`docs/executions/2026-12-08-tests.md`) :

- **157 tests réussis, aucun échec, aucun sauté.** Les programmes de test
  tournent sans erreur, et le code fait ce que chaque test attend.
- **Sans base, 148 réussis et 9 sautés.** Ce sont les 9 tests de
  `test_base.py`, qui attendent `DATABASE_URL`. C'est voulu.
- **Couverture : 96 %**, 24 lignes non couvertes sur 561. C'est au-dessus des
  80 % exigés. Les routes des trois services (`api_donnees.py`,
  `api_modele.py` sauf une ligne, `app.py`) et la sécurité (`securite.py`)
  sont couvertes à 100 %.
- **Les lignes non couvertes**, ce 8 décembre, servent à lancer les scripts
  depuis le terminal :
  - la ligne `if __name__ == "__main__"` de chaque script ;
  - la fin de `main()` dans `collecte.py` et dans `entrainer.py` ;
  - la création d'un compte au clavier dans `comptes.py` (`main()`) ;
  - le message d'un modèle absent au démarrage (`api_modele.py`).

  La collecte et l'entraînement ont tourné pour de vrai, pour préparer la
  pile de la revue OWASP (`docs/executions/2026-12-08-owasp.md`, en tête).
- **Une seule règle n'a pas de test, ce 8 décembre.** C'est le refus, à la
  création d'un compte, d'un mot de passe de plus de 72 octets (`comptes.py`,
  `creer_un_compte`). La connexion, elle, refuse un tel mot de passe, et ce
  cas est testé.
- **Ce qui a changé depuis.** Le 10 décembre, la création d'un compte au
  clavier et le refus d'un mot de passe de plus de 72 octets ont reçu leurs
  tests, dans `tests/test_administration.py`.
- **Deux avertissements**, retirés de la sortie gardée. L'un vient de
  Starlette, qui annonce un changement de son client de test. L'autre vient
  de scikit-learn. Il signale que « le bon dans les trois » vaut toujours 1
  quand il n'y a que trois périmètres, ce que le test vérifie justement.

**Ce que les tests ne prouvent pas.** La qualité du modèle sur les vraies
questions. Elle se mesure à part, sur 20 % des questions gardées pour
l'évaluation (`docs/executions/2026-12-09-base-du-jour.md`). Et la
chaîne du modèle refuse un modèle sous le seuil (`docs/chaine-du-modele.md`).

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Il n'a pas de figure. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.