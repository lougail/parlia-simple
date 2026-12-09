# La collecte et le nettoyage des données

Cette page dit comment ParlIA réunit trois sources en un seul jeu de données :
ce qu'il faut installer, les commandes, l'ordre des étapes, et chaque choix de
nettoyage.

## Les trois sources

| Source | Nature | Ce qu'elle apporte | Script |
|---|---|---|---|
| L'API de data.gouv.fr | un service web (API REST) | l'adresse à jour du fichier du Sénat | `bloc1_donnees/collecte.py`, étape 1 |
| Le fichier CSV du Sénat | un fichier de données | les questions de l'année écoulée, mis à jour chaque jour | `bloc1_donnees/collecte.py`, étapes 2 à 4 |
| La base complète du Sénat | une base de données PostgreSQL | le texte complet de chaque question, et les années depuis 2017 | `bloc1_donnees/mettre_a_jour_base_senat.py`, puis `bloc1_donnees/collecte_base_senat.py` |

Les trois finissent dans la même table `question` de la base de ParlIA, avec
les mêmes règles de nettoyage : c'est l'agrégation.

## Ce qu'il faut installer

- **Python 3.13** et **uv**, qui installe les dépendances aux versions exactes
  de `uv.lock` : `uv sync`.
- Les bibliothèques utilisées par la collecte (dans `pyproject.toml`) :
  `requests` (l'API et le fichier), `pandas` (le nettoyage), `psycopg`
  (PostgreSQL).
- **Docker**, pour la base PostgreSQL 18 : `docker compose up -d db`.
- Pour la troisième source seulement : rien de plus. La commande
  `mettre_a_jour_base_senat` télécharge elle-même le dump du Sénat,
  `questions.zip` (285 Mo, 952 Mo une fois décompressé, le 9 décembre 2026),
  publié sur [data.senat.fr](https://data.senat.fr/la-base-questions/).

## Les variables d'environnement

Elles sont lues dans le fichier `.env` (voir le README), jamais écrites dans le code.

| Variable | Utilisée par | Exemple |
|---|---|---|
| `DATABASE_URL` | les deux scripts : la base de ParlIA, où l'on range | `postgresql://parlia:<mot de passe>@localhost:5434/parlia` |
| `SENAT_SOURCE_URL` | `mettre_a_jour_base_senat.py` et `collecte_base_senat.py` : la copie de la base du Sénat, qu'on crée, lit puis efface | `postgresql://parlia:<mot de passe>@localhost:5434/senat_source` |
| `URL_DUMP_SENAT` (facultative) | `mettre_a_jour_base_senat.py` : l'adresse de l'archive | `https://data.senat.fr/data/questions/questions.zip`, la valeur par défaut |

Deux noms différents pour deux bases : on ne peut pas, par mégarde, ranger
dans la base du Sénat ou lire dans celle de ParlIA. La commande de mise à
jour refuse aussi de tourner si le nom de la base de `SENAT_SOURCE_URL` ne
commence pas par `senat_source`, ou s'il est celui de la base du projet :
c'est la base qu'elle efface, au début et à la fin. `postgres` ou
`template1` ne peuvent donc pas être effacées par erreur.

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

3. Source 3 : la mise à jour de la base complète du Sénat, en une commande.

   ```bash
   uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat
   ```

   Elle fait six étapes (`bloc1_donnees/mettre_a_jour_base_senat.py`) :

   1. elle télécharge `questions.zip` dans un dossier temporaire, à l'adresse
      de la variable `URL_DUMP_SENAT`, ou à celle du Sénat
      (`https://data.senat.fr/data/questions/questions.zip`) si elle manque ;
   2. elle en sort `questions.sql`, et rien d'autre ;
   3. elle efface une ancienne copie, puis crée une base vide à part, au nom
      lu dans `SENAT_SOURCE_URL` (`senat_source`). Le dump donne ses tables à
      un rôle `opendata` : elle le crée s'il manque ;
   4. elle restaure le dump avec `psql`, lancé **dans le conteneur `db`** du
      Docker Compose (`docker compose exec -T db psql …`). C'est la façon la
      plus simple : `psql` n'a pas besoin d'être installé sur l'ordinateur, et
      c'est la commande qu'on tapait à la main. Puis elle vérifie que la table
      des questions existe et n'est pas vide, et dit combien elle en compte ;
   5. elle lance la collecte (`collecte_base_senat.py`, ci-dessous) ;
   6. elle efface la base `senat_source` et les fichiers téléchargés, même si
      une étape a échoué : ils contiennent le nom et le groupe politique des
      sénateurs (procédure de tri n° 4, `docs/rgpd.md`).

   Si le téléchargement, l'archive ou la restauration échoue, la collecte ne
   tourne pas : la base du projet n'est pas touchée. Le journal dit pourquoi
   (réseau en panne, réponse 404, archive sans `questions.sql`, archive
   abîmée, `psql` en échec, table absente ou vide) et la commande sort avec le
   code 1. Le journal ne recopie jamais ce que `psql` écrit : un message
   d'erreur peut citer une ligne du dump, donc le nom d'un sénateur. Il en
   donne seulement le nombre ; deux sont attendues, des droits donnés à un
   rôle `postgres` absent, sans effet sur les données. Au-delà de deux, le
   journal écrit un avertissement : la copie est peut-être incomplète.

   Si l'effacement de la copie échoue à la fin (la base redémarre, par
   exemple), le journal écrit que la copie n'est **pas** effacée et donne la
   commande à lancer à la main, `DROP DATABASE senat_source WITH (FORCE)`
   (procédure de tri n° 4), puis la commande s'arrête sur l'erreur.

   Il faut environ 1,3 Go de place libre dans le dossier temporaire le temps
   de la commande (l'archive est effacée dès que le dump en est sorti).

4. Pour les notebooks seulement, qui lisent aussi dans la copie du Sénat les
   colonnes de transmission (notebook 01) et les questions de 2012 à 2016
   (notebook 02) : la restaurer à la
   main, lancer les notebooks, puis appliquer la procédure de tri n° 4.

   ```bash
   curl -O https://data.senat.fr/data/questions/questions.zip
   ```

   ```bash
   unzip questions.zip questions.sql
   ```

   ```bash
   docker compose exec -T db psql -U parlia -d parlia -c "CREATE ROLE opendata" -c "CREATE DATABASE senat_source"
   ```

   ```bash
   docker compose exec -T db psql -U parlia -d senat_source -q < questions.sql
   ```

   Après les notebooks : `docker compose exec -T db psql -U parlia -d parlia -c "DROP DATABASE senat_source"`, puis `rm questions.zip questions.sql`.

5. Sources 1 et 2 : l'API de data.gouv.fr, puis le fichier CSV.

   ```bash
   uv run --env-file .env python -m bloc1_donnees.collecte
   ```

Pourquoi la base du Sénat avant le fichier : le fichier est plus récent. Quand
les deux sources donnent un ministère de réponse, celui de la dernière
collecte reste : le fichier passe donc en dernier (voir « Les doublons entre
sources »). Chaque commande peut se relancer.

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
| Lire 8 colonnes sur 21 (fichier) ou sur 58 (base), en ranger 7 | `COLONNES`, `requete_base_senat.sql` | On ne garde que ce qui sert. Jamais l'auteur ni son groupe politique (RGPD, minimisation). La huitième, la référence de la question rappelée, ne sert qu'à écarter les rappels |
| Donner aux colonnes le nom de la base (`reference`, `titre`…) | `nettoyer()`, `AS` dans la requête | Les deux sources arrivent sous la même forme |
| Enlever les espaces au début et à la fin | `nettoyer_les_lignes()` | La base du Sénat écrit parfois « Intérieur » avec une espace à la fin : sans cette règle, ce serait un autre ministère |
| Une case vide ou faite d'espaces devient `None` | `nettoyer_les_lignes()` | PostgreSQL la range en `NULL`, la valeur « absente » |
| Écarter une ligne sans référence ou sans titre | `nettoyer_les_lignes()` | Sans référence, pas de clé ; sans titre, rien à apprendre |
| Écarter une question de rappel | `nettoyer_les_lignes()` | Elle reprend une question restée sans réponse (voir ci-dessous) |
| Une référence en double ne garde que sa première ligne | `nettoyer_les_lignes()` | La référence est la clé primaire |
| Les dates au format date, sans l'heure | `::date` dans la requête | L'heure est toujours minuit dans le dump |
| Ranger chaque nom de ministère dans un périmètre | `perimetres.csv`, `id_du_ministere()` | Voir ci-dessous |

### Les questions de rappel

Quand une question écrite reste sans réponse, son auteur peut la redéposer :
c'est une **question de rappel**. Elle a le même titre que la question
d'origine, et son texte se contente de la citer (« … rappelle les termes de sa
question n° … sous le titre … »). Les deux sources la reconnaissent de la
même façon : la référence de la question rappelée est remplie
(`refquerappelee` dans la base du Sénat, « Référence de la question
rappelée » dans le fichier CSV). Le motif du texte, lui, ne suffit pas : il
rate 29 rappels et en voit 5 de trop.

Le 9 décembre 2026 : 5 950 des 53 505 questions écrites depuis 2017 de la base
du Sénat sont des rappels, dont 3 799 ont une réponse ; 493 des 4 132
questions écrites du fichier CSV.

**Le choix : les écarter à la collecte.** On aurait pu les garder avec une
colonne de plus et les écarter à l'entraînement. Les écarter dès le nettoyage
est plus simple et pareil pour les deux sources : une seule règle, dans
`nettoyer_les_lignes()`, et le modèle de données ne change pas. Ce qu'on perd
ne sert à rien : un rappel n'apporte aucun mot nouveau au modèle, presque
toujours la même réponse que la question d'origine (3 793 des 3 797 paires
répondues ont le même ministère de réponse), et, au tirage au hasard, il peut tomber dans
le test pendant que sa question d'origine est dans l'apprentissage. L'API de
données ne sert plus les rappels non plus : la question d'origine, avec le
même titre, y est.

Une base remplie avant le 9 décembre 2026 garde les rappels déjà rangés : la
collecte ajoute et met à jour, elle n'efface jamais. Sans la base du Sénat, on
ne sait pas les retrouver tous : le texte d'un rappel (« … les termes de sa
question n° … ») en rate une trentaine, et une question venue du fichier CSV
seul n'a pas de texte. Pour repartir d'une base propre, vider une fois les
questions **qui n'ont pas de proposition du service d'IA**, puis relancer les
deux collectes :

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DELETE FROM question AS q WHERE NOT EXISTS (SELECT 1 FROM proposition_service_ia AS p WHERE p.reference = q.reference)"
```

Ne pas vider la table `proposition_service_ia` : elle garde les propositions
du service d'IA qu'une personne a validées ou refusées, qu'aucune collecte ne
recrée. Les rappels qui ont une proposition restent en base : on les
reconnaît à la main, à leur texte, si besoin.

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
périmètres stables d'aujourd'hui, par exemple « Solidarités et santé »
dans « Santé, familles et autonomie ».

Les 137 noms ajoutés le 8 décembre 2026 suivent la succession des ministères
tenue par le Sénat (chaque ministère y nomme son successeur) ; les cas
ambigus sont tranchés par le domaine. La liste est relisible ligne à ligne.

À chaque collecte, `id_du_ministere()` met à jour le périmètre de chaque
nom. Après un remaniement, on ajoute le nouveau nom dans `perimetres.csv`, on
relance la collecte, et ses questions reçoivent leur périmètre. Un nom
absent du fichier reste sans périmètre, et ses questions ne servent pas à
l'entraînement (`WHERE m.perimetre IS NOT NULL`). L'entraînement ne garde
aussi que les questions écrites (`q.nature = 'QE'`).

### Le texte, avant le modèle

La base garde le texte tel que le Sénat l'a publié. Le modèle, lui, ne lit pas
la formule d'ouverture (« M. X attire l'attention de M. le ministre de Y
sur… ») : elle nomme l'auteur et le ministre choisi au dépôt.
`bloc2_modele/preparer_texte.py` la retire, à l'entraînement comme à la
prédiction. Le 9 décembre 2026, elle laisse la formule entière dans 0,78 %
des 47 555 textes (1,53 % avant l'ajout de « que » et « qu' » aux mots qui
ouvrent le sujet ; « alors que », « ainsi que » et « tandis que » n'ouvrent
pas le sujet). Limite : un « que » relatif placé après un nom coupe le sujet
trop loin dans environ 28 textes (`docs/executions/2026-12-09-base-du-jour.md`). Le 8 décembre,
elle raccourcissait 98,6 % des textes ; sur 20 textes tirés au
hasard, 19 sont coupés juste après la formule et un reste entier
(`docs/executions/2026-12-08-base-senat-et-modele.md`).

Le nom de l'auteur reste donc dans le texte rangé en base. C'est une donnée
publique, celle d'un élu dans sa fonction, publiée sous Licence Ouverte ; on
ne la recopie dans aucune autre colonne, l'API de données ne rend pas le
texte, et le modèle ne lit pas la formule qui la contient.

## Le rythme des collectes

| Quoi | Quand | Commande |
|---|---|---|
| Le fichier CSV | Chaque semaine, le vendredi à 7 h (une ligne dans `crontab -e`, README) | `uv run --env-file .env python -m bloc1_donnees.collecte` |
| La base complète du Sénat, puis le fichier CSV | Une fois par mois, et avant une démonstration | `uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat`, puis la commande du fichier |
| Le vrai modèle | Juste après chaque base complète, et quand une alerte de la surveillance sonne | `uv run --env-file .env python -m bloc2_modele.entrainer`, puis `docker compose restart api-modele` |

Pourquoi deux rythmes : le fichier CSV pèse 1,7 Mo et se collecte en
quelques secondes ; il apporte les questions et les réponses de l'année. La
base complète pèse 285 Mo et prend une dizaine de minutes, le téléchargement
surtout (9 minutes le 9 décembre 2026) ; elle seule apporte le texte. Le
Sénat la met à jour chaque jour, mais un mois de questions sans texte ne
pèse presque rien sur 32 000 exemples : une fois par mois suffit. Avant une
démonstration, une mise à jour donne des chiffres du jour.

Le modèle se refait après la base complète, et pas après le fichier seul :
le fichier n'apporte que des titres. Les alertes qui demandent de le refaire
sont `ConfianceDuModeleBasse` (le score moyen du premier choix baisse) et
`MinistereSansPerimetre`, une fois le nouveau nom rangé dans
`perimetres.csv` et la collecte relancée (`docs/surveillance.md`).

## Le résultat

Le 9 décembre 2026, sur une base jetable, après la mise à jour de la base du
Sénat puis le fichier CSV : 48 653 questions. Les 47 555 questions écrites ont
toutes leur texte ; les 1 098 questions sans texte sont les questions orales
et d'actualité du fichier CSV. 32 285 questions écrites ont une réponse
rattachée à un des 24 périmètres : ce sont les exemples du modèle. Aucun nom
de ministère sans périmètre (195 sur 195). Les sorties et les commandes :
`docs/executions/2026-12-09-base-du-jour.md`.

Le 8 décembre, sur la copie de septembre et avec les questions de rappel, il
y en avait 54 603, dont 52 462 avec texte et 35 987 exemples
(`docs/executions/2026-12-08-base-senat-et-modele.md`).
