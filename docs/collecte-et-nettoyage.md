# La collecte et le nettoyage des données

Cette page dit comment ParlIA réunit trois sources en un seul jeu de données :
ce qu'il faut installer, les commandes, l'ordre des étapes, et chaque choix de
nettoyage.

## Les trois sources

| Source | Nature | Ce qu'elle apporte | Script |
|---|---|---|---|
| L'API de data.gouv.fr | un service web (API REST) | l'adresse à jour du fichier du Sénat | `bloc1_donnees/collecte.py`, étape 1 |
| Le fichier CSV du Sénat | un fichier de données | les questions de l'année écoulée, mis à jour chaque jour | `bloc1_donnees/collecte.py`, étapes 2 à 4 |
| La base complète du Sénat | une base de données PostgreSQL | le texte complet de chaque question, et les années depuis 2017 | `bloc1_donnees/collecte_base_senat.py` |

Les trois finissent dans la même table `question` de la base de ParlIA, avec
les mêmes règles de nettoyage : c'est l'agrégation.

## Ce qu'il faut installer

- **Python 3.13** et **uv**, qui installe les dépendances aux versions exactes
  de `uv.lock` : `uv sync`.
- Les bibliothèques utilisées par la collecte (dans `pyproject.toml`) :
  `requests` (l'API et le fichier), `pandas` (le nettoyage), `psycopg`
  (PostgreSQL).
- **Docker**, pour la base PostgreSQL 18 : `docker compose up -d db`.
- Pour la troisième source seulement : le dump du Sénat, `questions.zip`
  (environ 270 Mo, 940 Mo une fois décompressé), à télécharger sur
  [data.senat.fr](https://data.senat.fr/la-base-questions/).

## Les variables d'environnement

Elles sont lues dans le fichier `.env` (voir le README), jamais écrites dans le code.

| Variable | Utilisée par | Exemple |
|---|---|---|
| `DATABASE_URL` | les deux scripts : la base de ParlIA, où l'on range | `postgresql://parlia:<mot de passe>@localhost:5434/parlia` |
| `SENAT_SOURCE_URL` | `collecte_base_senat.py` : la base du Sénat, qu'on lit | `postgresql://parlia:<mot de passe>@localhost:5434/senat_source` |

Deux noms différents pour deux bases : on ne peut pas, par mégarde, ranger
dans la base du Sénat ou lire dans celle de ParlIA.

## Les commandes, dans l'ordre

1. Démarrer la base. Au premier démarrage, PostgreSQL crée les tables
   (`schema.sql`).

   ```bash
   docker compose up -d db
   ```

2. Mettre à jour les tables d'une base créée avant la troisième source (la
   colonne `texte`). Le fichier peut se rejouer sans risque.

   ```bash
   docker compose exec -T db psql -U parlia -d parlia < bloc1_donnees/schema.sql
   ```

3. Source 3 : restaurer une fois le dump du Sénat dans une base à part,
   `senat_source`. Le dump donne ses tables à un rôle `opendata` : on le crée
   avant. Deux erreurs sur un rôle `postgres` absent s'affichent, sans effet
   sur les données.

   ```bash
   unzip questions.zip
   ```

   ```bash
   docker compose exec -T db psql -U parlia -d parlia -c "CREATE ROLE opendata" -c "CREATE DATABASE senat_source"
   ```

   ```bash
   docker compose exec -T db psql -U parlia -d senat_source -q < questions.sql
   ```

4. Source 3 : la collecte. Elle ouvre la base du Sénat en lecture seule.

   ```bash
   uv run --env-file .env python -m bloc1_donnees.collecte_base_senat
   ```

5. Sources 1 et 2 : l'API de data.gouv.fr, puis le fichier CSV.

   ```bash
   uv run --env-file .env python -m bloc1_donnees.collecte
   ```

Pourquoi la base du Sénat avant le fichier : le fichier est plus récent. Quand
les deux sources donnent un ministère de réponse, celui de la dernière
collecte reste : le fichier passe donc en dernier (voir « Les doublons entre
sources »). Ensuite, seule l'étape 5 a besoin de tourner, par exemple chaque
vendredi : le dump du Sénat n'est publié que de temps en temps. Chaque script
peut se relancer.

## L'enchaînement de chaque script

### `collecte.py` (sources 1 et 2)

1. `trouver_url_du_fichier()` demande à l'API de data.gouv.fr la liste des
   fichiers du jeu « Questions du Sénat », et garde l'adresse de
   `questions-depuis-un-an.csv`. Si le fichier a disparu : une erreur claire.
2. `telecharger()` télécharge le fichier et le lit avec pandas.
3. `nettoyer()` garde 7 colonnes, leur donne leur nom de la base, puis applique
   `nettoyer_les_lignes()`.
4. `charger()` range chaque question dans PostgreSQL.

### `collecte_base_senat.py` (source 3)

1. `main()` lit `SENAT_SOURCE_URL`. Sans elle, le script s'arrête (code 1)
   avec un message.
2. `collecter()` ouvre la base du Sénat et lance la requête de
   `requete_base_senat.sql` (expliquée dans `docs/requetes-sql.md`) avec un
   curseur nommé.
3. Lot par lot (5 000 questions) : `nettoyer_les_lignes()`, puis `charger()`,
   les deux fonctions de `collecte.py`. Le journal dit combien de questions
   sont rangées.
4. Les erreurs : une base qui ne répond pas ou un mot de passe faux
   (`OperationalError`), ou un dump pas restauré (`UndefinedTable`), arrêtent
   le script avec le code 1 et un message dans le journal. Les lots déjà
   rangés le restent : relancer le script complète le reste.

## Les choix de nettoyage

| Règle | Où | Pourquoi |
|---|---|---|
| Lire le fichier en Windows-1252, séparé par des points-virgules | `telecharger()` | C'est le format du Sénat. En UTF-8, les accents seraient faux |
| Garder 7 colonnes sur 21 (fichier) ou sur 58 (base) | `COLONNES`, `requete_base_senat.sql` | On ne garde que ce qui sert. Jamais l'auteur ni son groupe politique (RGPD, minimisation) |
| Donner aux colonnes le nom de la base (`reference`, `titre`…) | `nettoyer()`, `AS` dans la requête | Les deux sources arrivent sous la même forme |
| Enlever les espaces au début et à la fin | `nettoyer_les_lignes()` | La base du Sénat écrit parfois « Intérieur » avec une espace à la fin : sans cette règle, ce serait un autre ministère |
| Une case vide ou faite d'espaces devient `None` | `nettoyer_les_lignes()` | PostgreSQL la range en `NULL`, la valeur « absente » |
| Écarter une ligne sans référence ou sans titre | `nettoyer_les_lignes()` | Sans référence, pas de clé ; sans titre, rien à apprendre |
| Une référence en double ne garde que sa première ligne | `nettoyer_les_lignes()` | La référence est la clé primaire |
| Les dates au format date, sans l'heure | `::date` dans la requête | L'heure est toujours minuit dans le dump |
| Ranger chaque nom de ministère dans un portefeuille | `perimetres.csv`, `id_du_ministere()` | Voir ci-dessous |

### Les doublons entre sources

Une question de l'année écoulée est à la fois dans le fichier CSV et dans la
base du Sénat. Elle n'est rangée qu'une fois : la référence est la clé
primaire, et pour une question déjà en base, la requête d'ajout met à jour la
ligne existante au lieu d'en créer une autre (`ON CONFLICT … DO UPDATE`, dans
`charger()`).

Elle ne met à jour que trois colonnes :

| Colonne | La source qui l'apporte |
|---|---|
| `ministere_reponse_id`, le ministère qui a répondu | les deux ; le fichier CSV connaît les réponses les plus récentes |
| `texte`, le texte de la question | la base du Sénat seulement |
| `url`, l'adresse de la page de la question | le fichier CSV seulement |

Pour ces trois colonnes, la règle est la même : une valeur vide n'efface
jamais une valeur déjà là (`COALESCE`). Le fichier n'efface pas le texte ; la
base, qui n'a ni l'adresse ni une réponse arrivée après son dump, ne les
efface pas. Quand la nouvelle collecte apporte une valeur, elle remplace
l'ancienne. Cela ne compte que pour le ministère de réponse, la seule des
trois colonnes que les deux sources remplissent : d'où l'ordre des commandes,
la base du Sénat d'abord, le fichier, plus récent, ensuite. Quatre tests sur
une vraie base vérifient que rien n'est effacé (`tests/test_base.py`) :

- `test_le_fichier_csv_n_efface_pas_le_texte` : la base du Sénat, puis le
  fichier ; le texte et la réponse restent ;
- `test_la_base_du_senat_n_efface_pas_une_reponse_deja_la` : le fichier, puis
  la base du Sénat ; la réponse reste ;
- `test_l_adresse_du_fichier_csv_est_rangee_apres_la_base_du_senat` : la base
  du Sénat, puis le fichier ; l'adresse est rangée ;
- `test_la_base_du_senat_n_efface_pas_l_adresse_deja_la` : le fichier, puis la
  base du Sénat ; l'adresse reste.

Les autres colonnes (le titre, la nature, la date de publication, le ministère
de dépôt) ne sont pas mises à jour : elles gardent la valeur de la première
collecte qui a rangé la question.

### Le rattachement des ministères

Les noms de ministères changent à chaque gouvernement : 195 noms différents
depuis 2017. Le modèle ne peut pas apprendre 195 classes dont la plupart
n'existent plus. `perimetres.csv` range chaque nom dans un des 24
portefeuilles stables d'aujourd'hui, par exemple « Solidarités et santé »
dans « Santé, familles et autonomie ».

Les 137 noms ajoutés le 8 décembre 2026 suivent la succession des ministères
tenue par le Sénat (chaque ministère y nomme son successeur) ; les cas
ambigus sont tranchés par le domaine. La liste est relisible ligne à ligne.

À chaque collecte, `id_du_ministere()` met à jour le portefeuille de chaque
nom. Après un remaniement, on ajoute le nouveau nom dans `perimetres.csv`, on
relance la collecte, et ses questions reçoivent leur portefeuille. Un nom
absent du fichier reste sans portefeuille, et ses questions ne servent pas à
l'entraînement (`WHERE m.perimetre IS NOT NULL`). L'entraînement ne garde
aussi que les questions écrites (`q.nature = 'QE'`).

### Le texte, avant le modèle

La base garde le texte tel que le Sénat l'a publié. Le modèle, lui, ne lit pas
la formule d'ouverture (« M. X attire l'attention de M. le ministre de Y
sur… ») : elle nomme l'auteur et le ministre choisi au dépôt.
`bloc2_modele/preparer_texte.py` la retire, à l'entraînement comme à la
prédiction. Elle raccourcit 98,6 % des textes ; sur 20 textes tirés au
hasard, 19 sont coupés juste après la formule et un reste entier
(`docs/executions/2026-12-08-base-senat-et-modele.md`).

Le nom de l'auteur reste donc dans le texte rangé en base. C'est une donnée
publique, celle d'un élu dans sa fonction, publiée sous Licence Ouverte ; on
ne la recopie dans aucune autre colonne, l'API de données ne rend pas le
texte, et le modèle ne lit pas la formule qui la contient.

## Le résultat

Le 8 décembre 2026, sur une base jetable : 54 603 questions, dont 52 462 avec
leur texte. 36 902 ont un ministère de réponse rattaché à un des 24
portefeuilles, dont 35 987 questions écrites : ce sont les exemples du modèle. Aucun nom de ministère sans portefeuille.
