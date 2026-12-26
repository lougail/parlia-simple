# ParlIA

Proposer le ministère compétent pour une question écrite du Sénat.

Un collaborateur de sénateur écrit le titre d'une question, et son texte s'il
l'a. L'application propose les trois ministères les plus probables, chacun avec
un score. La décision reste à la personne.

Une deuxième page répond à une question libre à partir des réponses déjà
publiées des ministres, et montre ses sources.

Les données sont publiques : ce sont les questions publiées par le Sénat
depuis 2017, sous Licence Ouverte. Le modèle apprend sur les questions écrites.

![Architecture de ParlIA en trois blocs](docs/architecture.png)

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Question écrite | Une question qu'un sénateur pose par écrit à un ministre. Elle est publiée au Journal officiel, avec la réponse du ministère |
| Périmètre | Un ministère d'aujourd'hui, avec tous ses anciens noms. Le modèle en connaît 24 |
| API | Un service qu'un programme appelle pour obtenir des données ou une réponse |
| JSON | Un format de texte pour échanger des données entre programmes |
| Jeton JWT | Un petit texte signé que l'API remet après la connexion. Il prouve qui appelle, pendant un temps limité |
| Dump | La copie complète d'une base de données, écrite dans un fichier pour être restaurée ailleurs |
| Conteneur | Un programme lancé par Docker dans un espace isolé |
| Notebook | Un cahier où le code et ses résultats se lisent ensemble, dans `notebooks/` |
| Pull request | Une demande de fusion d'un changement dans la branche principale, sur GitHub |
| Chaîne GitHub | Une suite de vérifications que GitHub lance seul, décrite dans `.github/workflows/` |

## Le projet, rangé comme la certification

| Bloc | Dossier | Ce qu'il fait | Fichiers à lire |
|---|---|---|---|
| 1 · Les données | `bloc1_donnees/` | Collecte des trois sources, base PostgreSQL, API de données | `collecte.py`, `collecte_base_senat.py`, `schema.sql`, `api_donnees.py` |
| 2 · Le modèle d'IA | `bloc2_modele/`, `bloc2_service_ia/` | Préparation du texte, entraînement, API du modèle, prototype Streamlit, service d'IA du marché | `preparer_texte.py`, `entrainer.py`, `comparer_aux_reponses.py`, `api_modele.py`, `prototype_streamlit.py`, `repondre.py`, `client_mistral.py` |
| 3 · L'application | `bloc3_application/`, `monitoring/` | Application web, comptes, Prometheus, Grafana | `app.py`, `comptes.py`, `monitoring/alertes.yml` |
| Partagé | `commun/` | La connexion à la base, la sécurité JWT, le blocage des connexions, la limite de questions, l'appel à l'API du modèle | `securite.py`, `blocage.py`, `limite_de_questions.py` |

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
| [Les requêtes SQL](docs/requetes-sql.md) | Les requêtes principales, leurs filtres, leurs jointures et leurs index |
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
| [Les maquettes des écrans](docs/maquettes/) | Les sept écrans dessinés, les couleurs, les polices et les tailles |
| [L'écoconception](docs/ecoconception.md) | Le poids des pages mesuré, les choix sobres, ce qui pourrait être mieux |
| [L'incident du remaniement](docs/incidents/2026-12-remaniement.md) | Un incident reproduit, diagnostiqué et corrigé (ticket #4) |

## Bloc 1 · Les données

**La collecte** réunit trois sources de nature différente :

| Source | Nature | Ce qu'elle apporte | Script |
|---|---|---|---|
| data.gouv.fr | une API REST | l'adresse à jour du fichier du Sénat | `collecte.py` |
| Le fichier CSV du Sénat | un fichier de données | les questions de l'année écoulée | `collecte.py` |
| La base complète du Sénat | une base de données PostgreSQL | le texte de chaque question, et les années depuis 2017 | `mettre_a_jour_base_senat.py`, qui lance `collecte_base_senat.py` |

**Le fichier CSV.** `collecte.py` fait quatre étapes :

1. il demande à l'API de data.gouv.fr l'adresse du fichier des questions ;
2. il télécharge ce fichier CSV sur le site du Sénat ;
3. il le nettoie avec pandas : sept colonnes gardées, sans le nom du sénateur,
   et sans les questions de rappel ;
4. il range chaque question dans PostgreSQL.

Le fichier est en Windows-1252, avec des points-virgules : c'est écrit dans le code.

**La base complète du Sénat.** `mettre_a_jour_base_senat.py` télécharge le
dump publié par le Sénat et le restaure dans une base à part (`senat_source`).
Il lance ensuite la collecte, puis efface la copie.

`collecte_base_senat.py` lit les questions dans cette copie. Une requête SQL
commentée (`requete_base_senat.sql`) choisit les questions écrites depuis 2017,
sans l'auteur. Le script les lit par lots de 5 000. Il les nettoie et les range
avec les fonctions de `collecte.py` : les deux sources suivent la même règle.

**Deux règles de nettoyage.**

- Une question présente dans les deux sources n'est rangée qu'une fois.
- Une question de rappel n'est pas rangée. C'est une question restée sans
  réponse, que le sénateur dépose à nouveau sous le même titre. Le 9 décembre
  2026, cela fait 5 950 des 53 505 questions écrites depuis 2017.

Le détail : `docs/collecte-et-nettoyage.md` (les commandes, l'enchaînement, le
nettoyage) et `docs/requetes-sql.md` (chaque requête et ses index).

**La base** (`schema.sql`) a cinq tables. Les deux premières sont dans le
schéma ci-dessous. Une question est déposée auprès d'un ministère. Elle reçoit
sa réponse d'un ministère, parfois d'un autre. Le texte vient de la base du
Sénat : il reste vide pour les questions qui n'y sont pas encore. La table
`reponse` garde le texte de la réponse du ministre, lui aussi venu de la base
du Sénat. La table `embedding_question` garde le vecteur de chaque question
qui a une réponse, pour la chercher par le sens. La table
`proposition_service_ia` garde les propositions du service d'IA du marché
(`docs/service-ia.md`).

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

**Les périmètres.** Les noms de ministères changent à chaque gouvernement. Le
fichier `perimetres.csv` range les 195 noms connus depuis 2017 dans 24
périmètres stables. Par exemple, « Solidarités et santé » est rangé dans
« Santé, familles et autonomie ». C'est ce périmètre que le modèle apprend.

**L'API de données** (`api_donnees.py`) sert les questions en JSON :
`GET /questions` pour la liste, et `GET /questions/{reference}` pour une
question avec son texte. Elle demande un jeton.

## Bloc 2 · Le modèle d'IA

**Ce que lit le modèle.** L'entraînement (`entrainer.py`) lit dans la base le
titre et le texte des questions qui ont reçu une réponse, avec leur périmètre.

Avant l'entraînement, `preparer_texte.py` retire du texte la formule
d'ouverture (« M. X attire l'attention de M. le ministre de Y sur… »). Ainsi, le
modèle ne lit ni l'auteur, ni le ministre choisi au dépôt. La même fonction
sert à la prédiction.

**Le modèle** tient en deux pièces :

1. **TF-IDF** transforme le titre et le texte en nombres : chaque mot reçoit
   un poids, plus fort s'il est fréquent dans la question et rare dans les
   autres ;
2. **une régression logistique** donne une probabilité pour chaque périmètre.

**La mesure, sur un tirage au hasard.** Le modèle apprend sur 80 % des
exemples et se mesure sur les 20 % restants, tirés au hasard. Les scores sont
écrits dans `modele/scores.json`.

Trois scores sont donnés :

- **le premier rang** : la part des questions où la première proposition est
  la bonne ;
- **dans les trois propositions** : la part des questions où la bonne réponse
  est parmi les trois ;
- **le F1 macro** : un score calculé pour chaque périmètre, puis moyenné. Un
  petit périmètre compte autant qu'un grand.

Le 9 décembre 2026, sur la base du Sénat du jour, le modèle apprend sur 32 285
questions écrites depuis 2017 (sans les questions de rappel) et 24 périmètres.
Il obtient un score de 0,734 : la bonne réponse 73,4 fois sur 100.

| Test tiré au hasard | Premier rang | Dans les trois propositions | F1 macro |
|---|---:|---:|---:|
| Titre et texte | 0,734 | 0,946 | 0,683 |
| Premier modèle (7 décembre) : titre seul, un an, 2 864 questions | 0,47 | 0,65 | 0,41 |

Les lignes sont lues dans l'ordre des références. Deux entraînements sur les
mêmes données tirent donc les mêmes questions de test et donnent les mêmes
scores. Le gain vient d'abord du nombre d'exemples, puis du texte. Les sorties
complètes et les commandes : `docs/executions/2026-12-09-base-du-jour.md`.

**La mesure, sur les douze derniers mois.** Le tirage au hasard surestime le
modèle : en service, il lit des questions nouvelles. Le score à retenir est
donc celui des douze derniers mois. Le modèle apprend sur tout ce qui est
publié avant (30 481 questions) et se mesure sur les 1 804 questions publiées
depuis :

| Test sur les douze derniers mois | Premier rang | Dans les trois propositions | F1 macro |
|---|---:|---:|---:|
| Titre et texte | 0,708 | 0,940 | 0,648 |
| Le même modèle, avec le titre seul | 0,565 | 0,804 | 0,514 |
| Le périmètre choisi par le sénateur au dépôt | 0,795 | — | — |
| Le dépôt, puis les deux premiers choix du modèle | — | 0,971 | — |

Quand le sénateur a déjà choisi un ministère, son choix est le meilleur
premier rang. Le modèle apporte alors les deux autres propositions. Ces
mesures sont dans `notebooks/02-entrainer-et-comparer.ipynb`, sections 6, 10
et 14, avec leurs sorties gardées.

**La mesure, sur les réponses arrivées depuis** (`comparer_aux_reponses.py`).
Quand une réponse paraît, on sait enfin quel ministère a répondu. Le script
compare ce ministère aux trois propositions du modèle, pour des questions qu'il
n'a jamais apprises. Le 25 décembre, sur 157 questions, le bon ministère était
premier 114 fois et dans les trois 150 fois
(`docs/executions/2026-12-25-comparaison-aux-reponses.md`).

**L'API du modèle** (`api_modele.py`) : `POST /predire` reçoit un titre, et un
texte facultatif. Elle rend trois ministères, avec pour chacun les mots de la
question qui ont le plus compté, trois au plus, et leur poids. Un mot qui pèse
moins de 0,10 n'est pas rendu. Elle demande un jeton.

**Le prototype** (`prototype_streamlit.py`) : une page pour essayer le modèle,
écrite en Python avec Streamlit, sans HTML. Il appelle l'API du modèle.

**Le service d'IA du marché** (`bloc2_service_ia/`) : Mistral Small 4. Il
répond à une question à partir des réponses déjà publiées par les ministres,
en citant ses sources (`repondre.py`). On pose sa question dans
l'application, sur la page « Interroger les réponses ». Il faut d'abord
calculer le vecteur de chaque question qui a une réponse. La seconde commande
pose une question sans l'application, depuis un terminal :

```bash
uv run --env-file .env python -m bloc2_service_ia.calculer_les_embeddings
uv run --env-file .env python -m bloc2_service_ia.repondre "Que fait l'État contre le frelon asiatique ?"
```

La collecte du vendredi relance la première commande en dernier : elle ne
calcule que les questions qui n'ont pas encore de vecteur. Sans cela,
`repondre` ne verrait pas les réponses arrivées depuis.

Le service sait aussi proposer un périmètre pour les questions sans réponse,
qu'une personne valide ensuite avec `valider`. Deux commandes l'appellent pour
cela. `mesurer` a tourné une fois contre le vrai service, le 10 décembre 2026,
sur 24 questions. `etiqueter` n'a tourné que contre un faux service.

Sa clé est `MISTRAL_API_KEY`. Tout est dans `docs/service-ia.md`.

## Bloc 3 · L'application

**L'application** (`app.py`) : on crée son compte, on se connecte, on écrit un titre (et le texte,
si on l'a), et on voit trois ministères, le premier en grand, chacun avec une
barre pour son score et, dessous, les mots de la question qui ont le plus
compté, avec leur poids. On clique ensuite sur le ministère qu'on retient, ou
sur « Aucun des trois » : ce choix est gardé, et il dit si l'outil aide
vraiment. On voit aussi son historique, qui ne garde que le titre, la
première proposition et le choix : un clic sur un titre repose la question,
sans son texte. Tant
qu'aucune proposition n'est affichée, la page propose trois titres à essayer.

**Interroger les réponses** (`/reponses`) : le deuxième lien du menu. On tape une
question, et la page affiche une réponse tirée des réponses publiées des
ministres, puis ses sources, chacune avec son lien vers le site du Sénat. Si
rien d'assez proche n'a été publié, elle dit qu'elle ne sait pas. La question
part chez Mistral AI. Ni elle ni la réponse ne sont gardées. Chaque question se
paie : un compte en pose 20 par heure au plus.
Cette page a besoin de la clé `MISTRAL_API_KEY` et des vecteurs (plus haut,
« Le service d'IA du marché »). Sans eux, elle affiche un message, et le reste
de l'application marche.

- Une personne crée elle-même son compte sur la page « Créer un compte »
  (`/inscription`), avec le lien de la page de connexion. Ce compte a
  toujours le rôle `utilisateur`. La page ne dit pas qu'un email a déjà un
  compte, mais la réponse diffère quand même : quelqu'un peut encore tester
  une adresse. Un frein limite ces essais à cinq envois par quinze minutes
  et par adresse.
- Les mots de passe sont hachés avec bcrypt (`comptes.py`) : la base ne garde
  qu'une empreinte, d'où l'on ne peut pas retrouver le mot de passe.
- Après la connexion, le navigateur garde un jeton dans un cookie protégé
  (`HttpOnly`, `SameSite=Lax`).
- Ce jeton porte l'audience « application ». Copié depuis le navigateur, il ne
  sert donc pas à appeler les API.
- Deux rôles : `utilisateur` et `administrateur`. Un administrateur voit le
  lien « Administration » dans le menu. Sur cette page (`/administration`), il
  voit les comptes, en crée, change leur rôle et les supprime. Un utilisateur
  qui tape l'adresse reçoit une page 403 « Accès refusé ». Le rôle est lu
  dans la base à chaque page : un changement compte tout de suite.

**La surveillance** :

- chaque service publie ses mesures sur `/metrics` ;
- **Prometheus** lit ces mesures toutes les 15 secondes. Il vérifie cinq
  alertes (`monitoring/alertes.yml`) : un service arrêté, des erreurs 5xx, un
  modèle qui se trompe trop souvent, un modèle qui hésite, un ministère sans
  périmètre ;
- **Grafana** les affiche dans le tableau de bord « ParlIA · surveillance » ;
- chaque service écrit son **journal** (`logging`, même format partout, défini
  dans `commun/journal.py`). Il note le démarrage, une base injoignable, une
  prédiction, un appel au service d'IA, un jeton ou une connexion refusés, une
  inscription réussie ou refusée, un identifiant bloqué. Il ne
  note jamais le titre d'une question, un e-mail ni un mot de passe.

Chaque mesure, son seuil et son alerte, l'installation et l'usage :
`docs/surveillance.md`.

**Un incident corrigé.** Après un remaniement, les questions d'un nouveau
ministère étaient écartées de l'entraînement sans que rien ne le signale.
Depuis la correction, la collecte prévient, et l'alerte
`MinistereSansPerimetre` sonne (ticket #4,
`docs/incidents/2026-12-remaniement.md`).

## La sécurité, la même dans les trois blocs

**Le jeton.** Chaque API refuse un appel sans jeton JWT (`commun/securite.py`) :

1. le client envoie son nom et son mot de passe à `POST /token` ;
2. l'API rend un jeton signé, valable 30 minutes ;
3. le client met ce jeton dans l'en-tête `Authorization: Bearer <jeton>` ;
4. l'API vérifie la signature et la date avant de répondre. Sinon : 401.

**Le blocage des connexions** (`commun/blocage.py`). L'identifiant est le nom
envoyé à `POST /token`, ou l'email envoyé à la page de connexion. Après cinq
mots de passe faux d'affilée pour un même identifiant, depuis une même
adresse, tout essai de cet identifiant depuis cette adresse est refusé pendant 15 minutes, même avec
le bon mot de passe. Chaque échec est noté dans le journal.

**Les secrets** sont dans le fichier `.env`, jamais dans le code ni dans Git.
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

`MISTRAL_API_KEY` peut rester vide : seuls la page « Interroger les réponses »,
les commandes de `bloc2_service_ia/` et la dernière étape de la collecte en ont
besoin. Sans clé, la collecte range les données, puis signale un échec. Pour créer la clé :
`docs/service-ia.md`. Après l'avoir ajoutée, relancer l'application avec
`docker compose up -d application`.

Pour tirer un secret au hasard :

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 2. Installer, collecter, entraîner

Installer les dépendances :

```bash
uv sync
```

Démarrer la base :

```bash
docker compose up -d db
```

Rejouer `schema.sql`. Sur une base plus ancienne, cela ajoute ce qui manque
(la colonne `texte`, les tables `reponse` et `embedding_question`),
sans rien effacer. À faire avant les collectes.

```bash
docker compose exec -T db psql -U parlia -d parlia < bloc1_donnees/schema.sql
```

Rejouer aussi `schema_application.sql`. Sur une base plus ancienne, cela ajoute
la colonne `role` des comptes et la colonne `perimetre_choisi` de l'historique,
sans rien effacer. À faire avant de relancer l'application : sans ces colonnes,
l'accueil ne s'ouvre pas.

```bash
docker compose exec -T db psql -U parlia -d parlia < bloc3_application/schema_application.sql
```

Collecter la troisième source, la base complète du Sénat. Une seule commande :

- la télécharge (285 Mo) ;
- la restaure dans une base à part (`senat_source`), par `psql` dans le
  conteneur `db` ;
- lance la collecte des questions écrites depuis 2017, avec leur texte ;
- efface la copie et les fichiers téléchargés, car ils contiennent le nom et
  le groupe politique des sénateurs.

La base `db` doit tourner. Compter une dizaine de minutes.

```bash
uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat
```

L'adresse du fichier se règle par la variable `URL_DUMP_SENAT`. Sans elle,
c'est celle du Sénat. Si le téléchargement ou la restauration échoue, la base
du projet n'est pas touchée, et la commande sort avec le code 1. Le détail :
`docs/collecte-et-nettoyage.md`.

Collecter ensuite les deux autres sources, l'API de data.gouv.fr puis le
fichier CSV. Elles passent après, car le fichier est plus récent que le dump.

```bash
uv run --env-file .env python -m bloc1_donnees.collecte
```

Entraîner le modèle, en trois étapes : contrôler les données, entraîner, puis
comparer le score au seuil. « && » arrête tout à la première étape refusée :

```bash
uv run --env-file .env python -m bloc2_modele.verifier_les_donnees \
  && uv run --env-file .env python -m bloc2_modele.entrainer \
  && uv run python -m bloc2_modele.valider_le_modele
```

Si un modèle est déjà en place, le nouveau ne le remplace que s'il ne perd
pas plus d'un point sur cent. Sinon, l'ancien reste. Si c'est la dernière
étape qui refuse, sous le seuil de 0,90, il faut effacer `modele/modele.joblib`
et `modele/scores.json` : ce modèle-là est déjà enregistré.

L'entraînement occupe un peu plus de 3 Go de mémoire. Sur une machine de
4 Go, Linux l'arrête sans message : je l'ai vu en préproduction
(`docs/executions/2026-12-11-preproduction-azure.md`). Dans ce cas, entraîner
sur un autre poste, puis copier `modele/modele.joblib` et `modele/scores.json`
dans le dossier `modele/` de la machine.

Créer le premier administrateur de l'application :

```bash
uv run --env-file .env python -m bloc3_application.comptes prenom.nom@exemple.fr --admin
```

Sans `--admin`, la même commande crée un utilisateur. Elle demande le mot de
passe du compte au clavier (12 caractères au moins). Il ne s'affiche pas
pendant la frappe. Les comptes suivants peuvent se créer sur la page
« Administration » de l'application. Chaque personne peut aussi créer son
propre compte d'utilisateur sur la page « Créer un compte »
(http://localhost:8002/inscription).

### 3. Lancer les sept services

Avant de commencer, vérifier que les ports 3000, 5434, 8000, 8001, 8002, 8501 et
9090 sont libres, par exemple avec `lsof -nP -iTCP:8000 -sTCP:LISTEN`. Si un
autre programme en occupe un, Docker démarre quand même le service sans le
dire. L'adresse du tableau ci-dessous ouvre alors l'autre programme.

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

La collecte est automatique : chaque vendredi à 7 h 30, le planificateur du
Mac (`launchd`) lance `planification/collecte.sh`. Le vendredi, car les
questions écrites paraissent au Journal officiel le jeudi. Le script démarre
la base si besoin, puis lit les trois sources :

1. la base complète du Sénat : les questions écrites, leur texte et les
   réponses des ministres ;
2. l'API de data.gouv.fr, qui donne l'adresse du fichier CSV ;
3. le fichier CSV : les questions orales, et l'adresse des pages du Sénat.

Une question déjà en base est complétée, une nouvelle est ajoutée. Le script
efface ensuite l'historique de l'application qui a plus de 12 mois
(`docs/rgpd.md`, procédure 1), puis compare les propositions du modèle aux
réponses arrivées depuis son entraînement (`docs/surveillance.md`). Pour finir, il calcule chez Mistral le vecteur
des nouvelles réponses, pour que la page « Interroger les réponses » les
trouve. Ce service est payant : moins d'un centime de dollar par semaine, mais
environ 1,40 $ et une demi-heure la première fois, quand aucun vecteur n'est
calculé.

**L'installer**, une seule fois, depuis la racine du dépôt. La première
commande crée le dossier du journal. La deuxième copie la programmation, avec
les chemins de l'ordinateur. La troisième la donne à `launchd` :

```bash
mkdir -p journaux ~/Library/LaunchAgents
sed -e "s|__DOSSIER__|$PWD|g" -e "s|__UV__|$(dirname "$(command -v uv)")|g" planification/collecte.plist > ~/Library/LaunchAgents/parlia.collecte.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/parlia.collecte.plist
```

**La lancer tout de suite**, sans attendre vendredi :

```bash
./planification/collecte.sh
```

**Savoir si elle a marché.** Le vendredi, le résultat est à la fin de
`journaux/collecte.log` ; à la main, il s'affiche dans le terminal. En cas
d'échec, une notification s'affiche : il suffit de relancer la commande.
Docker doit être ouvert. Si le Mac dort, la collecte part à son réveil ;
s'il est éteint, celle de la semaine suivante rattrape tout.

**La désinstaller.** La première commande arrête la programmation, la
deuxième l'empêche de revenir au prochain démarrage :

```bash
launchctl bootout gui/$(id -u)/parlia.collecte
rm ~/Library/LaunchAgents/parlia.collecte.plist
```

Un seul geste reste à la main : refaire **le vrai modèle**, une fois par mois
ou quand une alerte sonne. On regarde d'abord dans Grafana ce que vaut le modèle
en place, sur les réponses arrivées depuis son entraînement. Pour refaire cette
comparaison sans attendre vendredi :

```bash
uv run --env-file .env python -m bloc2_modele.comparer_aux_reponses
```

On suit ensuite les trois étapes de la partie « Entraîner le modèle », plus
haut. On relit ses scores, puis on le met en service avec
`docker compose restart api-modele`. On relance enfin la comparaison, avec la
même commande : elle repart de zéro, et l'alerte de l'ancien modèle s'éteint.

Chaque lundi, une chaîne GitHub refait aussi le modèle complet, dans une base
jetable (voir « La chaîne du modèle », plus bas). Elle montre ce que vaudrait un
nouveau modèle. Elle ne remplace pas celui qui est en service.

### 5. La préproduction

Le projet tourne aussi sur une machine Azure (Ubuntu 24.04, 2 cœurs, 4 Go),
installée en suivant les étapes 1 à 3 de cette page. Une seule chose change :
le modèle est entraîné sur mon poste, puis copié sur la machine, qui n'a pas
assez de mémoire pour l'entraîner.

Les ports restent fermés à Internet, comme sur mon poste. Pour ouvrir
l'application depuis un autre ordinateur, je passe par un tunnel SSH : il
relie un port de mon poste au même service sur la machine.

```bash
ssh -i <clé> -N -L 18002:localhost:8002 -L 13000:localhost:3000 azureuser@<adresse>
```

Tant que cette commande tourne, l'application répond sur
http://localhost:18002 et Grafana sur http://localhost:13000.

La machine s'éteint seule chaque soir à 23 heures. Après un arrêt, les
services se relancent avec `docker compose up -d`. La préproduction n'a ni clé
Mistral ni vecteurs : la commande `repondre` n'y tourne pas, et la page
« Interroger les réponses » y affiche un message.

L'installation, avec ses sorties :
`docs/executions/2026-12-11-preproduction-azure.md`.

## Les tests

```bash
uv run pytest --cov
```

Chaque fichier de tests, ce qu'il vise et la lecture du dernier passage :
`docs/plan-de-tests.md`.

Les tests simulent le réseau et la base. Les 44 tests marqués `integration`
utilisent une vraie base : ils tournent quand `DATABASE_URL` est donnée, et sur
GitHub Actions.

**Sur GitHub.** À chaque pull request, GitHub lance aussi ruff (le style),
bandit (la sécurité du code) et pip-audit (les failles connues des
bibliothèques), puis construit l'image Docker
(`.github/workflows/ci.yml`). Après chaque fusion sur `main`, et seulement si
les tests passent, il publie l'image sur `ghcr.io/lougail/parlia-simple`. Elle
porte deux étiquettes : `latest` et le numéro du commit. Les étapes, les
déclencheurs, les permissions et la façon de tester la chaîne :
`docs/ci-cd.md`.

## La chaîne du modèle

Une deuxième chaîne GitHub (`.github/workflows/modele.yml`) refait le chemin du
modèle sur une machine neuve :

1. la collecte de la base complète du Sénat, puis du fichier CSV ;
2. le contrôle des données (`bloc2_modele/verifier_les_donnees.py`) ;
3. l'entraînement ;
4. la validation contre un seuil fixé à l'avance
   (`bloc2_modele/valider_le_modele.py`) ;
5. le modèle et ses scores, gardés 30 jours.

Elle prend moins de dix minutes. Elle se lance à la main, par un calendrier réglé sur chaque lundi, et quand
le code du modèle ou `perimetres.csv` change. Le détail :
`docs/chaine-du-modele.md`.

## Les limites connues

- La collecte automatique tourne sur l'ordinateur du développeur : il doit
  être allumé, avec Docker ouvert. La préproduction n'a ni collecte
  programmée, ni tri automatique de l'historique.
- La formule d'ouverture n'est pas reconnue dans 0,78 % des textes : ils
  restent entiers.
- Le découpage 80/20 d'`entrainer.py` est tiré au hasard, pas dans le temps.
  Son premier rang (0,734) est donc plus haut que celui des douze derniers
  mois (0,708), mesuré dans le notebook.
- Quand le sénateur a déjà choisi un ministère au dépôt, ce choix est le bon
  79,5 fois sur 100, plus souvent que le premier choix du modèle (70,8).
  L'application ne s'en sert pas encore.
- Les alertes s'affichent dans Prometheus, sans envoi de message.
- Le blocage des connexions compte les essais dans la mémoire de chaque
  service : il repart de zéro quand le service redémarre. Il dépend aussi de
  l'adresse de l'appelant : un intrus qui change d'adresse recommence à zéro.
  Le frein de l'inscription a les mêmes limites.
- L'application n'envoie aucun email. Elle ne vérifie donc pas que la
  personne qui crée un compte possède l'adresse qu'elle tape. Un
  administrateur peut supprimer un compte créé avec l'adresse d'un autre.
- Sur la page « Interroger les réponses », la limite de 20 questions par heure
  est par compte, et elle est comptée dans la mémoire du service : elle repart
  de zéro quand il redémarre. L'application n'a pas de plafond global de
  dépense : il se règle dans la console de Mistral.
- Après un nouvel entraînement, l'API du modèle doit être redémarrée :
  `docker compose restart api-modele`.
