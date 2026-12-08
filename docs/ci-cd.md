# L'intégration et la livraison continues de ParlIA

Ce document décrit la chaîne qui vérifie chaque changement et publie l'image
Docker du projet. Il couvre les outils, chaque étape, les déclencheurs,
l'installation, la configuration et la façon de tester la chaîne.

La chaîne du modèle, qui réentraîne et valide le modèle, est une autre chaîne :
elle est décrite dans `docs/chaine-du-modele.md`.

## En une phrase

À chaque pull request, GitHub vérifie le style, la sécurité du code et les
tests, puis construit l'image. À chaque envoi sur `main`, il refait les
vérifications puis publie l'image sur `ghcr.io/lougail/parlia-simple`.

## Les outils

| Outil | Rôle | Pourquoi lui |
|---|---|---|
| GitHub Actions | lance la chaîne sur une machine neuve | le code est déjà sur GitHub : rien à installer ni à héberger |
| uv | installe Python et les dépendances aux versions exactes de `uv.lock` | le même outil que sur le poste de développement |
| ruff | vérifie le style et les erreurs courantes | un seul outil, rapide, réglé dans `pyproject.toml` |
| bandit | cherche les failles connues dans le code Python | la sécurité vérifiée à chaque changement |
| pytest et pytest-cov | lancent les tests et mesurent la couverture | la chaîne refuse moins de 80 % |
| PostgreSQL 18 (service) | une base jetable pour les tests marqués `integration` | les requêtes SQL sont testées sur une vraie base |
| Docker | construit l'image des quatre services Python | le même `Dockerfile` sert en développement et en livraison |
| ghcr.io | le registre d'images de GitHub | lié au dépôt, avec ses droits d'accès, sans compte de plus |

## Les déclencheurs

Le fichier est `.github/workflows/ci.yml`.

| Événement | Ce qui tourne |
|---|---|
| une pull request est ouverte, rouverte ou reçoit un commit (quelle que soit la branche visée) | `verifier`, puis `image` |
| un envoi sur `main` (en pratique, la fusion d'une pull request) | `verifier`, puis `publier` |

Aucun autre événement ne lance cette chaîne.

## Les étapes

### Job 1 · `verifier` : style, sécurité et tests

Il tourne à chaque déclenchement. Une base PostgreSQL 18 démarre à côté (le
« service » `postgres`), et `DATABASE_URL` pointe vers elle.

1. récupérer le code (`actions/checkout`) ;
2. installer uv (`astral-sh/setup-uv`) ;
3. installer les dépendances aux versions verrouillées : `uv sync --frozen` ;
4. le style : `uv run ruff check .` puis `uv run ruff format --check .` ;
5. la sécurité du code : `uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc3_application` ;
6. les tests avec la couverture : `uv run pytest --cov --cov-fail-under=80`.

Si une étape échoue, le job s'arrête, et les jobs suivants ne tournent pas.

### Job 2 · `image` : construire l'image (pull request seulement)

Il attend que `verifier` réussisse, puis lance `docker build`. Il vérifie que
l'image se construit, sans l'envoyer nulle part.

### Job 3 · `publier` : publier l'image (après un envoi sur `main` seulement)

Il attend aussi que `verifier` réussisse : une image n'est jamais publiée si
un test échoue.

1. récupérer le code ;
2. se connecter à `ghcr.io` avec le jeton que GitHub crée pour ce job
   (`GITHUB_TOKEN`) : il expire à la fin du job, et aucun secret n'est à créer ;
3. construire l'image avec deux étiquettes :
   - `latest` : la dernière version de `main` ;
   - le numéro complet du commit : une version précise, pour revenir à une
     image d'avant si la nouvelle pose problème ;
4. envoyer les deux étiquettes : `docker push --all-tags` ;
5. écrire l'adresse de l'image dans le résumé du passage.

Deux fusions rapprochées ne publient pas en même temps : le réglage
`concurrency` fait attendre la seconde publication, pour que `latest` désigne
bien le dernier commit.

## Les permissions, au plus juste

Le jeton de GitHub reçoit seulement les droits dont chaque job a besoin.

| Où | Permissions | Pourquoi |
|---|---|---|
| tout le fichier (par défaut) | `contents: read` | lire le code suffit pour vérifier et construire |
| le job `publier` | `contents: read`, `packages: write` | seul ce job écrit dans le registre d'images |

Sur une pull request, aucun job n'a le droit d'écrire dans le registre.

## Installer la chaîne

Il n'y a rien à installer sur un serveur. GitHub lit tout fichier
`.github/workflows/*.yml` du dépôt.

1. Vérifier que GitHub Actions est activé : onglet « Settings », puis
   « Actions », puis « General ». Le dépôt est privé : chaque passage consomme
   des minutes du quota gratuit du compte GitHub.
2. Le premier envoi sur `main` crée le paquet `parlia-simple` dans le registre.
   Un nouveau paquet est privé par défaut. Le `Dockerfile` porte l'étiquette
   `org.opencontainers.image.source`, qui relie l'image au dépôt : le paquet
   apparaît dans l'onglet « Packages » du dépôt. À vérifier après le premier
   passage.

## Configurer la chaîne

Tout se règle dans des fichiers versionnés avec le code.

| Réglage | Où |
|---|---|
| les déclencheurs, les jobs, les permissions | `.github/workflows/ci.yml` |
| le nom de l'image | la variable `IMAGE` du job `publier`, et l'étiquette `LABEL` du `Dockerfile` si le dépôt change de nom |
| le seuil de couverture | `--cov-fail-under=80`, dans `ci.yml` |
| les règles de ruff, les marques de pytest | `pyproject.toml` |
| le contenu de l'image | `Dockerfile` et `.dockerignore` |

Les tests de la chaîne n'utilisent aucun secret : la base est jetable, son mot
de passe (`parlia`) n'existe que le temps du passage.

## Tester la chaîne

**Sur le poste, avant d'envoyer** : les mêmes commandes que le job
`verifier`.

```bash
uv run ruff check . && uv run ruff format --check .
```

```bash
uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc3_application
```

```bash
uv run pytest --cov --cov-fail-under=80
```

```bash
docker build -t parlia-simple .
```

Sans `DATABASE_URL`, les tests `integration` sont sautés. Pour les lancer
comme sur GitHub, une base jetable sur un port libre (ici 5440), puis les tests,
puis on la supprime :

```bash
docker run -d --rm --name parlia-test-db -e POSTGRES_DB=parlia -e POSTGRES_USER=parlia -e POSTGRES_PASSWORD=parlia -p 127.0.0.1:5440:5432 postgres:18-alpine
```

```bash
DATABASE_URL=postgresql://parlia:parlia@localhost:5440/parlia uv run pytest --cov --cov-fail-under=80
```

```bash
docker stop parlia-test-db
```

Les tests créent eux-mêmes les tables (`tests/test_base.py`).

**Sur une pull request** : les contrôles s'affichent en bas de la page de la
pull request. En ligne de commande :

```bash
gh pr checks <numéro>
```

**Après une fusion sur `main`** : dans l'onglet « Actions », le passage de
« CI » montre le job `publier` et, dans son résumé, l'adresse de l'image. Pour
récupérer l'image, on se connecte au registre avec un jeton qui a le droit
`read:packages` :

Le jeton de `gh` n'a pas ce droit au départ. On l'ajoute une fois :

```bash
gh auth refresh -h github.com -s read:packages
```

```bash
gh auth token | docker login ghcr.io -u <votre-nom-github> --password-stdin
```

```bash
docker pull ghcr.io/lougail/parlia-simple:latest
```

Pour revenir à une version précise, on tire l'image d'un commit. Son numéro
complet est dans le résumé du passage, ou dans `git log --format=%H` :

```bash
docker pull ghcr.io/lougail/parlia-simple:<numéro-du-commit>
```

## Ce qui est vérifié, et ce qui ne l'est pas encore

- Sur la pull request #6, `verifier` et `image` passent, et le job `publier`
  est sauté (« skipping ») : la capture est dans
  `docs/executions/2026-12-08-ci-cd.md`.
- Le job `publier` ne peut tourner qu'après une fusion sur `main`. Son premier
  passage, la création du paquet et sa visibilité sont donc à observer après la
  fusion de cette pull request.
- La chaîne livre une image ; elle ne la déploie sur aucun serveur.
