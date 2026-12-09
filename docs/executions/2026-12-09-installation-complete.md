# L'installation complète rejouée depuis un clone neuf — 9 décembre 2026

## Ce que l'essai prouve

Quelqu'un qui clone le dépôt et suit la section « Lancer le projet » du README,
dans l'ordre, obtient les sept services en marche en treize minutes environ,
avec les vraies données du Sénat et un modèle entraîné. Une question posée dans
l'application rend trois portefeuilles. La mesure du modèle arrive dans
Prometheus et dans Grafana, et trois alertes sur quatre ont été vues sonner
pour de vrai : `ServiceArrete`, `ConfianceDuModeleBasse` et
`MinistereSansPortefeuille`.

- Commit : `c91af00` (`main` du 9 décembre 2026), dans un clone neuf
  (`git clone git@github.com:lougail/parlia-simple.git`).
- Poste : un Mac (Apple M3, macOS 27.2.1), Docker 29.8.2 fourni par OrbStack,
  Docker Compose 5.5.0, uv 0.9.27, Python 3.13.12.
- Les secrets de l'essai étaient tirés au hasard. Ils sont remplacés par `<…>`
  dans cette page, et leurs fichiers sont supprimés à la fin, avec la pile et
  ses volumes (partie 12).

## Les quatre changements faits pour l'essai

Les commandes sont celles du README, dans son ordre. Quatre choses changent, et
aucune ne vient d'une erreur du README. Les vrais écarts du README sont
rassemblés à la fin.

1. **Le fichier des secrets** porte un autre nom et reste hors du clone :
   `../essai-installation.env` au lieu de `.env`. Il contient les dix lignes du
   README, avec `MISTRAL_API_KEY` vide. `docker compose` le reçoit donc avec
   `--env-file`, et avec un nom de projet (`-p essai-installation`), pour que
   la pile d'essai ne se mêle pas aux autres conteneurs du poste.
2. **Le dump du Sénat** (`questions.sql`, 982 830 140 octets, le même fichier
   que le 8 décembre) est lu là où il est déjà sur le disque, noté
   `<dump>/questions.sql`, sans copie dans le clone.
3. **Le mot de passe du compte d'essai** est donné par un fichier, parce que
   l'essai tourne sans clavier. Python prévient qu'il ne peut pas masquer la
   saisie : cet avertissement n'apparaît pas dans un vrai terminal.
4. **Le port 8000 était déjà pris** sur le poste par un autre projet. La
   commande du README est passée sans erreur, mais `http://localhost:8000`
   ouvrait toujours l'autre projet (partie 3). L'API de données de l'essai est
   donc publiée sur le port 8010. Les six autres ports sont ceux du README.

## 1. Les durées

| Étape du README | Durée |
|---|---:|
| `uv sync` (paquets déjà dans le cache d'uv) | environ 5 s |
| `docker compose up -d db` (image déjà sur le poste) | environ 15 s |
| Rejouer `schema.sql` | 0,2 s |
| Créer le rôle `opendata` et la base `senat_source` | 0,2 s |
| Restaurer le dump du Sénat | 15,7 s |
| Collecte de la base du Sénat (52 462 questions) | 27,3 s |
| Collecte du fichier CSV (5 230 questions) | 10,1 s |
| Entraînement (35 989 exemples) | 77,2 s |
| Créer un compte | 0,9 s |
| `docker compose up -d --build` (les sept services) | 624,4 s |
| **Total** | **environ 13 min** (12 min 57 s en additionnant) |

Presque tout le temps de la dernière ligne est le téléchargement des
bibliothèques Python dans l'image : 619,7 secondes sur 624,4, avec la connexion
du jour. Sans la construction de l'image, tout le reste prend environ 2 min 30 s.

Les durées de `uv sync` et de `docker compose up -d db` ne sont pas dans les
sorties gardées (le script de lancement a écrit « 0 s ») : elles sont lues sur
les heures de début des commandes suivantes (09:30:47, 09:30:52 et 09:31:07).
De la première commande (09:30:47) à la fin du démarrage des sept conteneurs
(09:44:33), il s'écoule 13 min 46 s, pauses entre les commandes comprises.

## 2. Installer, collecter, entraîner

```
$ uv sync
Using CPython 3.13.12 interpreter at: ~/.local/share/mise/installs/python/3.13.12/bin/python3
Creating virtual environment at: .venv
Resolved 115 packages in 0.79ms
Installed 110 packages in 562ms
 + altair==6.4.0
 + annotated-doc==0.0.7
 + annotated-types==0.8.0
[… 104 lignes « + paquet==version » retirées …]
 + wcwidth==0.9.6
 + webencodings==0.6.1
 + websockets==17.4
```

```
$ docker compose -p essai-installation --env-file ../essai-installation.env up -d db
 Network essai-installation_default Creating 
 Network essai-installation_default Creating 
 Volume essai-installation_donnees_postgres Creating 
 Volume essai-installation_donnees_postgres Creating 
 Volume essai-installation_donnees_postgres Created 
 Volume essai-installation_donnees_postgres Created 
 Network essai-installation_default Created 
 Network essai-installation_default Created 
 Container essai-installation-db-1 Creating 
 Container essai-installation-db-1 Created 
 Container essai-installation-db-1 Starting 
 Container essai-installation-db-1 Started 
```

Le schéma est déjà créé au premier démarrage de la base. Le rejouer ne casse
rien, comme le dit le README :

```
$ docker compose -p essai-installation --env-file ../essai-installation.env exec -T db psql -U parlia -d parlia < bloc1_donnees/schema.sql
CREATE TABLE
NOTICE:  relation "ministere" already exists, skipping
NOTICE:  relation "question" already exists, skipping
CREATE TABLE
NOTICE:  column "texte" of relation "question" already exists, skipping
ALTER TABLE
NOTICE:  relation "question_date_idx" already exists, skipping
CREATE INDEX
CREATE TABLE
NOTICE:  relation "proposition_service_ia" already exists, skipping
```

```
$ docker compose -p essai-installation --env-file ../essai-installation.env exec -T db psql -U parlia -d parlia -c "CREATE ROLE opendata" -c "CREATE DATABASE senat_source"
CREATE ROLE
CREATE DATABASE
```

```
$ docker compose -p essai-installation --env-file ../essai-installation.env exec -T db psql -U parlia -d senat_source -q < <dump>/questions.sql
ERROR:  role "postgres" does not exist
ERROR:  role "postgres" does not exist
```

Les deux erreurs viennent de droits donnés à un rôle `postgres` absent : elles
ne changent rien aux données (`docs/collecte-et-nettoyage.md`). Le README ne
les annonçait pas : c'est corrigé dans la même pull request.

```
$ uv run --env-file ../essai-installation.env python -m bloc1_donnees.collecte_base_senat
2026-12-09 09:31:40,566 INFO collecte_base_senat 5000 questions rangées
2026-12-09 09:31:42,467 INFO collecte_base_senat 10000 questions rangées
2026-12-09 09:31:44,492 INFO collecte_base_senat 15000 questions rangées
2026-12-09 09:31:46,198 INFO collecte_base_senat 20000 questions rangées
2026-12-09 09:31:47,750 INFO collecte_base_senat 25000 questions rangées
2026-12-09 09:31:49,099 INFO collecte_base_senat 30000 questions rangées
2026-12-09 09:31:50,896 INFO collecte_base_senat 35000 questions rangées
2026-12-09 09:31:53,202 INFO collecte_base_senat 40000 questions rangées
2026-12-09 09:31:54,987 INFO collecte_base_senat 45000 questions rangées
2026-12-09 09:31:56,985 INFO collecte_base_senat 50000 questions rangées
2026-12-09 09:31:57,811 INFO collecte_base_senat 52462 questions rangées
2026-12-09 09:31:57,815 INFO collecte_base_senat Terminé : 52462 questions de la base du Sénat rangées dans ParlIA
```

```
$ uv run --env-file ../essai-installation.env python -m bloc1_donnees.collecte
2026-12-09 09:31:59,128 INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-09 09:32:06,256 INFO collecte 5230 questions après nettoyage
2026-12-09 09:32:07,934 INFO collecte 5230 questions rangées dans la base
```

```
$ uv run --env-file ../essai-installation.env python -m bloc2_modele.entrainer
2026-12-09 09:32:24,078 INFO entrainer 35989 exemples, 24 périmètres
2026-12-09 09:33:28,454 INFO entrainer Scores : {'exemples_appris': 28791, 'exemples_test': 7198, 'perimetres': 24, 'exactitude': 0.731, 'exactitude_top_3': 0.936, 'f1_macro': 0.688, 'confiance_moyenne': 0.436}
```

```
$ cat modele/scores.json
{
  "exemples_appris": 28791,
  "exemples_test": 7198,
  "perimetres": 24,
  "exactitude": 0.731,
  "exactitude_top_3": 0.936,
  "f1_macro": 0.688,
  "confiance_moyenne": 0.436
}
```

Le modèle complet : 73 sur 100 au premier rang, 94 sur 100 dans les trois
propositions, F1 macro 0,69. Le README donne 74, 94 et 0,71 pour l'entraînement
du 8 décembre (0,737, 0,937 et 0,707). L'écart vient du tirage : le fichier du
jour apporte deux exemples de plus (35 989 au lieu de 35 987), et le découpage
80/20 ne range plus les mêmes questions dans le jeu de test.

```
$ uv run --env-file ../essai-installation.env python -m bloc3_application.comptes essai@exemple.fr < <fichier du mot de passe d'essai>
~/.local/share/mise/installs/python/3.13.12/lib/python3.13/getpass.py:90: GetPassWarning: Can not control echo on the terminal.
  passwd = fallback_getpass(prompt, stream)
Warning: Password input may be echoed.
Mot de passe (12 caractères au moins) : 
Compte créé : essai@exemple.fr
```

## 3. Lancer les sept services

```
$ docker compose -p essai-installation --env-file ../essai-installation.env up -d --build
 Image essai-installation-api-donnees Building
 Image essai-installation-api-modele Building
 Image essai-installation-prototype Building
 Image essai-installation-application Building
#7 [application stage-0  1/10] FROM docker.io/library/python:3.13-slim
#9 [prototype stage-0  2/10] COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
#10 [prototype stage-0  3/10] WORKDIR /app
#11 [prototype stage-0  4/10] COPY pyproject.toml uv.lock ./
#12 [prototype stage-0  5/10] RUN uv sync --frozen --no-dev
#12 0.412 Using CPython 3.13.18 interpreter at: /usr/local/bin/python3
#12 0.412 Creating virtual environment at: .venv
#12 1.620 Downloading scikit-learn (8.4MiB)
#12 1.623 Downloading pandas (10.9MiB)
#12 1.635 Downloading scipy (32.4MiB)
#12 1.637 Downloading pydantic-core (2.0MiB)
#12 1.641 Downloading pyarrow (49.4MiB)
#12 1.693 Downloading numpy (14.6MiB)
#12 1.694 Downloading psycopg-binary (3.9MiB)
#12 1.698 Downloading pydeck (10.9MiB)
#12 1.701 Downloading streamlit (10.9MiB)
#12 1.702 Downloading pillow (6.2MiB)
#12 132.5  Downloaded pydantic-core
#12 191.2  Downloaded psycopg-binary
#12 276.6  Downloaded pillow
#12 346.8  Downloaded scikit-learn
#12 418.2  Downloaded pandas
#12 424.0  Downloaded streamlit
#12 431.3  Downloaded pydeck
#12 473.0  Downloaded numpy
#12 576.6  Downloaded scipy
#12 619.3  Downloaded pyarrow
#12 619.5 Installed 52 packages in 223ms
#12 DONE 619.7s
#13 [api-donnees stage-0  6/10] COPY commun ./commun
#14 [application stage-0  7/10] COPY bloc1_donnees ./bloc1_donnees
#15 [api-donnees stage-0  8/10] COPY bloc2_modele ./bloc2_modele
#16 [api-donnees stage-0  9/10] COPY bloc3_application ./bloc3_application
#17 [prototype stage-0 10/10] RUN useradd --create-home parlia
 Image essai-installation-api-modele Built
 Image essai-installation-prototype Built
 Image essai-installation-api-donnees Built
 Image essai-installation-application Built
 Container essai-installation-db-1 Running
 Container essai-installation-api-modele-1 Creating
 Container essai-installation-api-donnees-1 Creating
 Container essai-installation-prometheus-1 Creating
 Container essai-installation-api-donnees-1 Created
 Container essai-installation-api-modele-1 Created
 Container essai-installation-prototype-1 Creating
 Container essai-installation-application-1 Creating
 Container essai-installation-prometheus-1 Created
 Container essai-installation-grafana-1 Creating
 Container essai-installation-prototype-1 Created
 Container essai-installation-application-1 Created
 Container essai-installation-grafana-1 Created
 Container essai-installation-db-1 Waiting
 Container essai-installation-api-modele-1 Starting
 Container essai-installation-prometheus-1 Starting
 Container essai-installation-api-modele-1 Started
 Container essai-installation-db-1 Waiting
 Container essai-installation-prototype-1 Starting
 Container essai-installation-prometheus-1 Started
 Container essai-installation-grafana-1 Starting
 Container essai-installation-grafana-1 Started
 Container essai-installation-prototype-1 Started
 Container essai-installation-db-1 Healthy
 Container essai-installation-api-donnees-1 Starting
 Container essai-installation-db-1 Healthy
 Container essai-installation-application-1 Starting
 Container essai-installation-api-donnees-1 Started
 Container essai-installation-application-1 Started
```

(La sortie de la construction est raccourcie : il reste l'étape longue, le
téléchargement des bibliothèques, et le démarrage des conteneurs.)

La commande finit sans erreur, et les sept conteneurs tournent. Mais le port
8000 du poste appartient à un autre programme, et OrbStack ne le signale pas :

```
$ lsof -nP -iTCP:8000 -sTCP:LISTEN
COMMAND     PID  USER   FD   TYPE  DEVICE SIZE/OFF NODE NAME
python3.1 73057   <…>    6u  IPv4     <…>      0t0  TCP 127.0.0.1:8000 (LISTEN)
$ curl -s localhost:8000/openapi.json | python3 -c "import sys, json; print(json.load(sys.stdin)['info']['title'])"
ParlIA Mini — données
```

`localhost:8000` ouvre donc l'API d'un autre projet, pas celle de la pile
d'essai. Sans rien arrêter sur le poste, l'API de données de l'essai est
publiée sur le port 8010, par un petit fichier ajouté à la commande :

```
$ cat ../port-8010.yml
services:
  api-donnees:
    ports: !override
      - "127.0.0.1:8010:8000"
```

```
$ docker compose -p essai-installation --env-file ../essai-installation.env -f docker-compose.yml -f ../port-8010.yml up -d api-donnees
 Container essai-installation-db-1 Running 
 Container essai-installation-api-donnees-1 Recreate 
 Container essai-installation-api-donnees-1 Recreated 
 Container essai-installation-db-1 Waiting 
 Container essai-installation-db-1 Healthy 
 Container essai-installation-api-donnees-1 Starting 
 Container essai-installation-api-donnees-1 Started 
```

Ce qu'il faut retenir pour le README : avant l'étape 3, vérifier que les sept
ports sont libres. C'est ajouté dans la même pull request.

## 4. Les sept services répondent

Un script d'essai appelle chaque service avec le compte de service lu dans le
fichier des secrets. Le septième service, la base, est « Healthy » dans la sortie
du démarrage, et l'API de données, qui s'y connecte, répond.

```
== Les pages de santé ==
  API de données  /sante  code 200  {"statut":"ok"}
  API du modèle   /sante  code 200  {"statut":"ok","modele_charge":true}
  Application     /sante  code 200  {"statut":"ok"}
== Les pages ==
  API de données /docs     code 200
  API du modèle /docs      code 200
  Prototype Streamlit      code 200
  Application /connexion   code 200
  Prometheus /-/ready      code 200
  Grafana /api/health      code 200
== API de données : sans jeton, puis avec ==
  GET /questions sans jeton : code 401
  POST /token : code 200
  GET /questions?limite=2 avec jeton : code 200
[
  {
    "reference": "SEQ261211051",
    "titre": "risques liés aux jeux-concours faisant appel à des SMS ou à appels téléphoniques surtaxés",
    "date_publication": "2026-12-03",
    "ministere_reponse": null,
    "perimetre": null
  },
  {
    "reference": "SEQ261211052",
    "titre": "Situation des infirmiers scolaires de l'enseignement agricole",
    "date_publication": "2026-12-03",
    "ministere_reponse": null,
    "perimetre": null
  }
]
== API du modèle : sans jeton, puis avec ==
  POST /predire sans jeton : code 401
  POST /token : code 200
  POST /predire avec jeton : code 200
{
  "propositions": [
    {
      "perimetre": "Intérieur",
      "score": 0.527
    },
    {
      "perimetre": "Territoires et décentralisation",
      "score": 0.196
    },
    {
      "perimetre": "Comptes publics",
      "score": 0.032
    }
  ]
}
== Prometheus : les cibles ==
  api-donnees up
  api-modele up
  application up
== Prometheus : les règles d'alerte ==
  ServiceArrete inactive ok
  ErreursServeur inactive ok
  ConfianceDuModeleBasse inactive ok
  MinistereSansPortefeuille inactive ok
== Grafana : santé, source et tableau de bord ==
  santé : ok · version 13.3.2
  source : Prometheus http://prometheus:9090
  tableau : ParlIA · surveillance (dossier ParlIA, uid parlia), 7 panneaux
    - Services en marche (1 = oui, 0 = non)
    - Requêtes par seconde, par service
    - Temps de réponse, 95e centile (secondes)
    - Erreurs 5xx par seconde
    - Modèle : score moyen du premier ministère proposé
    - Modèle : prédictions par ministère proposé
    - Données : ministères sans portefeuille (0 attendu)
```

## 5. Onze questions dans l'application

Le script `poser.py` (recopié en annexe) se connecte avec le compte d'essai et
envoie le formulaire de la page d'accueil, comme le fait le navigateur. Les
titres et les textes sont écrits pour l'essai, sans nom de personne.

```
$ uv run python <essai>/outils/poser.py 1 12
connexion : code 303

Fermeture de classes dans les écoles rurales  (avec texte) -> code 200
    95 %  Éducation nationale
     1 %  Territoires et décentralisation
     0 %  Intérieur

Désertification médicale et accès aux soins  (avec texte) -> code 200
    70 %  Santé, familles et autonomie
     4 %  Intérieur
     3 %  Territoires et décentralisation

Prix du lait payé aux éleveurs  (titre seul) -> code 200
    32 %  Agriculture et alimentation
     6 %  Territoires et décentralisation
     6 %  Intérieur

Délais de délivrance des titres d'identité  (titre seul) -> code 200
    75 %  Intérieur
     4 %  Justice
     3 %  Europe et affaires étrangères

Rénovation énergétique des logements anciens  (avec texte) -> code 200
    90 %  Logement et ville
     2 %  Industrie et énergie
     1 %  Transition écologique

Couverture mobile des zones blanches  (titre seul) -> code 200
    82 %  Numérique et intelligence artificielle
     3 %  Territoires et décentralisation
     2 %  Industrie et énergie

Situation des sapeurs-pompiers volontaires  (avec texte) -> code 200
    60 %  Intérieur
    13 %  Travail et solidarités
     4 %  Armées et anciens combattants

Dotation globale de fonctionnement des petites communes  (titre seul) -> code 200
    75 %  Territoires et décentralisation
     7 %  Comptes publics
     5 %  Intérieur

Entretien des petites lignes ferroviaires  (avec texte) -> code 200
    60 %  Transports
     6 %  Territoires et décentralisation
     3 %  Transition écologique

Reconnaissance des aidants familiaux  (titre seul) -> code 200
    17 %  Santé, familles et autonomie
     9 %  Intérieur
     7 %  Justice

Lutte contre les dépôts sauvages de déchets  (avec texte) -> code 200
    53 %  Transition écologique
    11 %  Territoires et décentralisation
     5 %  Intérieur

11 questions posées
```

Une douzième question est posée dans le navigateur, pour la capture d'écran de
la page d'accueil : « Effectifs de la gendarmerie dans les communes rurales »,
avec son texte, rend Intérieur (54 %), Territoires et décentralisation (9 %) et
Comptes publics (4 %).

## 6. La mesure du modèle arrive dans Prometheus

À ce moment, l'API du modèle a répondu quatorze fois : les douze questions de
l'application, et deux appels directs à `POST /predire` (le script de la
partie 4, et l'essai dans la page `/docs`).

```
heure : 2026-12-09 09:47:33

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_count'
  14  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_sum'
  8.69  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_sum / parlia_confiance_count'
  0.6207  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=rate(parlia_confiance_sum[15m]) / rate(parlia_confiance_count[15m])'
  0.6207  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=rate(parlia_confiance_sum[1h]) / rate(parlia_confiance_count[1h])'
  0.6207  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=sum(parlia_predictions_total)'
  14  

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=sum by (perimetre) (parlia_predictions_total)'
  5  Intérieur
  2  Santé, familles et autonomie
  1  Éducation nationale
  1  Agriculture et alimentation
  1  Logement et ville
  1  Numérique et intelligence artificielle
  1  Territoires et décentralisation
  1  Transports
  1  Transition écologique
```

Prometheus a compté les 14 prédictions, et le score moyen du premier
portefeuille proposé vaut 0,62. C'est au-dessus du 0,436 mesuré à
l'entraînement, parce que les titres de l'essai sont simples et que douze
questions sont peu. Le tableau de bord Grafana affiche les mêmes valeurs
(capture `grafana-tableau.png` du rapport E3).

## 7. L'alerte `ServiceArrete` sonne

L'API du modèle est arrêtée 90 secondes. Pendant l'arrêt, le petit modèle de la
partie 8 est mis dans `modele/` pour être chargé au redémarrage (cette copie
n'est pas dans les sorties gardées ; son effet l'est, partie 8).

```
$ date '+%H:%M:%S'
$ curl -s 'localhost:9090/api/v1/rules?type=alert' | python3 -c "import sys, json; d = json.load(sys.stdin); [print(r['name'], r['state'], r.get('health')) for g in d['data']['groups'] for r in g['rules']]"
$ docker compose -p essai-installation […] stop api-modele
$ date '+%H:%M:%S'
$ sleep 90
$ date '+%H:%M:%S'
$ curl -s 'localhost:9090/api/v1/rules?type=alert' | python3 -c "[…]"
$ curl -s localhost:9090/api/v1/alerts | python3 -m json.tool
$ docker compose -p essai-installation […] start api-modele
$ date '+%H:%M:%S'
```

```
09:49:22
ServiceArrete inactive ok
ErreursServeur inactive ok
ConfianceDuModeleBasse inactive ok
MinistereSansPortefeuille inactive ok
 Container essai-installation-api-modele-1 Stopping 
 Container essai-installation-api-modele-1 Stopped 
09:49:23
09:50:53
ServiceArrete firing ok
ErreursServeur inactive ok
ConfianceDuModeleBasse inactive ok
MinistereSansPortefeuille inactive ok
{
    "status": "success",
    "data": {
        "alerts": [
            {
                "labels": {
                    "alertname": "ServiceArrete",
                    "gravite": "critique",
                    "instance": "api-modele:8001",
                    "job": "api-modele"
                },
                "annotations": {
                    "resume": "Le service api-modele ne r\u00e9pond plus depuis 1 minute."
                },
                "state": "firing",
                "activeAt": "2026-12-09T08:49:40.564709465Z",
                "value": "0e+00"
            }
        ]
    }
}
 Container essai-installation-api-modele-1 Starting 
 Container essai-installation-api-modele-1 Started 
09:50:53
```

Quatre règles chargées, toutes « inactive » avant l'arrêt. Une minute et demie
après, `ServiceArrete` est « firing » pour `api-modele`. (`activeAt` est en
heure universelle : 08:49:40 est 09:49:40 à Paris.)

## 8. L'alerte `ConfianceDuModeleBasse` sonne

Pour faire baisser le score moyen, l'API du modèle sert un modèle volontairement
faible : celui de la chaîne GitHub, entraîné sur le seul fichier CSV (un an de
titres, sans texte). Il est fabriqué à part, dans une copie du clone et avec une
base à part, pour ne pas toucher au modèle complet :

```
2026-12-09 09:38:31,269 INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-09 09:38:44,089 INFO collecte 5230 questions après nettoyage
2026-12-09 09:38:45,663 INFO collecte 5230 questions rangées dans la base
uv run --env-file ../petit-modele.env python -m bloc1_donnees.collecte  1.15s user 0.28s system 9% cpu 15.738 total
```

```
2026-12-09 09:38:48,366 INFO entrainer 1981 exemples, 22 périmètres
2026-12-09 09:38:48,569 INFO entrainer Scores : {'exemples_appris': 1584, 'exemples_test': 397, 'perimetres': 22, 'exactitude': 0.562, 'exactitude_top_3': 0.743, 'f1_macro': 0.507, 'confiance_moyenne': 0.152}
uv run --env-file ../petit-modele.env python -m bloc2_modele.entrainer  2.40s user 0.21s system 88% cpu 2.954 total
```

Son score moyen à l'entraînement est 0,152, sous le seuil de 0,20 de l'alerte.
Il propose 22 portefeuilles au lieu de 24. Une fois l'API du modèle redémarrée
avec lui, les douze questions de l'essai sont posées une fois avec leur détail,
puis quarante fois de suite :

```
$ uv run python <essai>/outils/poser.py 0 12
$ uv run python <essai>/outils/poser.py 0 12 40
```

```
09:50:58
connexion : code 303

Effectifs de la gendarmerie dans les communes rurales  (avec texte) -> code 200
    11 %  Intérieur
     8 %  Transports
     7 %  Territoires et décentralisation

Fermeture de classes dans les écoles rurales  (avec texte) -> code 200
    21 %  Éducation nationale
     6 %  Armées et anciens combattants
     5 %  Transports

Désertification médicale et accès aux soins  (avec texte) -> code 200
    10 %  Santé, familles et autonomie
     8 %  Économie, finances et entreprises
     7 %  Culture

Prix du lait payé aux éleveurs  (titre seul) -> code 200
    10 %  Industrie et énergie
     7 %  Santé, familles et autonomie
     6 %  Mer et pêche

Délais de délivrance des titres d'identité  (titre seul) -> code 200
     9 %  Intérieur
     6 %  Numérique et intelligence artificielle
     6 %  Justice

Rénovation énergétique des logements anciens  (avec texte) -> code 200
    24 %  Logement et ville
     6 %  Économie, finances et entreprises
     6 %  Transports

Couverture mobile des zones blanches  (titre seul) -> code 200
    12 %  Culture
     8 %  Numérique et intelligence artificielle
     6 %  Mer et pêche

Situation des sapeurs-pompiers volontaires  (avec texte) -> code 200
     8 %  Intérieur
     6 %  Europe et affaires étrangères
     6 %  Territoires et décentralisation

Dotation globale de fonctionnement des petites communes  (titre seul) -> code 200
    13 %  Territoires et décentralisation
     7 %  Comptes publics
     6 %  Économie, finances et entreprises

Entretien des petites lignes ferroviaires  (avec texte) -> code 200
    13 %  Transports
     6 %  Territoires et décentralisation
     6 %  Comptes publics

Reconnaissance des aidants familiaux  (titre seul) -> code 200
    12 %  Armées et anciens combattants
     7 %  Enseignement supérieur et recherche
     7 %  Justice

Lutte contre les dépôts sauvages de déchets  (avec texte) -> code 200
    10 %  Transition écologique
     8 %  Justice
     8 %  Transports

12 questions posées
connexion : code 303

480 questions posées
09:51:06
```

Trente secondes plus tard, la mesure a baissé et l'alerte attend ses dix
minutes (« pending ») :

```
heure : 2026-12-09 09:51:32

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_count'
  516  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_sum'
  65.53  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_sum / parlia_confiance_count'
  0.127  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=rate(parlia_confiance_sum[15m]) / rate(parlia_confiance_count[15m])'
  0.127  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=rate(parlia_confiance_sum[1h]) / rate(parlia_confiance_count[1h])'
  0.127  api-modele
ServiceArrete inactive ok
ErreursServeur inactive ok
ConfianceDuModeleBasse pending ok
MinistereSansPortefeuille inactive ok
{
    "status": "success",
    "data": {
        "alerts": [
            {
                "labels": {
                    "alertname": "ConfianceDuModeleBasse",
                    "gravite": "moyenne",
                    "instance": "api-modele:8001",
                    "job": "api-modele"
                },
                "annotations": {
                    "resume": "Le score moyen du mod\u00e8le est sous 0,20 depuis 10 minutes."
                },
                "state": "pending",
                "activeAt": "2026-12-09T08:51:25.564709465Z",
                "value": "1.2700000000000028e-01"
            }
        ]
    }
}
```

Puis, dix minutes plus tard, l'alerte sonne :

```
heure : 2026-12-09 10:01:28

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_count'
  972  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_sum'
  123.4  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_sum / parlia_confiance_count'
  0.127  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=rate(parlia_confiance_sum[15m]) / rate(parlia_confiance_count[15m])'
  0.1204  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=rate(parlia_confiance_sum[1h]) / rate(parlia_confiance_count[1h])'
  0.127  api-modele

$ regles
ServiceArrete inactive ok
ErreursServeur inactive ok
ConfianceDuModeleBasse firing ok
MinistereSansPortefeuille inactive ok

$ curl -s localhost:9090/api/v1/alerts | python3 -m json.tool
{
    "status": "success",
    "data": {
        "alerts": [
            {
                "labels": {
                    "alertname": "ConfianceDuModeleBasse",
                    "gravite": "moyenne",
                    "instance": "api-modele:8001",
                    "job": "api-modele"
                },
                "annotations": {
                    "resume": "Le score moyen du mod\u00e8le est sous 0,20 depuis 10 minutes."
                },
                "state": "firing",
                "activeAt": "2026-12-09T08:51:25.564709465Z",
                "value": "1.2699999999999964e-01"
            }
        ]
    }
}
```

`ConfianceDuModeleBasse` est « firing » : elle était « pending » à 08:51:25
(heure universelle), et la capture de Prometheus la montre active depuis 10 min
15 s, comme l'écrit `monitoring/alertes.yml` (`for: 10m`). Le score moyen de
l'heure vaut 0,127.

Le retour à la normale : le modèle complet est remis dans `modele/`, l'API du
modèle est redémarrée (`docker compose restart api-modele`, comme le dit le
README), et 480 questions sont reposées. Le score moyen de l'heure repasse à
0,29, au-dessus de 0,20 : l'alerte redevient « inactive ».

```
$ cp <essai>/modele-complet/modele.joblib <essai>/modele-complet/scores.json modele/
$ docker compose -p essai-installation […] restart api-modele
 Container essai-installation-api-modele-1 Restarting 
 Container essai-installation-api-modele-1 Started 
$ docker logs essai-installation-api-modele-1 | grep "Modèle chargé" | tail -1
2026-12-09 09:02:08,102 INFO api_modele Modèle chargé : modele/modele.joblib, 24 portefeuilles
$ uv run python <essai>/outils/poser.py 0 12 40
connexion : code 303

480 questions posées
heure : 2026-12-09 10:02:53

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_count'
  480  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_sum'
  305.4  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=parlia_confiance_sum / parlia_confiance_count'
  0.6363  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=rate(parlia_confiance_sum[15m]) / rate(parlia_confiance_count[15m])'
  0.2895  api-modele

$ curl -s localhost:9090/api/v1/query --data-urlencode 'query=rate(parlia_confiance_sum[1h]) / rate(parlia_confiance_count[1h])'
  0.2926  api-modele

$ curl -s localhost:9090/api/v1/rules?type=alert | python3 -c "[…]"
ServiceArrete inactive ok
ErreursServeur inactive ok
ConfianceDuModeleBasse inactive ok
MinistereSansPortefeuille inactive ok
$ curl -s localhost:9090/api/v1/alerts
{"status":"success","data":{"alerts":[]}}code de sortie 0 ; duree 50.8 s
```

## 9. L'alerte `MinistereSansPortefeuille` sonne

Une question d'essai est rangée par la vraie fonction de la collecte
(`collecte.charger`), avec un ministère inventé, absent de `perimetres.csv`,
comme au lendemain d'un remaniement.

```
$ date +%H:%M:%S
10:03:02
$ PYTHONPATH=. uv run --env-file ../essai-installation.env python <essai>/outils/reproduire.py
2026-12-09 10:03:03,329 WARNING collecte 1 ministère(s) sans portefeuille, à ajouter dans perimetres.csv : Ministère d'essai, sans portefeuille
questions rangées : 1
$ sleep 100 ; date +%H:%M:%S
10:04:43
$ curl -s localhost:8010/metrics | grep ^parlia_ministeres
parlia_ministeres_sans_perimetre 1.0
$ curl -s localhost:9090/api/v1/rules?type=alert | python3 -c "[…]"
ServiceArrete inactive ok
ErreursServeur inactive ok
ConfianceDuModeleBasse inactive ok
MinistereSansPortefeuille firing ok
$ curl -s localhost:9090/api/v1/alerts | python3 -m json.tool
{
    "status": "success",
    "data": {
        "alerts": [
            {
                "labels": {
                    "alertname": "MinistereSansPortefeuille",
                    "gravite": "moyenne",
                    "instance": "api-donnees:8000",
                    "job": "api-donnees"
                },
                "annotations": {
                    "resume": "1 minist\u00e8re(s) sans portefeuille : les ajouter dans perimetres.csv, puis relancer la collecte."
                },
                "state": "firing",
                "activeAt": "2026-12-09T09:03:25.564709465Z",
                "value": "1e+00"
            }
        ]
    }
}
$ docker compose -p essai-installation […] exec -T db psql -U parlia -d parlia < <essai>/outils/nettoyer-ministere.sql
DELETE 1
DELETE 1
 ministeres_sans_portefeuille 
------------------------------
                            0
(1 row)

$ sleep 35 ; curl -s localhost:8010/metrics | grep ^parlia_ministeres
parlia_ministeres_sans_perimetre 0.0
$ curl -s localhost:9090/api/v1/rules?type=alert | python3 -c "[…]"
ServiceArrete inactive ok
ErreursServeur inactive ok
ConfianceDuModeleBasse inactive ok
MinistereSansPortefeuille inactive ok
$ curl -s localhost:9090/api/v1/alerts
{"status":"success","data":{"alerts":[]}}
```

## 10. Les tests du modèle et du jeton

```
$ uv run pytest tests/test_modele.py tests/test_securite.py -v
============================= test session starts ==============================
platform darwin -- Python 3.13.12, pytest-9.2.0, pluggy-1.7.0 -- /private/tmp/claude-502/s/989477172088/scratchpad/essai/parlia-simple/.venv/bin/python
cachedir: .pytest_cache
rootdir: /private/tmp/claude-502/s/989477172088/scratchpad/essai/parlia-simple
configfile: pyproject.toml
plugins: cov-7.1.0, platformdirs-4.14.9, anyio-4.16.0
collecting ... collected 27 items

tests/test_modele.py::test_garder_les_perimetres_frequents PASSED        [  3%]
tests/test_modele.py::test_entrainer_et_evaluer_rend_des_scores_entre_0_et_1 PASSED [  7%]
tests/test_modele.py::test_predire_sans_jeton_renvoie_401 PASSED         [ 11%]
tests/test_modele.py::test_predire_sans_modele_renvoie_503 PASSED        [ 14%]
tests/test_modele.py::test_predire_un_titre_trop_court_renvoie_422 PASSED [ 18%]
tests/test_modele.py::test_predire_sans_titre_renvoie_422 PASSED         [ 22%]
tests/test_modele.py::test_predire_rend_trois_propositions_triees PASSED [ 25%]
tests/test_modele.py::test_predire_avec_le_texte PASSED                  [ 29%]
tests/test_modele.py::test_predire_avec_un_texte_vide_ou_absent PASSED   [ 33%]
tests/test_modele.py::test_predire_un_texte_trop_long_renvoie_422 PASSED [ 37%]
tests/test_modele.py::test_lire_les_exemples_prepare_le_titre_et_le_texte PASSED [ 40%]
tests/test_modele.py::test_predire_compte_dans_metrics PASSED            [ 44%]
tests/test_modele.py::test_sante_dit_si_le_modele_est_charge PASSED      [ 48%]
tests/test_modele.py::test_predire_un_titre_trop_long_renvoie_422 PASSED [ 51%]
tests/test_modele.py::test_entrainer_sur_une_base_vide_s_arrete_avec_un_message PASSED [ 55%]
tests/test_modele.py::test_token_de_l_api_du_modele PASSED               [ 59%]
tests/test_securite.py::test_un_jeton_cree_se_relit PASSED               [ 62%]
tests/test_securite.py::test_un_jeton_expire_est_refuse PASSED           [ 66%]
tests/test_securite.py::test_un_jeton_signe_avec_un_autre_secret_est_refuse PASSED [ 70%]
tests/test_securite.py::test_un_jeton_abime_est_refuse PASSED            [ 74%]
tests/test_securite.py::test_memes_textes PASSED                         [ 77%]
tests/test_securite.py::test_token_avec_le_bon_mot_de_passe PASSED       [ 81%]
tests/test_securite.py::test_token_avec_un_mauvais_mot_de_passe PASSED   [ 85%]
tests/test_securite.py::test_token_sans_formulaire PASSED                [ 88%]
tests/test_securite.py::test_le_cookie_de_l_application_ne_sert_pas_pour_les_api PASSED [ 92%]
tests/test_securite.py::test_un_jeton_sans_date_d_expiration_est_refuse PASSED [ 96%]
tests/test_securite.py::test_un_jeton_sans_utilisateur_est_refuse PASSED [100%]

=============================== warnings summary ===============================
.venv/lib/python3.13/site-packages/fastapi/testclient.py:1
  /private/tmp/claude-502/s/989477172088/scratchpad/essai/parlia-simple/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

tests/test_modele.py::test_entrainer_et_evaluer_rend_des_scores_entre_0_et_1
  /private/tmp/claude-502/s/989477172088/scratchpad/essai/parlia-simple/.venv/lib/python3.13/site-packages/sklearn/metrics/_ranking.py:2221: UndefinedMetricWarning: 'k' (3) greater than or equal to 'n_classes' (3) will result in a perfect score and is therefore meaningless.
    warnings.warn(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 27 passed, 2 warnings in 2.49s ========================
```

## 11. Les lancements de la chaîne du modèle

```
$ gh run list --workflow=modele.yml --limit 10
completed	success	Merge pull request #5 from lougail/journaux-et-remaniement	Chaîne du modèle	main	push	48032827727	48s	2026-12-08T09:46:25Z
completed	success	Merge pull request #3 from lougail/chaine-du-modele	Chaîne du modèle	main	push	48032783249	44s	2026-12-08T09:46:09Z
completed	success	docs: make the monitoring and incident records match the code	Chaîne du modèle	journaux-et-remaniement	push	48029459415	44s	2026-12-08T09:26:43Z
completed	success	docs: correct the dump size, the frozen sync claim and the threshold'…	Chaîne du modèle	chaine-du-modele	push	48026528934	50s	2026-12-08T09:09:35Z
completed	failure	test(ci): force an impossible threshold to see the model chain refuse	Chaîne du modèle	essai-chaine-rouge	push	48025653190	53s	2026-12-08T09:04:25Z
completed	success	docs: explain the model chain's triggers, steps, thresholds and how t…	Chaîne du modèle	chaine-du-modele	push	48025592902	42s	2026-12-08T09:04:03Z
```

Six lancements, tous déclenchés par un envoi (`push`) : cinq verts, et un rouge
voulu, celui de la branche `essai-chaine-rouge`, qui force un seuil impossible.
Aucun lancement à la main ni par le calendrier à cette date.

## 12. Le ménage

```
$ docker compose -p essai-installation --env-file ../essai-installation.env -f docker-compose.yml -f ../port-8010.yml down -v --rmi local
 Container essai-installation-prototype-1 Removed 
 Container essai-installation-api-donnees-1 Removed 
 Container essai-installation-application-1 Removed 
 Container essai-installation-grafana-1 Removed 
 Container essai-installation-db-1 Removed 
 Container essai-installation-prometheus-1 Removed 
 Container essai-installation-api-modele-1 Removed 
 Image essai-installation-prototype:latest Removed 
 Image essai-installation-api-donnees:latest Removed 
 Image essai-installation-application:latest Removed 
 Image essai-installation-api-modele:latest Removed 
 Volume essai-installation_donnees_postgres Removed 
 Network essai-installation_default Removed 
$ rm ../essai-installation.env ../petit-modele.env ../compte-essai.txt
$ docker ps -a --format "{{.Names}}" | grep -c essai-installation
0
$ docker volume ls --format "{{.Name}}" | grep -c essai-installation
0
$ docker image ls --format "{{.Repository}}" | grep -c essai-installation
0
$ ls ../essai-installation.env ../petit-modele.env ../compte-essai.txt
"essai-installation.env": No such file or directory (os error 2)
"petit-modele.env": No such file or directory (os error 2)
"compte-essai.txt": No such file or directory (os error 2)
```

## Les écarts entre le README et la réalité, et ce que l'essai a appris

- Le README s'installe tel qu'il est écrit. Trois précisions lui manquaient, et
  sont ajoutées dans la même pull request : vérifier que les sept ports sont
  libres avant l'étape 3 ; les deux erreurs sans effet de la restauration du
  dump ; le mot de passe demandé au clavier à la création du compte.
- Quand un port est déjà pris, OrbStack lance quand même le conteneur, sans
  message : l'adresse du README ouvre alors l'autre programme.
- La première construction de l'image dépend de la connexion : dix minutes ce
  jour-là, pour 45 secondes sur GitHub (`docs/executions/2026-12-08-ci-cd.md`).
- Dans la page des alertes de Prometheus, le message d'une règle s'affiche avec
  son gabarit (`{{ $value }} ministère(s)…`) ; la valeur est dans la colonne
  « Value » et dans la réponse de `/api/v1/alerts`.
- Dans Grafana, les noms des portefeuilles se chevauchent sous les barres du
  panneau « prédictions par ministère proposé » dès qu'il y en a plus de cinq.
- Après un redémarrage de l'API du modèle, son compteur repart de zéro. Si le
  nouveau compteur dépasse l'ancien avant le passage suivant de Prometheus, les
  prédictions d'avant le redémarrage ne comptent plus dans la moyenne de
  l'heure. C'est probablement ce qui est arrivé ici (partie 8) : le score
  moyen de l'heure vaut 0,127, celui du petit modèle seul. Cette explication
  n'a pas été vérifiée.

## Ce qui n'a pas été fait

- L'alerte `ErreursServeur` n'a pas été provoquée : non fait.
- Le prototype Streamlit a été vu en marche (page de santé, code 200), pas
  utilisé : non fait.
- La clé du service d'IA (`MISTRAL_API_KEY`) était vide : le service
  d'IA n'a pas été essayé : non fait.
- Le dépôt GitHub n'a pas été relancé : les six lancements de la chaîne sont
  seulement lus (partie 11).

## Annexe : le script qui pose les questions

```python
"""Pose des questions dans l'application (http://localhost:8002), comme un utilisateur connecté.

usage : python poser.py <debut> <fin> [repetitions]
Le mot de passe du compte d'essai est lu dans un fichier, jamais affiché.
"""

import json, re, sys, html
from pathlib import Path
import requests

ICI = Path(__file__).parent
questions = json.loads((ICI / "questions.json").read_text())
debut, fin = int(sys.argv[1]), int(sys.argv[2])
repetitions = int(sys.argv[3]) if len(sys.argv) > 3 else 1
muet = repetitions > 1
s = requests.Session()
r = s.post(
    "http://localhost:8002/connexion",
    data={
        "email": "essai@exemple.fr",
        "mot_de_passe": (ICI.parent / "compte-essai.txt").read_text().strip(),
    },
    allow_redirects=False,
)
print("connexion : code", r.status_code)
n = 0
for _ in range(repetitions):
    for q in questions[debut:fin]:
        r = s.post("http://localhost:8002/", data=q)
        n += 1
        if muet:
            continue
        props = re.findall(
            r'<span class="perimetre">(.*?)</span>\s*<span class="score">(.*?)</span>', r.text, re.S
        )
        print(
            f"\n{q['titre']}"
            + ("  (avec texte)" if q["texte"] else "  (titre seul)")
            + f" -> code {r.status_code}"
        )
        for p, sc in props:
            print(f"   {sc.strip():>5}  {html.unescape(p.strip())}")
print(f"\n{n} questions posées")
```

