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
| La base complète du Sénat | une base de données PostgreSQL | le texte de chaque question, et les années depuis 2017 | `collecte_base_senat.py` |

`collecte.py` fait quatre étapes :

1. elle demande à l'API de data.gouv.fr l'adresse du fichier des questions ;
2. elle télécharge ce fichier CSV sur le site du Sénat ;
3. elle le nettoie avec pandas : sept colonnes gardées, sans le nom du sénateur ;
4. elle range chaque question dans PostgreSQL.

Le fichier est en Windows-1252, avec des points-virgules : c'est écrit dans le code.

`collecte_base_senat.py` lit le dump publié par le Sénat, restauré dans une base
à part (`senat_source`). Une requête SQL commentée (`requete_base_senat.sql`)
choisit les questions écrites depuis 2017, sans l'auteur. Le script les lit par
lots de 5 000, et les nettoie et les range avec les fonctions de `collecte.py` :
une seule règle pour les deux sources. Une question présente dans les deux
sources n'est rangée qu'une fois.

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
hasard. Les scores sont écrits dans `modele/scores.json`. Le 8 décembre 2026,
sur 35 987 questions écrites depuis 2017 et 24 périmètres :

| Test tiré au hasard | Premier rang | Dans les trois propositions | F1 macro |
|---|---:|---:|---:|
| Titre et texte | 74 sur 100 | 94 sur 100 | 0,71 |
| Le même modèle, avec le titre seul | 64 sur 100 | 86 sur 100 | — |
| Avant (7 décembre) : titre seul, un an, 2 864 questions | 47 sur 100 | 65 sur 100 | 0,41 |

Le gain vient d'abord du nombre d'exemples, puis du texte. Les sorties
complètes et les commandes : `docs/executions/2026-12-08-base-senat-et-modele.md`.

Le tirage au hasard surestime le modèle : en service, il lit des questions
nouvelles. Le score à retenir est donc celui des douze derniers mois, où le
modèle apprend sur tout ce qui est publié avant (33 900 questions) et se
mesure sur les 2 087 questions publiées depuis :

| Test sur les douze derniers mois | Premier rang | Dans les trois propositions | F1 macro |
|---|---:|---:|---:|
| Titre et texte | 68 sur 100 | 92 sur 100 | 0,63 |

Cette mesure est dans `notebooks/02-entrainer-et-comparer.ipynb`, section 6,
avec ses sorties gardées (0,681, 0,921 et 0,629).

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

La troisième source, la base complète du Sénat. Une fois : télécharger
`questions.zip` sur [data.senat.fr](https://data.senat.fr/la-base-questions/),
le décompresser, puis le restaurer dans une base à part (le détail est dans
`docs/collecte-et-nettoyage.md`).

```bash
docker compose exec -T db psql -U parlia -d parlia -c "CREATE ROLE opendata" -c "CREATE DATABASE senat_source"
```

```bash
docker compose exec -T db psql -U parlia -d senat_source -q < questions.sql
```

Deux erreurs `role "postgres" does not exist` s'affichent à la fin : elles
viennent de droits donnés à un rôle absent et ne changent rien aux données.

Puis la collecte, qui range les questions écrites depuis 2017 avec leur texte :

```bash
uv run --env-file .env python -m bloc1_donnees.collecte_base_senat
```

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

La collecte peut tourner chaque vendredi à 7 h, avec une ligne dans `crontab -e` :

```
0 7 * * 5 cd /chemin/vers/parlia-simple && uv run --env-file .env python -m bloc1_donnees.collecte
```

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

- La base complète du Sénat est publiée à part, et moins souvent que le fichier
  CSV : les questions les plus récentes n'ont que leur titre.
- La formule d'ouverture n'est pas reconnue dans 1,4 % des textes : ils restent
  entiers.
- Le découpage 80/20 d'`entrainer.py` est tiré au hasard, pas dans le temps :
  son score (94 sur 100 dans les trois) est plus haut que celui des douze
  derniers mois (92 sur 100), mesuré dans le notebook.
- Les alertes s'affichent dans Prometheus, sans envoi de message.
- Le blocage des connexions compte les essais dans la mémoire de chaque
  service : il repart de zéro quand le service redémarre. Et il dépend de
  l'adresse de l'appelant : un intrus qui change d'adresse recommence à zéro.
- Après un nouvel entraînement, l'API du modèle doit être redémarrée :
  `docker compose restart api-modele`.
