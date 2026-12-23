# Essai du 23 décembre 2026 · La page « Interroger les réponses »

L'application a une page de plus, `/reponses`. Une personne connectée y tape une
question. La page affiche une réponse tirée des réponses publiées des ministres,
puis ses sources, ou dit qu'elle ne sait pas. Un compte y pose 20 questions par
heure au plus.

**Mistral est simulé jusqu'à la partie 10.** Ces parties montrent la page, pas le
service d'IA. L'essai réel, dans le navigateur, est dans la partie 11. Ici, la
fonction `repondre()` est remplacée par une fausse, qui rend la réponse et les
cinq sources d'un vrai essai du 11 décembre, fait avec la commande (partie 5 de
cet essai-là) :
`docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md`. Le script
vérifie que la réponse et les sources y sont mot pour mot.

L'application tourne dans le programme, avec le client de test de FastAPI, sans
serveur ni base. Le compte est une valeur d'essai. Pour chaque page, le script
affiche le code, le poids et le texte de la partie principale :

```
$ PYTHONPATH=. uv run python docs/executions/2026-12-23-page-des-reponses.py
```

## 1. La page vide

```
=== GET /reponses
HTTP 200, 3408 octets, 49 éléments, 0 script
Interroger les réponses des ministres
Posez une question. ParlIA répond seulement à partir des réponses déjà publiées
des ministres aux questions écrites du Sénat, et montre ses sources.
Votre question
Entre 5 et 1500 caractères. La réponse prend quelques secondes.
20 questions par heure au plus.
Votre question est envoyée à Mistral AI, qui la traite dans l'Union
européenne et l'AELE (Association européenne de libre-échange) : n'y écrivez aucune donnée personnelle.
Chercher une réponse
Pour essayer
Un clic sur une de ces questions l'envoie.
Fermeture des maternités en zone rurale
Comment lutter contre les déserts médicaux ?
Que fait l'éducation nationale contre le harcèlement scolaire ?
```

## 2. Une question dans le sujet

```
=== POST /reponses · Fermeture des maternités en zone rurale
HTTP 200, 5327 octets, 56 éléments, 0 script
Interroger les réponses des ministres
Posez une question. ParlIA répond seulement à partir des réponses déjà publiées
des ministres aux questions écrites du Sénat, et montre ses sources.
Votre question
Fermeture des maternités en zone rurale
Entre 5 et 1500 caractères. La réponse prend quelques secondes.
20 questions par heure au plus.
Votre question est envoyée à Mistral AI, qui la traite dans l'Union
européenne et l'AELE (Association européenne de libre-échange) : n'y écrivez aucune donnée personnelle.
Chercher une réponse
La réponse
Voici les éléments de réponse du Gouvernement concernant la fermeture des maternités en zone rurale, extraits des échanges au Sénat :
- En 2019, le ministère a indiqué vouloir renforcer l'accompagnement des femmes enceintes en zone rurale via des centres périnataux de proximité et améliorer l'accès aux transports ou à l'hébergement pour les accouchements [SEQ190309589].
- En 2023, le Gouvernement a précisé que le rapport de l'Académie de médecine sur la fermeture de petites maternités n'engageait pas sa politique, et qu'il privilégiait la sécurité et la proximité sans objectif de fermeture systématique [SEQ230305832].
- En 2023, pour la maternité de Péronne, le ministère a évoqué des fermetures ponctuelles liées à des tensions de personnel, tout en assurant un suivi des grossesses et une orientation des patientes [SEQ230607131].
- En 2025, concernant Guingamp, le ministère a souligné les mesures pour revaloriser les métiers de santé et améliorer la formation, mais sans réponse spécifique sur la réouverture de la maternité [SEQ250504540].
Aucun extrait ne mentionne de mesures concrètes récentes pour éviter la fermeture des maternités en zone rurale ou des chiffres actualisés sur leur nombre.
Ce texte est écrit par une IA : vérifiez-le dans les sources.
Les sources
Les questions écrites lues pour répondre, de la plus proche à la moins proche.
SEQ190309589
· Conséquences des fermetures de maternités
Question : 21/03/2019.
Réponse : 22/08/2019.
SEQ230305832
· Avenir des petites maternités
Question : 16/03/2023.
Réponse : 18/05/2023.
SEQ230607131
· Inquiétude concernant la fermeture de la maternité de Péronne et d'autres maternités en France
Question : 08/06/2023.
Réponse : 06/07/2023.
SEQ250504540
· Suspension prolongée des accouchements à la maternité de Guingamp et inégalités d'accès aux soins en milieu rural
Question : 08/05/2025.
Réponse : 19/03/2026.
SEQ250203074
· Fermeture de classes dans la ruralité
Question : 06/02/2025.
Réponse : 30/10/2025.
```

Dans ce premier passage, les sources n'ont pas de lien : la base ne connaît pas
l'adresse de leurs pages. Je l'ai corrigé ensuite : la partie 10 montre la même
page, avec un lien par source.

## 3. Une question hors sujet

```
=== POST /reponses · Quelle est la recette de la tarte aux pommes ?
HTTP 200, 2512 octets, 36 éléments, 0 script
Interroger les réponses des ministres
Posez une question. ParlIA répond seulement à partir des réponses déjà publiées
des ministres aux questions écrites du Sénat, et montre ses sources.
Votre question
Quelle est la recette de la tarte aux pommes ?
Entre 5 et 1500 caractères. La réponse prend quelques secondes.
20 questions par heure au plus.
Votre question est envoyée à Mistral AI, qui la traite dans l'Union
européenne et l'AELE (Association européenne de libre-échange) : n'y écrivez aucune donnée personnelle.
Chercher une réponse
La réponse
Je ne sais pas : aucune question écrite du Sénat ayant reçu une réponse n'est assez proche de la vôtre.
```

Il n'y a pas de liste de sources.

## 4. Mistral en panne

```
=== POST /reponses · Mistral en panne
HTTP 503, 3548 octets, 50 éléments, 0 script
Interroger les réponses des ministres
Posez une question. ParlIA répond seulement à partir des réponses déjà publiées
des ministres aux questions écrites du Sénat, et montre ses sources.
Le service d'IA est indisponible. Réessayez dans un instant.
Votre question
Fermeture des maternités en zone rurale
Entre 5 et 1500 caractères. La réponse prend quelques secondes.
20 questions par heure au plus.
Votre question est envoyée à Mistral AI, qui la traite dans l'Union
européenne et l'AELE (Association européenne de libre-échange) : n'y écrivez aucune donnée personnelle.
Chercher une réponse
Pour essayer
Un clic sur une de ces questions l'envoie.
Fermeture des maternités en zone rurale
Comment lutter contre les déserts médicaux ?
Que fait l'éducation nationale contre le harcèlement scolaire ?
```

La page reste debout, la question reste dans le champ, et le code 503 est compté
par la surveillance.

## 5. La vingt et unième question en une heure

Un compte pose 20 questions par heure au plus (`commun/limite_de_questions.py`).
Les parties 2, 3 et 4 en ont déjà posé trois, avec le même compte. Le script en
pose dix-sept de plus, puis une vingt et unième :

```
Les 17 questions suivantes : 17 fois HTTP 200

=== POST /reponses · la 21e question
HTTP 429, 3547 octets, 50 éléments, 0 script
Interroger les réponses des ministres
Posez une question. ParlIA répond seulement à partir des réponses déjà publiées
des ministres aux questions écrites du Sénat, et montre ses sources.
Vous avez posé 20 questions en une heure. Réessayez plus tard.
Votre question
Fermeture des maternités en zone rurale
Entre 5 et 1500 caractères. La réponse prend quelques secondes.
20 questions par heure au plus.
Votre question est envoyée à Mistral AI, qui la traite dans l'Union
européenne et l'AELE (Association européenne de libre-échange) : n'y écrivez aucune donnée personnelle.
Chercher une réponse
Pour essayer
Un clic sur une de ces questions l'envoie.
Fermeture des maternités en zone rurale
Comment lutter contre les déserts médicaux ?
Que fait l'éducation nationale contre le harcèlement scolaire ?
```

Avant cette dernière question, le script remplace `repondre()` par une fonction
qui l'arrête en erreur. Il va jusqu'au bout : la question refusée n'est donc pas
partie chez Mistral. Elle reste dans le champ. Le retour après une heure est
vérifié avec une fausse horloge (`tests/test_reponses.py`,
`test_apres_une_heure_le_compte_peut_reposer`).

## 6. Le poids

Le poids de chaque page est dans les sorties ci-dessus. La feuille de style, la
seule autre requête :

```
style.css : 11162 octets
```

## 7. Le journal

Le journal de l'essai, d'abord pour les quatre premières pages :

```
2026-12-23 11:49:12,260 INFO application Application démarrée
2026-12-23 11:49:12,291 INFO httpx HTTP Request: GET http://127.0.0.1:8042/reponses "HTTP/1.1 200 OK"
2026-12-23 11:49:12,294 INFO httpx HTTP Request: POST http://127.0.0.1:8042/reponses "HTTP/1.1 200 OK"
2026-12-23 11:49:12,295 INFO httpx HTTP Request: POST http://127.0.0.1:8042/reponses "HTTP/1.1 200 OK"
2026-12-23 11:49:12,297 ERROR application Appel au service d'IA en erreur : Service d'IA injoignable : ConnectTimeout
2026-12-23 11:49:12,297 INFO httpx HTTP Request: POST http://127.0.0.1:8042/reponses "HTTP/1.1 503 Service Unavailable"
```

Puis 17 lignes `POST` avec « 200 OK », une par question acceptée, que je ne recopie
pas. Et la fin, avec la question refusée :

```
2026-12-23 11:49:12,319 WARNING application Question refusée : un compte a atteint la limite par heure
2026-12-23 11:49:12,319 INFO httpx HTTP Request: POST http://127.0.0.1:8042/reponses "HTTP/1.1 429 Too Many Requests"
2026-12-23 11:49:12,326 INFO httpx HTTP Request: GET http://127.0.0.1:8042/static/style.css "HTTP/1.1 200 OK"
```

Les lignes `httpx` viennent du client de test. La panne y est, avec le type
de l'erreur, et la question refusée aussi. Ni l'email, ni la question, ni la réponse
n'y sont.

## 8. L'image Docker

L'image est construite, puis essayée dans des conteneurs jetables, sans clé et sans
base. Les conteneurs et l'image sont ensuite effacés. D'abord, les droits et les
fichiers :

```
$ docker build -q -t parlia-reponses-essai .
$ docker run --rm --name parlia-reponses-essai-2 parlia-reponses-essai sh -c 'touch /app/x; ls -ld /app /app/resultats; ls /app/bloc2_service_ia'
touch: cannot touch '/app/x': Permission denied
drwxr-xr-x 1 root   root 18 Dec 23 10:12 /app
drwxr-xr-x 1 parlia root  0 Dec 23 10:12 /app/resultats
__init__.py
calculer_les_embeddings.py
client_mistral.py
configuration.py
consigne-reponse-v1.txt
consigne-v1.txt
etiqueter.py
mesurer.py
repondre.py
valider.py
verifier_l_acces.py
```

Ensuite, un petit programme importe l'application, lit la consigne et écrit une
ligne dans le fichier des appels :

```python
import os

os.environ["JWT_SECRET"] = "secret-d-essai-de-plus-de-32-caracteres"
from bloc2_service_ia import client_mistral, configuration
from bloc3_application import app

print(app.app.title, "importée ; clé :", repr(os.environ.get("MISTRAL_API_KEY", "")))
print(configuration.lire_la_consigne(configuration.FICHIER_CONSIGNE_REPONSE)[:58])
appel = client_mistral.Reponse("erreur", None, "", 0, 0, 0.1, "")
client_mistral.noter_l_appel("repondre", appel)
print(client_mistral.FICHIER_DES_APPELS.read_text())
```

```
ParlIA · application importée ; clé : ''
Tu aides une personne à savoir ce que le Gouvernement a dé
date,commande,adresse,modele,consigne,statut,duree_s,jetons_entree,jetons_sortie,cout_dollars,identifiant
2026-12-23T10:17:52,repondre,https://api.eu.mistral.ai/v1/chat/completions,mistral-small-2603,consigne-v1,erreur,0.1,0,0,0.000000,
```

Le programme du conteneur n'a pas le droit d'écrire dans `/app`. Or chaque appel à
Mistral écrit une ligne dans `resultats/appels-service-ia.csv`. Le `Dockerfile`
crée donc ce dossier et le donne à l'utilisateur `parlia`. Sans cela, chaque
question se serait terminée par une erreur 500.

## 9. Les tests

Le premier passage, avant la limite de 20 questions. Avec la base jetable de GitHub (postgres:18-alpine), dans le lancement
51307608435 de la chaîne :

```
$ uv run pytest --cov --cov-fail-under=80
TOTAL                                          1616     28    98%
Required test coverage of 80% reached. Total coverage: 98.27%
======================= 570 passed, 2 warnings in 40.64s =======================
```

Sans base, sur mon poste :

```
$ uv run pytest -q
530 passed, 40 skipped, 2 warnings in 18.59s
```

Avec la limite de 20 questions, dans le lancement 51313940830 de la chaîne :

```
$ uv run pytest --cov --cov-fail-under=80
TOTAL                                          1642     28    98%
Required test coverage of 80% reached. Total coverage: 98.29%
======================= 581 passed, 2 warnings in 40.58s =======================
```

Et sans base, sur mon poste :

```
$ uv run pytest -q
541 passed, 40 skipped, 2 warnings in 18.76s
```

## 10. Le lien de chaque source

La page demande de vérifier la réponse dans les sources. Or la base ne connaît
l'adresse d'une page du Sénat que pour les questions du fichier CSV, celles de
l'année en cours. Pour les autres, `adresse_au_senat()`
(`bloc2_service_ia/repondre.py`) la déduit maintenant de la référence.

Avant de l'écrire, j'ai vérifié la règle sur ma base, en lecture seule :

```sql
SELECT count(*) AS questions, count(url) AS avec_adresse FROM question;

SELECT count(*) AS sources_possibles, count(question.url) AS avec_adresse,
       count(*) FILTER (WHERE question.reference !~ '^SEQ[0-9]{9}$') AS autre_forme
FROM question
JOIN reponse ON reponse.reference = question.reference
JOIN embedding_question ON embedding_question.reference = question.reference;

SELECT nature, count(*) AS adresses, min(reference) AS exemple,
       count(*) FILTER (WHERE reference ~ '^SEQ[0-9]{9}$') AS neuf_chiffres,
       count(*) FILTER (WHERE url = 'http://www.senat.fr/questions/base/20'
           || substr(reference, 4, 2) || '/q' || reference || '.html') AS meme_adresse
FROM question WHERE url IS NOT NULL GROUP BY nature ORDER BY nature;
```

```
 questions | avec_adresse
-----------+--------------
     48653 |         4737

 sources_possibles | avec_adresse | autre_forme
-------------------+--------------+-------------
             32285 |         1706 |           0

 nature | adresses |   exemple    | neuf_chiffres | meme_adresse
--------+----------+--------------+---------------+--------------
 QE     |     3639 | SEQ251206930 |          3639 |         3639
 QG     |      507 | SEQ25120584G |             0 |          507
 QOSD   |      591 | SEQ25120830S |             0 |          591
```

- Une source possible est une question qui a une réponse et un vecteur. Il y en a
  32 285, et 1 706 seulement ont leur adresse en base. Toutes ont une référence
  faite de `SEQ` et de neuf chiffres : toutes ont donc maintenant un lien.
- Les 3 639 adresses connues de questions écrites (QE) sont exactement celles que
  la règle donne, à `http` ou `https` près.
- Les 1 098 autres sont celles de questions orales (QG et QOSD). Leur référence
  finit par une lettre. Aucune n'a de réponse dans ma base : elles ne servent donc
  pas de source.

J'ai aussi demandé au site du Sénat six adresses calculées, une fois chacune. Le
code de la page ne fait jamais cet appel :

```
2017/qSEQ170124579 200
2018/qSEQ180102700 200
2020/qSEQ200113677 200
2021/qSEQ211226064 200
2022/qSEQ220126072 200
2024/qSEQ240109638 200
```

La fin du script montre la page de la partie 2, avec une base simulée qui rend les
cinq questions sans adresse. Il en affiche les liens :

```
=== POST /reponses · le lien des sources
HTTP 200, 5998 octets, 61 éléments
Lire SEQ190309589 sur le site du Sénat
Lire SEQ230305832 sur le site du Sénat
Lire SEQ230607131 sur le site du Sénat
Lire SEQ250504540 sur le site du Sénat
Lire SEQ250203074 sur le site du Sénat
https://www.senat.fr/questions/base/2019/qSEQ190309589.html
https://www.senat.fr/questions/base/2023/qSEQ230305832.html
https://www.senat.fr/questions/base/2023/qSEQ230607131.html
https://www.senat.fr/questions/base/2025/qSEQ250504540.html
https://www.senat.fr/questions/base/2025/qSEQ250203074.html
```

Quinze tests de plus vérifient la fonction et la page. Avec la base jetable de
GitHub, dans le lancement 51318411123 de la chaîne :

```
$ uv run pytest --cov --cov-fail-under=80
TOTAL                                          1650     28    98%
Required test coverage of 80% reached. Total coverage: 98.30%
======================= 596 passed, 2 warnings in 36.32s =======================
```

Et sans base, sur mon poste :

```
$ uv run pytest -q
556 passed, 40 skipped, 2 warnings in 18.66s
```

## 11. L'essai réel du 23 décembre

Le même jour, une fois les liens ajoutés, j'ai posé deux vraies questions depuis la
page. L'application était lancée par `docker compose`, avec la clé de Mistral et ma
base complète (32 285 vecteurs). Ce qui suit est ce que j'ai vu dans le navigateur,
pas la sortie d'une commande.

**« Fermeture des maternités en zone rurale ».** La réponse est arrivée après 5 à
10 secondes. Elle a quatre points datés (2019, 2023, 2023 et 2025), chacun avec sa
référence entre crochets. Elle finit par : « Aucun extrait ne mentionne de mesures
concrètes récentes pour éviter spécifiquement la fermeture des maternités en zone
rurale. » Dessous, cinq sources, chacune avec ses dates et son lien vers le site du
Sénat :

- SEQ190309589
- SEQ230305832
- SEQ230607131
- SEQ250504540
- SEQ250203074

Quatre sources sur cinq parlent de maternités, comme à l'essai du 11 décembre. La
cinquième, « Fermeture de classes dans la ruralité », est hors sujet.

**La même question, une demi-heure plus tôt.** Je l'avais déjà posée avant l'ajout
des liens. La page avait montré les cinq mêmes sources, mais une réponse rédigée
autrement. Le texte varie donc d'un appel à l'autre ; les sources, elles, n'ont pas
changé.

**« Quelle est la meilleure recette de tarte aux pommes ? »** La page a répondu :
« Je ne sais pas : aucune question écrite du Sénat ayant reçu une réponse n'est assez
proche de la vôtre. » Elle n'a montré aucune liste de sources.

## Ce que l'essai ne couvre pas

- L'essai réel tient en deux questions différentes. Je n'ai relevé ni leur coût, ni la
  similarité des sources.
- Le temps d'attente dans le navigateur n'est pas mesuré précisément : 5 à
  10 secondes est un ordre de grandeur.
- La page n'a pas été écoutée avec un lecteur d'écran, ni essayée au clavier.
