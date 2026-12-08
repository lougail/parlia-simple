# Le plan de tests de ParlIA

Ce document liste les tests du projet : ce que vise chaque fichier, son
périmètre et sa stratégie. Il dit comment installer l'environnement de test,
lancer les tests, calculer la couverture, et comment lire le résultat du
dernier passage.

Le dernier passage complet, le 8 décembre 2026 : 157 tests réussis, aucun
échec, 96 % du code couvert (`docs/executions/2026-12-08-tests.md`).

## Les trois stratégies

| Stratégie | Ce que c'est | Pourquoi |
|---|---|---|
| Unitaire | Une fonction seule, avec des données inventées dans le test | Rapide, et vise un cas précis |
| Simulé | Le code tourne en entier, mais la base, le réseau ou l'API du modèle sont remplacés par de faux objets (`monkeypatch`, la fixture de pytest qui remplace une fonction le temps d'un test) | On teste une route ou un script sans Internet ni base, et on provoque les pannes à volonté |
| Intégration | Le code parle à une vraie base PostgreSQL | Les requêtes SQL, les contraintes et la cascade ne se vérifient que sur une vraie base |

Les routes des API et de l'application se testent avec `TestClient` de
FastAPI : il envoie de vraies requêtes HTTP (le protocole du web) à
l'application, sans ouvrir de port.

Les tests d'intégration portent la marque `integration` et ne tournent que si
`DATABASE_URL` est donnée. Sans elle, pytest les saute.

## Les fichiers de tests

| Fichier | Ce qu'il vise | Périmètre | Stratégie | Tests |
|---|---|---|---|---:|
| `tests/test_api_donnees.py` | L'API de données | Ses routes : `/sante`, `/questions`, `/questions/{reference}`, `/metrics` ; 401, 404, 422 | Simulé : la lecture en base est remplacée | 9 |
| `tests/test_application.py` | L'application web et les comptes | Connexion, cookie, déconnexion, accueil, question posée, historique, erreurs ; hachage bcrypt | Simulé : la base et l'API du modèle sont remplacées | 24 |
| `tests/test_base.py` | Le SQL sur une vraie base | Collecte puis relecture par l'API, rattachement des ministères, troisième source, comptes et historique, tri RGPD | Intégration | 11 |
| `tests/test_base_de_donnees.py` | La connexion à la base | L'adresse lue dans l'environnement, le délai de 3 secondes | Unitaire | 2 |
| `tests/test_chaine_du_modele.py` | Les deux gardes de la chaîne du modèle | Le contrôle des données avant l'entraînement, la validation du score après | Unitaire et simulé | 19 |
| `tests/test_client_api_modele.py` | L'appel de l'application à l'API du modèle | `POST /token` puis `POST /predire`, avec le jeton ; réseau en panne ; mauvais mot de passe | Simulé : les appels HTTP sont remplacés | 4 |
| `tests/test_collecte.py` | La collecte du fichier CSV | L'API de data.gouv.fr, le téléchargement, le nettoyage, les portefeuilles | Simulé : le réseau est remplacé | 11 |
| `tests/test_collecte_base_senat.py` | La troisième source | La requête (sans l'auteur), la lecture par lots, la lecture seule, les erreurs | Simulé : les connexions sont remplacées | 10 |
| `tests/test_journaux.py` | Les journaux des trois services | Ce qu'ils écrivent, et jamais un titre, un email ou un nom essayé | Simulé | 7 |
| `tests/test_modele.py` | Le modèle et son API | Entraînement, scores, `/predire`, `/token`, `/sante`, `/metrics` | Unitaire, sur un petit modèle entraîné dans le test | 16 |
| `tests/test_openapi.py` | Les schémas OpenAPI de `docs/openapi/` | Égaux à ce que le code produit, pour les trois services | Unitaire | 3 |
| `tests/test_preparer_texte.py` | La préparation du texte | Le retrait de la formule d'ouverture | Unitaire | 11 |
| `tests/test_remaniement.py` | L'incident du remaniement | Un ministère inconnu signalé, la mesure pour Prometheus, l'alerte | Simulé | 8 |
| `tests/test_securite.py` | Les jetons JWT (JSON Web Token : un jeton signé qui prouve qu'on s'est identifié) | Création, lecture, refus (expiré, abîmé, autre secret, autre audience, champ manquant), `/token` | Unitaire et simulé | 11 |
| `tests/test_tri_des_donnees.py` | Le tri RGPD | Les requêtes, les arguments, le journal sans email, la base en panne | Simulé : la connexion est remplacée | 13 |

`tests/conftest.py` donne à chaque test un secret et un compte de service
d'essai, et 36 petits exemples inventés pour entraîner un modèle en une seconde.

## Les tests du modèle, cas par cas

Le modèle est une chaîne de deux pièces : la préparation du texte, puis
TF-IDF et une régression logistique. Ses tests visent chaque partie.

### La préparation du texte, `tests/test_preparer_texte.py`

Partie visée : `bloc2_modele/preparer_texte.py`. Stratégie : unitaire, sur
des textes inventés.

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

Partie visée : `bloc2_modele/entrainer.py` et `bloc2_modele/api_modele.py` (l'API,
Application Programming Interface : l'interface que l'application appelle).
Stratégie : un petit modèle est entraîné dans le test sur 36 titres inventés,
puis prêté à l'API. Les tests vérifient le comportement, pas le score réel,
mesuré à part sur les vraies données (`docs/executions/2026-12-08-base-senat-et-modele.md`).

| Cas | Partie visée | Ce qu'il vérifie |
|---|---|---|
| `test_garder_les_perimetres_frequents` | Données d'entraînement | Un portefeuille trop rare est écarté |
| `test_entrainer_et_evaluer_rend_des_scores_entre_0_et_1` | Évaluation | Les scores sont entre 0 et 1 ; 80/20 couvre tous les exemples |
| `test_lire_les_exemples_prepare_le_titre_et_le_texte` | Lecture en base | Le texte est préparé comme à la prédiction |
| `test_entrainer_sur_une_base_vide_s_arrete_avec_un_message` | Cas limite | Base vide : arrêt avec un message clair |
| `test_predire_rend_trois_propositions_triees` | Prédiction | Trois propositions, la bonne en premier, scores décroissants |
| `test_predire_avec_le_texte` | Prédiction | Le texte change la proposition |
| `test_predire_avec_un_texte_vide_ou_absent` | Cas limite | Texte vide ou `None` : le titre seul |
| `test_predire_sans_jeton_renvoie_401` | Accès | Sans jeton, 401 |
| `test_predire_sans_modele_renvoie_503` | Panne | Sans modèle, 503 |
| `test_predire_un_titre_trop_court_renvoie_422` | Entrée | Moins de 5 caractères : 422 |
| `test_predire_un_titre_trop_long_renvoie_422` | Entrée | Plus de 500 caractères : 422 |
| `test_predire_sans_titre_renvoie_422` | Entrée | Titre absent : 422 |
| `test_predire_un_texte_trop_long_renvoie_422` | Entrée | Plus de 10 000 caractères : 422 |
| `test_predire_compte_dans_metrics` | Surveillance | La prédiction compte dans `/metrics` |
| `test_sante_dit_si_le_modele_est_charge` | Surveillance | `/sante` dit si le modèle est chargé |
| `test_token_de_l_api_du_modele` | Accès | `/token` rend un jeton, ou 401 |

### Les gardes de la chaîne du modèle, `tests/test_chaine_du_modele.py`

Partie visée : `bloc2_modele/verifier_les_donnees.py` (avant l'entraînement)
et `bloc2_modele/valider_le_modele.py` (après). Stratégie : unitaire, sur des
mesures et des scores inventés ; la base est simulée.

| Cas | Ce qu'il vérifie |
|---|---|
| `test_des_donnees_valides_ne_donnent_aucun_probleme` | De bonnes données passent |
| `test_trop_peu_d_exemples`, `test_une_base_vide` | Moins de 1 000 exemples, ou aucun : refusé |
| `test_un_titre_vide` | Un titre vide est signalé |
| `test_un_ministere_sans_portefeuille_est_nomme` | Le ministère est nommé dans le message |
| `test_trop_peu_de_portefeuilles_ont_assez_d_exemples` | Moins de 20 portefeuilles assez fournis : refusé |
| `test_main_s_arrete_quand_les_donnees_sont_mauvaises`, `test_main_passe_quand_les_donnees_sont_bonnes` | Le script arrête la chaîne, ou la laisse passer |
| `test_le_controle_compte_les_memes_exemples_que_l_entrainement` | Le contrôle et l'entraînement lisent les mêmes lignes |
| `test_le_modele_au_seuil_est_accepte`, `test_le_modele_sous_le_seuil_est_refuse` | Le seuil de 0,65 dans les trois propositions |
| `test_le_seuil_vient_du_code_par_defaut`, `test_le_seuil_peut_etre_force`, `test_le_seuil_force_ne_peut_pas_baisser` | Le seuil forcé pour un essai ne peut que monter |
| `test_main_accepte_un_bon_modele`, `test_main_refuse_un_modele_sous_le_seuil_force` | Le script accepte ou refuse le modèle |
| `test_main_refuse_un_seuil_qui_n_est_pas_un_nombre`, `test_main_sans_scores_s_arrete` | Cas limites : seuil illisible, scores absents |
| `test_lire_les_scores` | La lecture de `scores.json` |

## Chaque point d'entrée et son test

### Les API

| Service | Route | Tests |
|---|---|---|
| API de données | `GET /sante` | `test_api_donnees.py`, `test_sante_sans_jeton` |
| API de données | `POST /token` | `test_securite.py`, `test_token_avec_le_bon_mot_de_passe`, `test_token_avec_un_mauvais_mot_de_passe`, `test_token_sans_formulaire` |
| API de données | `GET /questions` | `test_api_donnees.py` : avec jeton, sans jeton (401), faux jeton (401), `limite` trop grande (422) ; `test_journaux.py` : base en panne (503) ; `test_base.py` : sur une vraie base |
| API de données | `GET /questions/{reference}` | `test_api_donnees.py` : trouvée, introuvable (404), sans jeton (401) |
| API de données | `GET /metrics` | `test_api_donnees.py`, `test_metrics_pour_prometheus` ; `test_remaniement.py` |
| API du modèle | `GET /sante` | `test_modele.py`, `test_sante_dit_si_le_modele_est_charge` |
| API du modèle | `POST /token` | `test_modele.py`, `test_token_de_l_api_du_modele` |
| API du modèle | `POST /predire` | `test_modele.py` : 10 cas (200, 401, 422, 503) |
| API du modèle | `GET /metrics` | `test_modele.py`, `test_predire_compte_dans_metrics` |

### L'application, et son usage de l'API du modèle

| Route | Tests |
|---|---|
| `GET /sante`, `GET /metrics` | `test_application.py`, `test_sante_de_l_application`, `test_metrics_de_l_application` |
| `GET /connexion` | `test_page_de_connexion` |
| `POST /connexion` | réussie (cookie `HttpOnly`, `SameSite`), mauvais mot de passe, email inconnu ; base en panne (503, `test_journaux.py`) |
| `POST /deconnexion` | le cookie part ; un simple lien ne déconnecte pas |
| `GET /` | sans cookie, cookie abîmé, jeton des API : retour à la connexion ; connecté, avec et sans historique |
| `POST /` | question posée, avec le texte, titre trop court, texte trop long, retour à la ligne, sans connexion, API du modèle en panne ou en 503 |

L'application utilise deux routes de l'API du modèle, `POST /token` et
`POST /predire`, par `commun/client_api_modele.py`. `test_client_api_modele.py`
vérifie les deux appels dans l'ordre, avec le jeton dans l'en-tête, le texte
envoyé, le réseau en panne et un mauvais mot de passe du service. Ces tests
simulent le réseau : l'appel réel, de l'application à l'API du modèle sur la
pile lancée, est montré dans `docs/executions/2026-12-08-owasp.md` (section API1).

### Les composants métier et la gestion des accès

- Les composants métier : la collecte (`test_collecte.py`,
  `test_collecte_base_senat.py`, `test_base.py`), la préparation et le modèle
  (`test_preparer_texte.py`, `test_modele.py`), les gardes de la chaîne
  (`test_chaine_du_modele.py`), l'incident du remaniement
  (`test_remaniement.py`), le tri RGPD (`test_tri_des_donnees.py`).
- La gestion des accès : les jetons (`test_securite.py`), la connexion, le
  cookie et la déconnexion (`test_application.py`), le compte et l'historique
  sur une vraie base (`test_base.py`, `test_compte_puis_historique`).

## Installer l'environnement de test

Il faut Python 3.13 et uv, l'outil qui installe Python et les dépendances.

```bash
uv sync
```

`uv sync` installe les dépendances du projet et celles du groupe `dev` de
`pyproject.toml`, aux versions exactes de `uv.lock` :

| Outil | Rôle |
|---|---|
| pytest | lance les tests |
| pytest-cov | mesure la couverture |
| httpx | le client HTTP dont `TestClient` de FastAPI a besoin |
| ruff | vérifie le style |
| bandit | cherche les failles connues dans le code |

Pour les tests d'intégration, une base PostgreSQL jetable, sur un port libre :

```bash
docker run -d --rm --name parlia-test-db -e POSTGRES_DB=parlia -e POSTGRES_USER=parlia -e POSTGRES_PASSWORD=parlia -p 127.0.0.1:5440:5432 postgres:18-alpine
```

Les tests créent eux-mêmes les tables (`schema.sql` et
`schema_application.sql`), et effacent ce qu'ils ont écrit.

## Lancer les tests et calculer la couverture

Sans base, les tests d'intégration sautés :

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

La couverture est réglée dans `pyproject.toml` (`[tool.coverage.run]`) : elle
mesure `commun`, `bloc1_donnees`, `bloc2_modele` et `bloc3_application`, sans
le prototype Streamlit, une page d'essai sans logique propre.
`--cov-report=term-missing` ajoute la liste des lignes qu'aucun test ne fait
tourner ; `--cov-fail-under=80` fait échouer la commande sous 80 %.

À la fin, arrêter la base :

```bash
docker stop parlia-test-db
```

La chaîne GitHub lance la même commande à chaque pull request, avec sa propre
base, après ruff et bandit (`docs/ci-cd.md`).

## Lire le dernier passage

Le 8 décembre 2026, avec une base jetable (`docs/executions/2026-12-08-tests.md`) :

- **157 tests réussis, aucun échec, aucun sauté.** Les programmes de test
  eux-mêmes tournent sans erreur, et le code fait ce que chaque test attend.
- **Sans base, 148 réussis et 9 sautés** : les 9 tests de `test_base.py`,
  qui attendent `DATABASE_URL`. C'est voulu.
- **Couverture : 96 %**, 24 lignes non couvertes sur 561, au-dessus des 80 %
  exigés. Les routes des trois services (`api_donnees.py`, `api_modele.py`
  sauf une ligne, `app.py`) et la sécurité (`securite.py`) sont couvertes à 100 %.
- **Les lignes non couvertes** sont le lancement des scripts depuis le
  terminal : la ligne `if __name__ == "__main__"` de chaque script, la fin de
  `main()` dans `collecte.py` (lignes 187 à 190) et `entrainer.py` (lignes
  117 à 122), la création d'un compte au clavier dans `comptes.py` (lignes 64
  à 68), et le message d'un modèle absent au démarrage (`api_modele.py`,
  ligne 43). La collecte et l'entraînement ont tourné pour de vrai pour
  préparer la pile de la revue OWASP (`docs/executions/2026-12-08-owasp.md`,
  en tête). Une seule règle n'a pas de test : le refus, à la création d'un
  compte, d'un mot de passe de plus de 72 octets (`comptes.py`, ligne 46) ;
  la connexion, elle, refuse un tel mot de passe, et ce cas est testé.
- **Deux avertissements**, retirés de la sortie gardée : l'un vient de
  Starlette, qui annonce un changement de son client de test ; l'autre de
  scikit-learn, qui signale que « le bon dans les trois » vaut toujours 1
  quand il n'y a que trois portefeuilles, ce que le test vérifie justement.

Ce que les tests ne prouvent pas : la qualité du modèle sur les vraies
questions. Elle se mesure à part, sur 20 % des questions gardées pour
l'évaluation (`docs/executions/2026-12-08-base-senat-et-modele.md`), et la
chaîne du modèle refuse un modèle sous le seuil (`docs/chaine-du-modele.md`).

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné, comme le décrit le gabarit de documentation accessible du projet. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
