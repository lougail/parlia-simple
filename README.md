# ParlIA

Proposer le ministère compétent pour une question écrite du Sénat.

Un collaborateur de sénateur écrit le titre d'une question, et son texte s'il l'a.
L'application propose les trois ministères les plus probables, avec un score.
Il garde la décision. Les données sont publiques : les questions écrites publiées
par le Sénat depuis 2017, sous Licence Ouverte.

![Architecture de ParlIA en trois blocs](docs/architecture.png)

## Le projet, rangé comme la certification

| Bloc | Dossier | Ce qu'il fait | Fichiers à lire |
|---|---|---|---|
| 1 · Les données | `bloc1_donnees/` | Collecte des trois sources, base PostgreSQL, API de données | `collecte.py`, `collecte_base_senat.py`, `schema.sql`, `api_donnees.py` |
| 2 · Le modèle d'IA | `bloc2_modele/` | Préparation du texte, entraînement, API du modèle, prototype Streamlit | `preparer_texte.py`, `entrainer.py`, `api_modele.py`, `prototype_streamlit.py` |
| 3 · L'application | `bloc3_application/`, `monitoring/` | Application web, comptes, Prometheus, Grafana | `app.py`, `comptes.py`, `monitoring/alertes.yml` |
| Partagé | `commun/` | La connexion à la base, la sécurité JWT, le blocage des connexions, l'appel à l'API du modèle | `securite.py`, `blocage.py` |

## Documentation

Chaque document est dans `docs/`. Les sorties des essais qui les prouvent
sont dans `docs/executions/`, datées.

### Pour tout le projet

| Document | Ce qu'il couvre |
|---|---|
| [Le schéma d'architecture](docs/architecture.png) | Les trois blocs et leurs services, en une image |
| [Les flux de données](docs/flux-de-donnees.md) | Le chemin des données, des trois sources à l'application et à Grafana |
| [Les API](docs/api.md) | Chaque point d'entrée des trois services, l'authentification, des exemples réels |
| [Les schémas OpenAPI](docs/openapi/) | La description standard des trois services, produite par le code |
| [La revue de sécurité OWASP](docs/securite-owasp.md) | Les dix risques des API et les dix de l'application web, avec leurs preuves |
| [Le plan de tests](docs/plan-de-tests.md) | Chaque fichier de tests, son périmètre, la couverture et sa lecture |

### Bloc 1 · Les données

| Document | Ce qu'il couvre |
|---|---|
| [La collecte et le nettoyage](docs/collecte-et-nettoyage.md) | Les trois sources, les commandes, chaque règle de nettoyage |
| [Les requêtes SQL](docs/requetes-sql.md) | Chaque requête, ses filtres, ses jointures et ses index |
| [Le modèle de données](docs/modele-de-donnees.md) | Le MCD Merise avec ses cardinalités, le modèle logique et les tables |
| [Les données personnelles](docs/rgpd.md) | Le registre des traitements et les procédures de tri |

### Bloc 2 · Le modèle d'IA

| Document | Ce qu'il couvre |
|---|---|
| [La chaîne du modèle](docs/chaine-du-modele.md) | La collecte, le contrôle, l'entraînement et la validation sur GitHub |
| [Le service d'IA du marché](docs/service-ia.md) | Mistral Small 4 : la configuration, les accès, l'installation, le test, le suivi, les données envoyées, le coût |

### Bloc 3 · L'application

| Document | Ce qu'il couvre |
|---|---|
| [La surveillance](docs/surveillance.md) | Les mesures, leurs seuils, les alertes, les journaux, l'installation |
| [L'intégration et la livraison continues](docs/ci-cd.md) | La chaîne qui vérifie chaque changement et publie l'image |
| [L'écoconception](docs/ecoconception.md) | Le poids des pages mesuré, les choix sobres, ce qui pourrait être mieux |
| [L'incident du remaniement](docs/incidents/2026-12-remaniement.md) | Un incident reproduit, diagnostiqué et corrigé (ticket #4) |

## Bloc 1 · Les données

**La collecte** réunit trois sources de nature différente :

| Source | Nature | Ce qu'elle apporte | Script |
|---|---|---|---|
| data.gouv.fr | une API REST | l'adresse à jour du fichier du Sénat | `collecte.py` |
| Le fichier CSV du Sénat | un fichier de données | les questions de l'année écoulée | `collecte.py` |
| La base complète du Sénat | une base de données PostgreSQL | le texte de chaque question, et les années depuis 2017 | `mettre_a_jour_base_senat.py`, qui lance `collecte_base_senat.py` |

`collecte.py` fait quatre étapes :

1. elle demande à l'API de data.gouv.fr l'adresse du fichier des questions ;
2. elle télécharge ce fichier CSV sur le site du Sénat ;
3. elle le nettoie avec pandas : sept colonnes gardées, sans le nom du sénateur,
   et sans les questions de rappel ;
4. elle range chaque question dans PostgreSQL.

Le fichier est en Windows-1252, avec des points-virgules : c'est écrit dans le code.

`mettre_a_jour_base_senat.py` télécharge le dump publié par le Sénat, le
restaure dans une base à part (`senat_source`), lance la collecte, puis
efface la copie. `collecte_base_senat.py` y lit les questions : une requête SQL commentée (`requete_base_senat.sql`)
choisit les questions écrites depuis 2017, sans l'auteur. Le script les lit par
lots de 5 000, et les nettoie et les range avec les fonctions de `collecte.py` :
une seule règle pour les deux sources. Une question présente dans les deux
sources n'est rangée qu'une fois. Une question de rappel (un sénateur
redépose une question restée sans réponse, sous le même titre) n'est pas
rangée : 5 950 des 53 505 questions écrites depuis 2017 le 9 décembre 2026.

Le détail : `docs/collecte-et-nettoyage.md` (les commandes, l'enchaînement, le
nettoyage) et `docs/requetes-sql.md` (chaque requête et ses index).

**La base** (`schema.sql`) a deux tables. Une question est déposée auprès d'un
ministère, et reçoit sa réponse d'un ministère, parfois un autre. Le texte vient
de la base du Sénat : il est vide pour les questions qui n'y sont pas encore.

```mermaid
erDiagram
    MINISTERE |o--o{ QUESTION : "reçoit (dépôt)"
    MINISTERE |o--o{ QUESTION : "répond"
    MINISTERE {
        int id PK
        text nom
        text perimetre
    }
    QUESTION {
        text reference PK
        text titre
        date date_publication
        int ministere_depot_id FK
        int ministere_reponse_id FK
        text texte
    }
```

Dans ce schéma, une question a zéro ou un ministère de dépôt, et zéro ou un
ministère de réponse : une question sans réponse n'a pas encore le second. Le
modèle complet, avec ses cardinalités : `docs/modele-de-donnees.md`.

Les noms de ministères changent à chaque gouvernement. Le fichier
`perimetres.csv` range les 195 noms connus depuis 2017 dans 24 périmètres
stables, par exemple « Solidarités et santé » dans « Santé, familles et
autonomie ». C'est ce périmètre que le modèle apprend.

Un périmètre est un ministère d'aujourd'hui avec tous ses anciens noms.

**L'API de données** (`api_donnees.py`) sert les questions en JSON :
`GET /questions` et `GET /questions/{reference}`, avec un jeton.

## Bloc 2 · Le modèle d'IA

**L'entraînement** (`entrainer.py`) lit dans la base le titre et le texte des
questions qui ont reçu une réponse, avec leur périmètre.

Avant, `preparer_texte.py` retire la formule d'ouverture du texte (« M. X attire
l'attention de M. le ministre de Y sur… ») : le modèle ne doit lire ni l'auteur,
ni le ministre choisi au dépôt. La même fonction sert à la prédiction.

Le modèle tient en deux pièces :

1. **TF-IDF** transforme le titre et le texte en nombres : chaque mot reçoit un poids ;
2. **une régression logistique** donne une probabilité par périmètre.

Il apprend sur 80 % des exemples et se mesure sur les 20 % restants, tirés au
hasard. Les scores sont écrits dans `modele/scores.json`. Le 9 décembre 2026,
sur la base du Sénat du jour, 32 285 questions écrites depuis 2017 (sans les
questions de rappel) et 24 périmètres (un score de 0,734 : la bonne réponse
73,4 fois sur 100) :

| Test tiré au hasard | Premier rang | Dans les trois propositions | F1 macro |
|---|---:|---:|---:|
| Titre et texte | 0,734 | 0,946 | 0,683 |
| Avant (7 décembre) : titre seul, un an, 2 864 questions | 0,47 | 0,65 | 0,41 |

Les lignes sont lues dans l'ordre des références : deux entraînements sur les
mêmes données tirent les mêmes questions de test et donnent les mêmes scores.
Le gain vient d'abord du nombre d'exemples, puis du texte. Les sorties
complètes et les commandes : `docs/executions/2026-12-09-base-du-jour.md`.

Le tirage au hasard surestime le modèle : en service, il lit des questions
nouvelles. Le score à retenir est donc celui des douze derniers mois, où le
modèle apprend sur tout ce qui est publié avant (30 481 questions) et se
mesure sur les 1 804 questions publiées depuis :

| Test sur les douze derniers mois | Premier rang | Dans les trois propositions | F1 macro |
|---|---:|---:|---:|
| Titre et texte | 0,708 | 0,940 | 0,648 |
| Le même modèle, avec le titre seul | 0,565 | 0,804 | 0,514 |
| Le périmètre choisi par le sénateur au dépôt | 0,795 | — | — |
| Le dépôt, puis les deux premiers choix du modèle | — | 0,971 | — |

Quand le sénateur a déjà choisi un ministère, son choix est le meilleur
premier rang ; le modèle apporte les deux autres propositions. Ces mesures
sont dans `notebooks/02-entrainer-et-comparer.ipynb`, sections 6, 10 et 14,
avec leurs sorties gardées.

**L'API du modèle** (`api_modele.py`) : `POST /predire` reçoit un titre, et un
texte facultatif, et rend trois ministères, avec un jeton.

**Le prototype** (`prototype_streamlit.py`) : une page pour essayer le modèle,
sans écrire de HTML. Il appelle l'API du modèle.

**Le service d'IA du marché** (`bloc2_service_ia/`), Mistral Small 4 : il propose un périmètre pour les questions sans réponse, une personne valide ; sa clé est `MISTRAL_API_KEY`, et tout est dans `docs/service-ia.md`.

## Bloc 3 · L'application

**L'application** (`app.py`) : on se connecte, on écrit un titre (et le texte,
si on l'a), on voit trois ministères et son historique. L'historique ne garde
que le titre. Les mots de passe sont hachés avec bcrypt
(`comptes.py`). Après la connexion, le navigateur garde un jeton dans un cookie
protégé (`HttpOnly`, `SameSite=Lax`). Ce jeton porte l'audience « application » :
copié depuis le navigateur, il ne sert pas à appeler les API.

**La surveillance** :

- chaque service publie ses mesures sur `/metrics` ;
- **Prometheus** les lit toutes les 15 secondes, et vérifie quatre alertes
  (`monitoring/alertes.yml`) : un service arrêté, des erreurs 5xx, un modèle
  dont le score moyen baisse, un ministère sans périmètre ;
- **Grafana** les affiche dans le tableau de bord « ParlIA · surveillance » ;
- chaque service écrit son **journal** (`logging`, même format partout, défini
  dans `commun/journal.py`) : démarrage, base injoignable, prédiction, jeton
  ou connexion refusés, identifiant bloqué. Jamais le titre d'une question,
  un e-mail ni un mot de passe.

Chaque mesure, son seuil et son alerte, l'installation et l'usage :
`docs/surveillance.md`.

**Un incident corrigé** : après un remaniement, les questions d'un nouveau
ministère étaient écartées de l'entraînement sans que rien ne le dise. La
collecte prévient maintenant, et l'alerte `MinistereSansPerimetre` sonne
(ticket #4, `docs/incidents/2026-12-remaniement.md`).

## La sécurité, la même dans les trois blocs

Chaque API refuse un appel sans jeton JWT (`commun/securite.py`) :

1. le client envoie son nom et son mot de passe à `POST /token` ;
2. l'API rend un jeton signé, valable 30 minutes ;
3. le client met ce jeton dans l'en-tête `Authorization: Bearer <jeton>` ;
4. l'API vérifie la signature et la date avant de répondre. Sinon : 401.

Après cinq mots de passe faux d'affilée pour un même identifiant (le nom
envoyé à `POST /token`, l'email envoyé à la page de connexion), depuis une
même adresse, tout essai de cette adresse est refusé pendant 15 minutes, même
avec le bon mot de passe, et chaque échec est noté dans le journal
(`commun/blocage.py`).

Les secrets sont dans le fichier `.env`, jamais dans le code ni dans Git.
Les ports ne sont ouverts qu'à cet ordinateur (`127.0.0.1`).

## Lancer le projet

### 1. Créer le fichier `.env`

À la racine du projet, avec ces dix lignes (changer chaque valeur) :

```
POSTGRES_PASSWORD=change-moi
DATABASE_URL=postgresql://parlia:change-moi@localhost:5434/parlia
SENAT_SOURCE_URL=postgresql://parlia:change-moi@localhost:5434/senat_source
JWT_SECRET=une-longue-phrase-au-hasard-de-32-caracteres-au-moins
API_UTILISATEUR=parlia
API_MOT_DE_PASSE=change-moi-aussi
URL_API_MODELE=http://localhost:8001
GRAFANA_MOT_DE_PASSE=change-moi-encore
COOKIE_SECURISE=0
MISTRAL_API_KEY=
```

Pour tirer un secret au hasard :

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 2. Installer, collecter, entraîner

```bash
uv sync
```

```bash
docker compose up -d db
```

Une base créée avant la troisième source n'a pas la colonne `texte` : rejouer
`schema.sql` l'ajoute, sans rien effacer. À faire avant les collectes.

```bash
docker compose exec -T db psql -U parlia -d parlia < bloc1_donnees/schema.sql
```

La troisième source, la base complète du Sénat. Une seule commande la
télécharge (285 Mo), la restaure dans une base à part (`senat_source`) par
`psql` dans le conteneur `db`, lance la collecte des questions écrites depuis
2017 avec leur texte, puis efface la copie et les fichiers téléchargés : ils
contiennent le nom et le groupe politique des sénateurs. La base `db` doit
tourner. Compter quelques minutes.

```bash
uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat
```

L'adresse du fichier se règle par la variable `URL_DUMP_SENAT` ; sans elle,
c'est celle du Sénat. Si le téléchargement ou la restauration échoue, la base du
projet n'est pas touchée, et la commande sort avec le code 1. Le détail :
`docs/collecte-et-nettoyage.md`.

Les deux autres sources, après, car le fichier est plus récent que le dump :
l'API de data.gouv.fr, puis le fichier CSV.

```bash
uv run --env-file .env python -m bloc1_donnees.collecte
```

```bash
uv run --env-file .env python -m bloc2_modele.entrainer
```

```bash
uv run --env-file .env python -m bloc3_application.comptes ton-email@exemple.fr
```

La commande demande le mot de passe du compte au clavier (12 caractères au
moins). Il ne s'affiche pas pendant la frappe.

### 3. Lancer les sept services

Avant de commencer, vérifier que les ports 3000, 5434, 8000, 8001, 8002, 8501 et
9090 sont libres, par exemple avec `lsof -nP -iTCP:8000 -sTCP:LISTEN`. Si un
autre programme en occupe un, Docker démarre quand même le service sans le dire,
et l'adresse du tableau ci-dessous ouvre l'autre programme.

```bash
docker compose up -d --build
```

| Service | Adresse |
|---|---|
| API de données | http://localhost:8000/docs |
| API du modèle | http://localhost:8001/docs |
| Prototype Streamlit | http://localhost:8501 |
| Application | http://localhost:8002 |
| Prometheus | http://localhost:9090 |
| Grafana (compte `admin`) | http://localhost:3000 |

Dans `/docs`, le bouton « Authorize » demande `API_UTILISATEUR` et `API_MOT_DE_PASSE`.

### 4. Tenir les données à jour

Les deux sources du Sénat n'ont ni la même taille ni le même rôle : elles
n'ont pas le même rythme.

| Quoi | Quand | Pourquoi |
|---|---|---|
| Le fichier CSV (`bloc1_donnees.collecte`) | Chaque semaine, le vendredi à 7 h | 1,7 Mo, quelques secondes : il apporte les questions et les réponses de la semaine |
| La base complète du Sénat (`bloc1_donnees.mettre_a_jour_base_senat`), puis le fichier CSV | Une fois par mois, et avant une démonstration | 285 Mo, une dizaine de minutes : elle apporte le texte des questions récentes, et les réponses arrivées sur les années passées |
| Le vrai modèle (`bloc2_modele.entrainer`, puis `docker compose restart api-modele`) | Juste après chaque base complète, et quand une alerte de la surveillance sonne (`ConfianceDuModeleBasse`, ou `MinistereSansPerimetre` une fois `perimetres.csv` complété) | Il apprend sur le titre et le texte : refait après le fichier seul, il ne gagnerait que des titres |

La chaîne GitHub du modèle, elle, tourne chaque lundi sur le fichier CSV seul
(« La chaîne du modèle », plus bas) : elle vérifie le chemin, elle ne remplace
pas le vrai modèle.

La collecte du vendredi, avec une ligne dans `crontab -e` :

```
0 7 * * 5 cd /chemin/vers/parlia-simple && uv run --env-file .env python -m bloc1_donnees.collecte
```

La base complète, le premier samedi du mois à 7 h (le jour du mois entre 1 et
7, et un samedi), suivie du fichier CSV :

```
0 7 1-7 * * [ "$(date +\%u)" = 6 ] && cd /chemin/vers/parlia-simple && uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat && uv run --env-file .env python -m bloc1_donnees.collecte
```

Le modèle se refait à la main après, pour relire ses scores avant de
redémarrer l'API.

## Les tests

```bash
uv run pytest --cov
```

Chaque fichier de tests, ce qu'il vise et la lecture du dernier passage :
`docs/plan-de-tests.md`.

Les tests simulent le réseau et la base. Le test marqué `integration` utilise
une vraie base : il tourne quand `DATABASE_URL` est donnée, et sur GitHub Actions.
À chaque pull request, GitHub lance aussi ruff (le style) et bandit (la sécurité
du code), puis construit l'image Docker (`.github/workflows/ci.yml`). Après
chaque fusion sur `main`, et seulement si les tests passent, il publie l'image
sur `ghcr.io/lougail/parlia-simple`, avec deux étiquettes : `latest` et le
numéro du commit. Les étapes, les déclencheurs, les permissions et la façon de
tester la chaîne : `docs/ci-cd.md`.

## La chaîne du modèle

Une deuxième chaîne GitHub (`.github/workflows/modele.yml`) refait le chemin du
modèle sur une machine neuve : collecte du fichier CSV, contrôle des données
(`bloc2_modele/verifier_les_donnees.py`), entraînement, validation contre un
seuil fixé à l'avance (`bloc2_modele/valider_le_modele.py`), puis le modèle et
ses scores gardés 30 jours. Elle tourne à la main, chaque lundi, et quand le
code du modèle ou `perimetres.csv` change. Le détail : `docs/chaine-du-modele.md`.

## Les limites connues

- La base complète du Sénat est mise à jour une fois par mois : entre deux
  mises à jour, les questions venues du fichier CSV seul n'ont que leur titre.
- La formule d'ouverture n'est pas reconnue dans 0,78 % des textes : ils
  restent entiers.
- Le découpage 80/20 d'`entrainer.py` est tiré au hasard, pas dans le temps :
  son premier rang (0,734) est plus haut que celui des douze derniers mois
  (0,708), mesuré dans le notebook.
- Quand le sénateur a déjà choisi un ministère au dépôt, ce choix est le bon
  79,5 fois sur 100, plus souvent que le premier choix du modèle (70,8) :
  l'application ne s'en sert pas encore.
- Les alertes s'affichent dans Prometheus, sans envoi de message.
- Le blocage des connexions compte les essais dans la mémoire de chaque
  service : il repart de zéro quand le service redémarre. Et il dépend de
  l'adresse de l'appelant : un intrus qui change d'adresse recommence à zéro.
- Après un nouvel entraînement, l'API du modèle doit être redémarrée :
  `docker compose restart api-modele`.
