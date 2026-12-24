# Essai du 23 décembre 2026 · Une panne du modèle se voit, un caractère interdit est refusé

Une relecture du code a trouvé deux défauts :

- quand l'API du modèle ne répondait pas, l'accueil affichait bien un message,
  mais avec le code 200. Prometheus ne comptait donc aucune erreur, et l'alerte
  `ErreursServeur` ne pouvait pas sonner ;
- le caractère nul (`\x00`), que PostgreSQL refuse, donnait une erreur 500 sur la
  page de connexion, sur l'accueil et sur deux routes de l'API de données.

Cet essai montre le comportement avant et après le correctif. La base est
jetable (PostgreSQL 18, dans un conteneur à part, avec les seules tables et un
compte d'essai), et elle est effacée à la fin.

## 1. Avant, au commit `da1e23a`

L'application est appelée par le client de test de FastAPI, avec la base
jetable. L'API du modèle refuse l'appel (mauvais mot de passe de service) :

```
connexion, caractère nul : 500
modèle en panne : 200, avec le message « indisponible »
titre trop court : 200
http_requests_total{handler="/connexion",method="POST",status="5xx"} 1.0
http_requests_total{handler="/",method="POST",status="2xx"} 2.0
```

La panne du modèle est comptée avec les réponses réussies (`2xx`).

## 2. Après, avec le vrai Prometheus

L'application tourne avec uvicorn. L'adresse de l'API du modèle mène à un port
où rien n'écoute. Prometheus (`prom/prometheus:v3.16.0`) lit l'application toutes
les 15 secondes, avec le fichier `monitoring/alertes.yml` du dépôt. Un script pose
une question toutes les 10 secondes et note l'état de l'alerte quand il change :

```
14:17:57 connexion, caractère nul : 400 La demande contient un caractère interdit.
14:17:57 titre trop court : 400
14:17:57 question posée, modèle arrêté : 503 | ErreursServeur : inactive
14:18:28 question posée, modèle arrêté : 503 | ErreursServeur : pending
14:20:28 question posée, modèle arrêté : 503 | ErreursServeur : firing
http_requests_total{handler="/",method="POST",status="5xx"} 16.0
```

L'alerte passe à « pending » après 31 secondes, puis à « firing » deux minutes
plus tard, comme le demande la règle (`for: 2m`).

Le journal de l'application a une ligne pour la valeur refusée, sans l'email, et
16 lignes pour les 16 appels au modèle en échec :

```
2026-12-23 14:17:57,888 WARNING application Valeur refusée par la base sur /connexion (DataError)
```

**La limite.** L'alerte sonne quand les erreurs se répètent. Une première erreur
isolée ne la déclenche pas : `rate()` mesure une hausse, et un compteur qui vient
de naître n'a pas de valeur d'avant.

## 3. Les tests, sans puis avec le correctif

Deux tests sont ajoutés, et trois vérifient maintenant le code de réponse. Lancés
avant le correctif, ils échouent :

```
FAILED tests/test_application.py::test_poser_une_question_avec_un_texte_trop_long
FAILED tests/test_application.py::test_poser_une_question_trop_courte
FAILED tests/test_application.py::test_poser_une_question_quand_l_api_ne_repond_pas
FAILED tests/test_journaux.py::test_une_valeur_refusee_par_la_base_repond_400_et_le_journalise
FAILED tests/test_base.py::test_le_caractere_nul_est_refuse_sans_erreur_500
5 failed, 68 passed
```

Le dernier passe par une vraie base : c'est PostgreSQL qui refuse le caractère.

## 4. Toute la suite, avec le correctif

La suite est lancée en deux parties, sur la même base jetable :

```
$ uv run pytest -q -m integration --cov
41 passed, 557 deselected

$ uv run pytest -q -m "not integration" --cov
557 passed, 41 deselected

$ uv run coverage report
TOTAL                                          1660     29    98%
```

En tout, 598 tests réussis.
