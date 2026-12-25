# L'intégration et la livraison continues de ParlIA

Cette page décrit la chaîne qui vérifie chaque changement et publie l'image
Docker du projet. Elle donne les outils, chaque étape, les déclencheurs, puis
comment installer, configurer et tester la chaîne.

La chaîne du modèle, qui réentraîne et valide le modèle, est une autre chaîne.
Elle est décrite dans `docs/chaine-du-modele.md`.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Intégration continue | Vérifier chaque changement du code dès qu'il est proposé, par une machine |
| Livraison continue | Publier automatiquement une version prête à installer après chaque changement accepté |
| Chaîne | Une suite d'étapes lancées l'une après l'autre par une machine, sans geste humain entre elles |
| Job | Un groupe d'étapes de la chaîne, lancé sur sa propre machine. La chaîne en a trois |
| Pull request | Une demande de fusion d'une branche dans une autre, qu'on relit avant d'accepter |
| Envoi | Le `push` de git : envoyer ses commits sur GitHub |
| Image Docker | Un paquet qui contient un programme et tout ce qu'il lui faut pour tourner |
| Registre | Le service en ligne où l'on range les images, ici ghcr.io |
| Étiquette | Le nom d'une version d'une image, écrit après son nom, par exemple `latest` |
| Jeton | Une clé d'accès temporaire, qui donne seulement certains droits |
| Couverture | La part des lignes du code que les tests font tourner |

## En une phrase

À chaque pull request, GitHub vérifie le style, la sécurité du code et des
bibliothèques, et les tests, puis construit l'image. À chaque envoi sur `main`, il refait les
vérifications puis publie l'image sur `ghcr.io/lougail/parlia-simple`. Chaque
lundi, il refait les vérifications seules.

## Les outils

| Outil | Rôle | Pourquoi lui |
|---|---|---|
| GitHub Actions | lance la chaîne sur une machine neuve | le code est déjà sur GitHub : rien à installer ni à héberger |
| uv | installe Python et les dépendances aux versions exactes de `uv.lock` | le même outil que sur le poste de développement |
| ruff | vérifie le style et les erreurs courantes | un seul outil, rapide, réglé dans `pyproject.toml` |
| bandit | cherche les failles connues dans le code Python | la sécurité vérifiée à chaque changement |
| pip-audit | cherche les failles connues dans les bibliothèques | une bibliothèque saine aujourd'hui peut avoir une faille publiée demain |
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
| chaque lundi à 5 h (UTC) | `verifier` seul : une faille peut être publiée sans que le code change |

Aucun autre événement ne lance cette chaîne.

## Les étapes

### Job 1 · `verifier` : style, sécurité et tests

Il tourne à chaque déclenchement. Une base PostgreSQL 18 démarre à côté (le
« service » `postgres`), et `DATABASE_URL` pointe vers elle.

1. récupérer le code (`actions/checkout`) ;
2. installer uv (`astral-sh/setup-uv`) ;
3. installer les dépendances aux versions verrouillées : `uv sync --frozen` ;
4. le style : `uv run ruff check .` puis `uv run ruff format --check .` ;
5. la sécurité du code : `uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc2_service_ia bloc3_application` ;
6. les failles connues des bibliothèques : `uv run pip-audit`. Une faille sans
   version corrigée s'ignore avec `--ignore-vuln`, et sa raison s'écrit dans
   `ci.yml` ;
7. les tests avec la couverture : `uv run pytest --cov --cov-fail-under=80`.

Si une étape échoue, le job s'arrête, et les jobs suivants ne tournent pas.

### Job 2 · `image` : construire l'image (pull request seulement)

**Ce qu'il fait.** Il attend que `verifier` réussisse, puis lance
`docker build`.

**Pourquoi.** Il vérifie que l'image se construit, sans l'envoyer nulle part.

### Job 3 · `publier` : publier l'image (après un envoi sur `main` seulement)

Il attend aussi que `verifier` réussisse. Une image n'est donc jamais publiée
si un test échoue.

1. récupérer le code ;
2. se connecter à `ghcr.io` avec le jeton que GitHub crée pour ce job
   (`GITHUB_TOKEN`). Il expire à la fin du job, et aucun secret n'est à
   créer ;
3. construire l'image avec deux étiquettes :
   - `latest` : la dernière version de `main` ;
   - le numéro complet du commit : une version précise, pour revenir à une
     image d'avant si la nouvelle pose problème ;
4. envoyer les deux étiquettes : `docker push --all-tags` ;
5. écrire l'adresse de l'image dans le résumé du passage.

**Deux fusions rapprochées** ne publient pas en même temps. Le réglage
`concurrency` fait attendre la seconde publication, pour que `latest` désigne
bien le dernier commit. Une seule publication peut attendre : si une
troisième fusion arrive, sa publication remplace celle qui attendait. Le
commit du milieu n'a alors pas d'image, mais la dernière image est la bonne.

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
   « Actions », puis « General ». Le dépôt est public depuis le
   15 décembre 2026 : GitHub n'y décompte pas les minutes de ses machines
   standard. Tant qu'il était privé, chaque passage consommait le quota
   gratuit du compte.
2. Le premier envoi sur `main` crée le paquet `parlia-simple` dans le
   registre. Un nouveau paquet est privé par défaut. Le `Dockerfile` porte
   l'étiquette `org.opencontainers.image.source`, qui relie l'image au dépôt.
   Le paquet apparaît alors dans l'onglet « Packages » du dépôt. À vérifier
   après le premier passage.

## Configurer la chaîne

Tout se règle dans des fichiers versionnés avec le code.

| Réglage | Où |
|---|---|
| les déclencheurs, les jobs, les permissions | `.github/workflows/ci.yml` |
| le nom de l'image | la variable `IMAGE` du job `publier`, et l'étiquette `LABEL` du `Dockerfile` si le dépôt change de nom |
| le seuil de couverture | `--cov-fail-under=80`, dans `ci.yml` |
| les règles de ruff, les marques de pytest | `pyproject.toml` |
| le contenu de l'image | `Dockerfile` et `.dockerignore` |

Les tests de la chaîne n'utilisent aucun secret. La base est jetable, et son
mot de passe (`parlia`) n'existe que le temps du passage.

## Tester la chaîne

**Sur le poste, avant d'envoyer** : les mêmes commandes que le job
`verifier`.

```bash
uv run ruff check . && uv run ruff format --check .
```

```bash
uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc2_service_ia bloc3_application
```

```bash
uv run pip-audit --ignore-vuln CVE-2026-137940
```

```bash
uv run pytest --cov --cov-fail-under=80
```

```bash
docker build -t parlia-simple .
```

Sans `DATABASE_URL`, les tests `integration` sont sautés. Pour les lancer
comme sur GitHub, on démarre une base jetable sur un port libre (ici 5440),
on lance les tests, puis on la supprime :

```bash
docker run -d --rm --name parlia-test-db -e POSTGRES_DB=parlia -e POSTGRES_USER=parlia -e POSTGRES_PASSWORD=parlia -p 127.0.0.1:5440:5432 postgres:18-alpine
```

```bash
DATABASE_URL=postgresql://parlia:parlia@localhost:5440/parlia uv run pytest --cov --cov-fail-under=80
```

```bash
docker stop parlia-test-db
```

Les tests créent eux-mêmes les tables (`tests/test_base.py`,
`tests/test_comptes_base.py`, `tests/test_service_ia_base.py`).

**Sur une pull request** : les contrôles s'affichent en bas de la page de la
pull request. En ligne de commande :

```bash
gh pr checks <numéro>
```

**Après une fusion sur `main`** : dans l'onglet « Actions », le passage de
« CI » montre le job `publier` et, dans son résumé, l'adresse de l'image.

Pour récupérer l'image, on se connecte au registre avec un jeton qui a le
droit `read:packages`. Le jeton de `gh` n'a pas ce droit au départ. On
l'ajoute une fois :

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
  est sauté (« skipping »). La capture est dans
  `docs/executions/2026-12-08-ci-cd.md`.
- Le job `publier` ne tourne qu'après une fusion sur `main`. Son premier
  passage date du 8 décembre 2026, au commit `c91af00` : l'image a été
  publiée avec ses deux étiquettes (lancement 48091130766 de GitHub Actions).
  Depuis, chaque fusion publie la sienne.
- Les tests tournent sur Python 3.13, la version de l'image : le fichier
  `.python-version` la fixe, et uv la télécharge sur la machine de GitHub.
  Avant le 14 décembre, rien ne la fixait et les tests tournaient en 3.14.
- La chaîne a déjà refusé une pull request : le 9 décembre, une erreur de
  mise en forme a arrêté le premier job, et les deux suivants n'ont pas été
  lancés. Les sorties sont dans `docs/executions/2026-12-14-chaine-github.md`,
  avec le dernier passage des tests et la liste des images publiées.
- Rien n'interdit encore de fusionner une pull request rouge. Tant que le
  dépôt était privé, GitHub n'y proposait pas la protection de branche sur
  un compte gratuit. Il est public depuis le 15 décembre 2026 : la règle
  devient possible, et elle reste à activer.
- La chaîne livre une image. Elle ne la déploie sur aucun serveur.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de
titres sans saut de niveau. Il n'a pas de figure : les commandes et les
sorties sont en texte. Les tableaux ont une ligne d'en-tête et aucune
cellule fusionnée. Aucune information n'est portée par la couleur seule.
Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en
français et titre renseigné. Recommandations suivies : Atalan, guides
AcceDe pour les documents bureautiques et PDF accessibles ; association
Valentin Haüy, recommandations pour la rédaction de documents accessibles.
