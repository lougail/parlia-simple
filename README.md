# ParlIA

Proposer le ministère compétent pour une question écrite du Sénat.

Un collaborateur de sénateur écrit le titre d'une question. L'application propose
les trois ministères les plus probables, avec un score. Il garde la décision.
Les données sont publiques : les questions publiées par le Sénat depuis un an,
sous Licence Ouverte.

![Architecture de ParlIA en trois blocs](docs/architecture.png)

## Le projet, rangé comme la certification

| Bloc | Dossier | Ce qu'il fait | Fichiers à lire |
|---|---|---|---|
| 1 · Les données | `bloc1_donnees/` | Collecte, base PostgreSQL, API de données | `collecte.py`, `schema.sql`, `api_donnees.py` |
| 2 · Le modèle d'IA | `bloc2_modele/` | Entraînement, API du modèle, prototype Streamlit | `entrainer.py`, `api_modele.py`, `prototype_streamlit.py` |
| 3 · L'application | `bloc3_application/`, `monitoring/` | Application web, comptes, Prometheus, Grafana | `app.py`, `comptes.py`, `monitoring/alertes.yml` |
| Partagé | `commun/` | La connexion à la base, la sécurité JWT, l'appel à l'API du modèle | `securite.py` |

## Bloc 1 · Les données

**La collecte** (`collecte.py`) fait quatre étapes :

1. elle demande à l'API de data.gouv.fr l'adresse du fichier des questions ;
2. elle télécharge ce fichier CSV sur le site du Sénat ;
3. elle le nettoie avec pandas : sept colonnes gardées, sans le nom du sénateur ;
4. elle range chaque question dans PostgreSQL.

Deux sources de nature différente : une API REST et un fichier de données.
Le fichier est en Windows-1252, avec des points-virgules : c'est écrit dans le code.

**La base** (`schema.sql`) a deux tables. Une question est déposée auprès d'un
ministère, et reçoit sa réponse d'un ministère, parfois un autre.

```mermaid
erDiagram
    MINISTERE ||--o{ QUESTION : "reçoit (dépôt)"
    MINISTERE ||--o{ QUESTION : "répond"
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
    }
```

Les noms de ministères changent à chaque gouvernement. Le fichier
`perimetres.csv` range les 58 noms connus dans 24 portefeuilles stables, par
exemple « Intérieur (MD) » dans « Intérieur ». C'est ce portefeuille que le
modèle apprend.

**L'API de données** (`api_donnees.py`) sert les questions en JSON :
`GET /questions` et `GET /questions/{reference}`, avec un jeton.

## Bloc 2 · Le modèle d'IA

**L'entraînement** (`entrainer.py`) lit dans la base le titre des questions qui
ont reçu une réponse, avec leur portefeuille. Le modèle tient en deux pièces :

1. **TF-IDF** transforme le titre en nombres : chaque mot reçoit un poids ;
2. **une régression logistique** donne une probabilité par portefeuille.

Il apprend sur 80 % des exemples et se mesure sur les 20 % restants. Les scores
sont écrits dans `modele/scores.json`. Le 7 décembre 2026, sur 2 864 questions et
24 portefeuilles : le bon ministère est proposé en premier 47 fois sur 100, et
figure dans les trois propositions 65 fois sur 100 (F1 macro : 0,41). La sortie
complète est dans `docs/executions/2026-12-07-essai-complet.md`.

**L'API du modèle** (`api_modele.py`) : `POST /predire` reçoit un titre et rend
trois ministères, avec un jeton.

**Le prototype** (`prototype_streamlit.py`) : une page pour essayer le modèle,
sans écrire de HTML. Il appelle l'API du modèle.

## Bloc 3 · L'application

**L'application** (`app.py`) : on se connecte, on écrit un titre, on voit trois
ministères et son historique. Les mots de passe sont hachés avec bcrypt
(`comptes.py`). Après la connexion, le navigateur garde un jeton dans un cookie
protégé (`HttpOnly`, `SameSite=Lax`). Ce jeton porte l'audience « application » :
copié depuis le navigateur, il ne sert pas à appeler les API.

**La surveillance** :

- chaque service publie ses mesures sur `/metrics` ;
- **Prometheus** les lit toutes les 15 secondes, et vérifie trois alertes
  (`monitoring/alertes.yml`) : un service arrêté, des erreurs 5xx, un modèle
  dont le score moyen baisse ;
- **Grafana** les affiche dans le tableau de bord « ParlIA · surveillance ».

## La sécurité, la même dans les trois blocs

Chaque API refuse un appel sans jeton JWT (`commun/securite.py`) :

1. le client envoie son nom et son mot de passe à `POST /token` ;
2. l'API rend un jeton signé, valable 30 minutes ;
3. le client met ce jeton dans l'en-tête `Authorization: Bearer <jeton>` ;
4. l'API vérifie la signature et la date avant de répondre. Sinon : 401.

Les secrets sont dans le fichier `.env`, jamais dans le code ni dans Git.
Les ports ne sont ouverts qu'à cet ordinateur (`127.0.0.1`).

## Lancer le projet

### 1. Créer le fichier `.env`

À la racine du projet, avec ces huit lignes (changer chaque valeur) :

```
POSTGRES_PASSWORD=change-moi
DATABASE_URL=postgresql://parlia:change-moi@localhost:5434/parlia
JWT_SECRET=une-longue-phrase-au-hasard-de-32-caracteres-au-moins
API_UTILISATEUR=parlia
API_MOT_DE_PASSE=change-moi-aussi
URL_API_MODELE=http://localhost:8001
GRAFANA_MOT_DE_PASSE=change-moi-encore
COOKIE_SECURISE=0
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

```bash
uv run --env-file .env python -m bloc1_donnees.collecte
```

```bash
uv run --env-file .env python -m bloc2_modele.entrainer
```

```bash
uv run --env-file .env python -m bloc3_application.comptes ton-email@exemple.fr
```

### 3. Lancer les sept services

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

La collecte peut tourner chaque vendredi à 7 h, avec une ligne dans `crontab -e` :

```
0 7 * * 5 cd /chemin/vers/parlia-simple && uv run --env-file .env python -m bloc1_donnees.collecte
```

## Les tests

```bash
uv run pytest --cov
```

Les tests simulent le réseau et la base. Le test marqué `integration` utilise
une vraie base : il tourne quand `DATABASE_URL` est donnée, et sur GitHub Actions.
À chaque pull request, GitHub lance aussi ruff (le style) et bandit (la sécurité
du code), puis construit l'image Docker (`.github/workflows/ci.yml`).

## Les limites connues

- Le modèle ne lit que le titre, sur un an de questions : environ 2 900 exemples.
- Le découpage 80/20 est tiré au hasard, pas dans le temps.
- Les alertes s'affichent dans Prometheus et Grafana, sans envoi de message.
- La connexion ne bloque pas un compte après plusieurs échecs.
- Après un nouvel entraînement, l'API du modèle doit être redémarrée :
  `docker compose restart api-modele`.
