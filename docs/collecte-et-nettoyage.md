# La collecte et le nettoyage des données

Cette page explique comment ParlIA réunit trois sources en un seul jeu de
données. Elle donne ce qu'il faut installer, les commandes, leur ordre, et
chaque règle de nettoyage avec sa raison.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| API | Un service qu'un programme appelle pour obtenir des données |
| Fichier CSV | Un tableau écrit en texte, une ligne par question, les colonnes séparées par un signe |
| Dump | La copie complète d'une base de données, écrite dans un fichier pour être restaurée ailleurs |
| Restaurer | Recréer une base à partir de son dump |
| Conteneur | Un programme lancé par Docker dans un espace isolé. Ici, `db` est le conteneur de PostgreSQL |
| Variable d'environnement | Un réglage lu au lancement, hors du code, ici dans le fichier `.env` |
| Clé primaire | La colonne qui désigne une ligne de façon unique. Deux lignes ne peuvent pas avoir la même |
| `NULL` | La valeur « absente » dans PostgreSQL |
| Journal | Les messages qu'un script écrit pendant qu'il tourne, pour dire ce qu'il fait |
| Périmètre | Un ministère d'aujourd'hui, avec tous ses anciens noms. Le modèle en connaît 24 |
| Notebook | Un cahier où le code et ses résultats se lisent ensemble, dans `notebooks/` |

## Les trois sources

| Source | Nature | Ce qu'elle apporte | Script |
|---|---|---|---|
| L'API de data.gouv.fr | un service web (API REST) | l'adresse à jour du fichier du Sénat | `bloc1_donnees/collecte.py`, étape 1 |
| Le fichier CSV du Sénat | un fichier de données | les questions de l'année écoulée, mis à jour chaque jour | `bloc1_donnees/collecte.py`, étapes 2 à 4 |
| La base complète du Sénat | une base de données PostgreSQL | le texte complet de chaque question, et les années depuis 2017 | `bloc1_donnees/mettre_a_jour_base_senat.py`, puis `bloc1_donnees/collecte_base_senat.py` |

Les trois finissent dans la même table `question` de la base de ParlIA. Les
mêmes règles de nettoyage valent pour toutes. Réunir ainsi plusieurs sources
s'appelle l'agrégation.

## Ce qu'il faut installer

- **Python 3.13** et **uv**. La commande `uv sync` installe les dépendances
  aux versions exactes de `uv.lock`.
- Les bibliothèques de la collecte, déclarées dans `pyproject.toml` :
  `requests` pour l'API et le fichier, `pandas` pour le nettoyage, `psycopg`
  pour PostgreSQL.
- **Docker**, pour la base PostgreSQL 18 : `docker compose up -d db`.
- Rien de plus pour la troisième source. La commande
  `mettre_a_jour_base_senat` télécharge elle-même le dump du Sénat,
  `questions.zip`. Le 9 décembre 2026, il pesait 285 Mo, et 998 Mo une fois
  décompressé. Il est publié sur
  [data.senat.fr](https://data.senat.fr/la-base-questions/).

## Les variables d'environnement

Elles sont lues dans le fichier `.env` (voir le README). Elles ne sont jamais
écrites dans le code.

| Variable | Utilisée par | Exemple |
|---|---|---|
| `DATABASE_URL` | les deux scripts : la base de ParlIA, où l'on range | `postgresql://parlia:<mot de passe>@localhost:5434/parlia` |
| `SENAT_SOURCE_URL` | `mettre_a_jour_base_senat.py` et `collecte_base_senat.py` : la copie de la base du Sénat, qu'on crée, lit puis efface | `postgresql://parlia:<mot de passe>@localhost:5434/senat_source` |
| `URL_DUMP_SENAT` (facultative) | `mettre_a_jour_base_senat.py` : l'adresse de l'archive | `https://data.senat.fr/data/questions/questions.zip`, la valeur par défaut |

**Pourquoi deux variables pour deux bases.** On ne peut pas, par mégarde,
ranger dans la base du Sénat ou lire dans celle de ParlIA.

**Un garde-fou.** La commande de mise à jour efface la base de
`SENAT_SOURCE_URL`, au début et à la fin. Elle refuse donc de tourner si le
nom de cette base ne commence pas par `senat_source`, ou s'il est celui de la
base du projet. Une base comme `postgres` ou `template1` ne peut pas être
effacée par erreur.

## Les commandes, dans l'ordre

1. Démarrer la base. Au premier démarrage, PostgreSQL crée les tables
   (`schema.sql`).

   ```bash
   docker compose up -d db
   ```

2. Mettre à jour les tables d'une base créée avant la troisième source. Cela
   ajoute la colonne `texte`. Le fichier peut se rejouer sans risque.

   ```bash
   docker compose exec -T db psql -U parlia -d parlia < bloc1_donnees/schema.sql
   ```

3. Source 3 : mettre à jour la base complète du Sénat, en une commande.

   ```bash
   uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat
   ```

   Elle fait six étapes (`bloc1_donnees/mettre_a_jour_base_senat.py`) :

   1. elle télécharge `questions.zip` dans un dossier temporaire. L'adresse
      est celle de la variable `URL_DUMP_SENAT`, ou celle du Sénat
      (`https://data.senat.fr/data/questions/questions.zip`) si la variable
      manque ;
   2. elle en sort `questions.sql`, et rien d'autre ;
   3. elle efface une ancienne copie, puis crée une base vide à part, au nom
      lu dans `SENAT_SOURCE_URL` (`senat_source`). Le dump donne ses tables à
      un rôle `opendata` : elle crée ce rôle s'il manque ;
   4. elle restaure le dump avec `psql`, lancé **dans le conteneur `db`** du
      Docker Compose (`docker compose exec -T db psql …`). Ainsi, `psql` n'a
      pas besoin d'être installé sur l'ordinateur. Puis elle vérifie que la
      table des questions existe et n'est pas vide, et dit combien elle en
      compte ;
   5. elle lance la collecte (`collecte_base_senat.py`, plus bas) ;
   6. elle efface la base `senat_source` et les fichiers téléchargés, même si
      une étape a échoué. Ils contiennent le nom et le groupe politique des
      sénateurs (procédure de tri n° 4, `docs/rgpd.md`).

   **Si une étape échoue.** Quand le téléchargement, l'archive ou la
   restauration échoue, la collecte ne tourne pas, et la base du projet n'est
   pas touchée. Le journal dit pourquoi : réseau en panne, réponse 404,
   archive sans `questions.sql`, archive abîmée, `psql` en échec, table
   absente ou vide. La commande sort avec le code 1.

   **Les erreurs de `psql`.** Le journal ne recopie jamais ce que `psql`
   écrit, car un message d'erreur peut citer une ligne du dump, donc le nom
   d'un sénateur. Il en donne seulement le nombre. Deux erreurs sont
   attendues : des droits donnés à un rôle `postgres` absent, sans effet sur
   les données. Au-delà de deux, le journal écrit un avertissement : la copie
   est peut-être incomplète.

   **Si l'effacement final échoue.** Cela arrive si la base redémarre, par
   exemple. Le journal écrit alors que la copie n'est **pas** effacée, et
   donne la commande à lancer à la main,
   `DROP DATABASE senat_source WITH (FORCE)` (procédure de tri n° 4). Puis la
   commande s'arrête sur l'erreur.

   **La place sur le disque.** Il faut environ 1,3 Go libres dans le dossier
   temporaire pendant la commande. L'archive est effacée dès que le dump en
   est sorti.

4. Pour les notebooks seulement. Ils lisent aussi, dans la copie du Sénat,
   les colonnes de transmission (notebook 01) et les questions de 2012 à 2016
   (notebook 02). Il faut alors restaurer la copie à la main, lancer les
   notebooks, puis appliquer la procédure de tri n° 4.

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

**Pourquoi la base du Sénat avant le fichier.** Le fichier est plus récent.
Quand les deux sources donnent un ministère de réponse, c'est celui de la
dernière collecte qui reste. Le fichier passe donc en dernier (voir « Les
doublons entre sources »). Chaque commande peut se relancer.

## L'enchaînement de chaque script

### `collecte.py` (sources 1 et 2)

1. `trouver_url_du_fichier()` demande à l'API de data.gouv.fr la liste des
   fichiers du jeu « Questions du Sénat ». Elle garde l'adresse de
   `questions-depuis-un-an.csv`. Si le fichier a disparu, elle lève une
   erreur claire.
2. `telecharger()` télécharge le fichier et le lit avec pandas.
3. `nettoyer()` lit 8 colonnes, leur donne leur nom dans la base, puis
   applique `nettoyer_les_lignes()`.
4. `charger()` range chaque question dans PostgreSQL.

### `collecte_base_senat.py` (source 3)

1. `main()` lit `SENAT_SOURCE_URL` et `DATABASE_URL`. Sans l'une d'elles, le script s'arrête (code 1)
   avec un message.
2. `collecter()` ouvre la base du Sénat et lance la requête de
   `requete_base_senat.sql` (expliquée dans `docs/requetes-sql.md`) avec un
   curseur nommé. Un curseur nommé laisse le résultat dans PostgreSQL et le
   rend morceau par morceau.
3. Lot par lot (5 000 questions), le script applique `nettoyer_les_lignes()`,
   puis `charger()`, les deux fonctions de `collecte.py`. Le journal dit
   combien de questions sont rangées.
4. Trois erreurs arrêtent le script avec le code 1 et un message dans le
   journal : une base qui ne répond pas ou un mot de passe faux
   (`OperationalError`), et un dump pas restauré (`UndefinedTable`). Les lots
   déjà rangés le restent. Relancer le script complète le reste.

## Les choix de nettoyage

| Règle | Où | Pourquoi |
|---|---|---|
| Lire le fichier en Windows-1252, séparé par des points-virgules | `telecharger()` | C'est le format du Sénat. En UTF-8, les accents seraient faux |
| Lire 8 colonnes sur 21 (fichier) ou sur 58 (base), en ranger 7 | `COLONNES`, `requete_base_senat.sql` | On ne garde que ce qui sert. Jamais l'auteur ni son groupe politique (RGPD, minimisation). La huitième, la référence de la question rappelée, ne sert qu'à écarter les rappels |
| Lire la réponse du ministre (base du Sénat seulement) et la ranger dans la table `reponse` | `requete_base_senat.sql`, `ranger_la_reponse()` | Le service d'IA répond à partir des réponses déjà publiées (`docs/service-ia.md`). Une question écrite depuis 2017 a au plus une réponse ; un erratum est placé avant le texte, pour rester dans l'extrait envoyé au service d'IA. Une réponse vide n'est pas rangée |
| Donner aux colonnes le nom de la base (`reference`, `titre`…) | `nettoyer()`, `AS` dans la requête | Les deux sources arrivent sous la même forme |
| Enlever les espaces au début et à la fin | `nettoyer_les_lignes()` | La base du Sénat écrit parfois « Intérieur » avec une espace à la fin. Sans cette règle, ce serait un autre ministère |
| Une case vide ou faite d'espaces devient `None` | `nettoyer_les_lignes()` | PostgreSQL la range en `NULL` |
| Écarter une ligne sans référence ou sans titre | `nettoyer_les_lignes()` | Sans référence, pas de clé. Sans titre, rien à apprendre |
| Écarter une question de rappel | `nettoyer_les_lignes()` | Elle reprend une question restée sans réponse (voir ci-dessous) |
| Une référence en double ne garde que sa première ligne | `nettoyer_les_lignes()` | La référence est la clé primaire |
| Les dates au format date, sans l'heure | `::date` dans la requête | L'heure est toujours minuit dans le dump |
| Ranger chaque nom de ministère dans un périmètre | `perimetres.csv`, `id_du_ministere()` | Voir ci-dessous |

### Les questions de rappel

**Ce que c'est.** Quand une question écrite reste sans réponse, son auteur
peut la redéposer. C'est une **question de rappel**. Elle a le même titre que
la question d'origine. Son texte se contente de la citer (« … rappelle les
termes de sa question n° … sous le titre … »).

**Comment on la reconnaît.** De la même façon dans les deux sources : la
référence de la question rappelée est remplie. Elle s'appelle
`refquerappelee` dans la base du Sénat, et « Référence de la question
rappelée » dans le fichier CSV. Le motif du texte, lui, ne suffit pas : il
rate 29 rappels et en voit 5 de trop.

**Combien.** Le 9 décembre 2026, 5 950 des 53 505 questions écrites depuis
2017 de la base du Sénat sont des rappels, dont 3 799 ont une réponse. Dans
le fichier CSV, 493 des 4 132 questions écrites sont des rappels.

**Le choix : les écarter à la collecte.** On aurait pu les garder avec une
colonne de plus, et les écarter à l'entraînement. Les écarter dès le
nettoyage est plus simple, et pareil pour les deux sources. Il suffit d'une
seule règle, dans `nettoyer_les_lignes()`, et le modèle de données ne change
pas.

**Ce qu'on perd ne sert à rien.**

- Un rappel n'apporte aucun mot nouveau au modèle.
- Il a presque toujours la même réponse que la question d'origine : 3 793 des
  3 797 paires répondues ont le même ministère de réponse.
- Au tirage au hasard, il peut tomber dans le test pendant que sa question
  d'origine est dans l'apprentissage.

L'API de données ne sert plus les rappels non plus. La question d'origine,
avec le même titre, y est.

**Une base remplie avant le 9 décembre 2026.** Elle garde les rappels déjà
rangés, car la collecte ajoute et met à jour, mais n'efface jamais. Sans la
base du Sénat, on ne sait pas les retrouver tous. Le texte d'un rappel
(« … les termes de sa question n° … ») en rate une trentaine, et une question
venue du fichier CSV seul n'a pas de texte. Pour repartir d'une base propre,
on vide une fois les questions **qui n'ont pas de proposition du service
d'IA**, puis on relance les deux collectes :

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DELETE FROM question AS q WHERE NOT EXISTS (SELECT 1 FROM proposition_service_ia AS p WHERE p.reference = q.reference)"
```

Il ne faut pas vider la table `proposition_service_ia`. Elle garde les
propositions du service d'IA qu'une personne a validées ou refusées, et
aucune collecte ne les recrée. Les rappels qui ont une proposition restent
donc en base. On les reconnaît à la main, à leur texte, si besoin.

### Les doublons entre sources

**Le problème.** Une question de l'année écoulée est à la fois dans le
fichier CSV et dans la base du Sénat.

**La solution.** Elle n'est rangée qu'une fois, car la référence est la clé
primaire. Pour une question déjà en base, la requête d'ajout met à jour la
ligne existante au lieu d'en créer une autre (`ON CONFLICT … DO UPDATE`, dans
`charger()`).

**Seules trois colonnes sont mises à jour.**

| Colonne | La source qui l'apporte |
|---|---|
| `ministere_reponse_id`, le ministère qui a répondu | les deux ; le fichier CSV connaît les réponses les plus récentes |
| `texte`, le texte de la question | la base du Sénat seulement |
| `url`, l'adresse de la page de la question | le fichier CSV seulement |

**Une valeur vide n'efface jamais une valeur déjà là.** La règle est la même
pour les trois colonnes (`COALESCE`). Le fichier n'efface pas le texte. La
base du Sénat n'a ni l'adresse ni une réponse arrivée après son dump : elle
ne les efface pas.

**Une valeur remplie remplace l'ancienne.** Cela ne compte que pour le
ministère de réponse, la seule des trois colonnes que les deux sources
remplissent. D'où l'ordre des commandes : la base du Sénat d'abord, puis le
fichier, plus récent.

Quatre tests sur une vraie base vérifient que rien n'est effacé
(`tests/test_base.py`) :

- `test_le_fichier_csv_n_efface_pas_le_texte` : la base du Sénat, puis le
  fichier. Le texte et la réponse restent ;
- `test_la_base_du_senat_n_efface_pas_une_reponse_deja_la` : le fichier, puis
  la base du Sénat. La réponse reste ;
- `test_l_adresse_du_fichier_csv_est_rangee_apres_la_base_du_senat` : la base
  du Sénat, puis le fichier. L'adresse est rangée ;
- `test_la_base_du_senat_n_efface_pas_l_adresse_deja_la` : le fichier, puis la
  base du Sénat. L'adresse reste.

Les autres colonnes ne sont pas mises à jour : le titre, la nature, la date
de publication et le ministère de dépôt. Elles gardent la valeur de la
première collecte qui a rangé la question.

### Le rattachement des ministères

**Le problème.** Les noms de ministères changent à chaque gouvernement : 195
noms différents depuis 2017. Le modèle ne peut pas apprendre 195 classes dont
la plupart n'existent plus.

**La solution.** `perimetres.csv` range chaque nom dans un des 24 périmètres
stables d'aujourd'hui. Par exemple, « Solidarités et santé » va dans « Santé,
familles et autonomie ».

**Comment la liste est faite.** Les 137 noms ajoutés le 8 décembre 2026
suivent la succession des ministères tenue par le Sénat : chaque ministère y
nomme son successeur. Les cas ambigus sont tranchés par le domaine. La liste
se relit ligne à ligne.

**Après un remaniement.** À chaque collecte, `id_du_ministere()` met à jour
le périmètre de chaque nom. On ajoute donc le nouveau nom dans
`perimetres.csv`, on relance la collecte, et ses questions reçoivent leur
périmètre. Un nom absent du fichier reste sans périmètre. Ses questions ne
servent pas à l'entraînement (`WHERE m.perimetre IS NOT NULL`).
L'entraînement ne garde aussi que les questions écrites
(`q.nature = 'QE'`).

### Le texte, avant le modèle

**Ce qui est fait.** La base garde le texte tel que le Sénat l'a publié. Le
modèle, lui, ne lit pas la formule d'ouverture (« M. X attire l'attention de
M. le ministre de Y sur… »). `bloc2_modele/preparer_texte.py` la retire, à
l'entraînement comme à la prédiction.

**Pourquoi.** Cette formule nomme l'auteur et le ministre choisi au dépôt.

**Ce que ça donne, le 9 décembre 2026.** La formule reste entière dans
0,78 % des 47 555 textes. C'était 1,53 % avant l'ajout de « que » et « qu' »
aux mots qui ouvrent le sujet. « Alors que », « ainsi que » et « tandis
que » n'ouvrent pas le sujet.

**Une limite.** Un « que » relatif placé après un nom coupe le sujet trop
loin, dans environ 28 textes
(`docs/executions/2026-12-09-base-du-jour.md`).

**Le 8 décembre.** La fonction raccourcissait 98,6 % des textes. Sur 20
textes tirés au hasard, 19 étaient coupés juste après la formule et un
restait entier (`docs/executions/2026-12-08-base-senat-et-modele.md`).

**Le nom de l'auteur reste donc dans le texte rangé en base.** C'est une
donnée publique, celle d'un élu dans sa fonction, publiée sous Licence
Ouverte. On ne la recopie dans aucune autre colonne. L'API de données rend
le texte tel quel, avec une question demandée seule, et le modèle ne lit pas
la formule qui la contient.

## Le rythme des collectes

| Quoi | Quand | Commande |
|---|---|---|
| Les trois sources : la base complète du Sénat, puis l'API et le fichier CSV. Ensuite, le tri de l'historique, la comparaison du modèle aux réponses et les vecteurs des nouvelles réponses | Chaque vendredi à 7 h 30, automatiquement (`planification/collecte.plist`), et avant une démonstration | `./planification/collecte.sh` |
| Le vrai modèle | Une fois par mois, et quand une alerte de la surveillance sonne | Lire d'abord la comparaison aux réponses dans Grafana, puis les trois étapes de `docs/chaine-du-modele.md`, « Quand refaire le modèle complet », `docker compose restart api-modele`, et la comparaison relancée |

**Pourquoi le vendredi.** Le Sénat met ses fichiers à jour chaque nuit, mais
les questions écrites paraissent au Journal officiel le jeudi : une collecte
par semaine reçoit donc celles de la semaine.

**Pourquoi la base complète d'abord.** C'est la source principale : elle seule
donne le texte des questions et celui des réponses. Le fichier CSV est un extrait de cette base.
Il ajoute les questions orales, que la requête ne lit pas, et l'adresse des
pages. Comme il est léger (1,7 Mo), il sert aussi au contrôle du lundi sur
GitHub, où la base complète (285 Mo) serait trop lourde.

**Si une source tombe.** Le script s'arrête à la première erreur, l'écrit (le
vendredi dans `journaux/collecte.log`, à la main dans le terminal) et affiche
une notification. La base garde ce qu'elle
avait, et la collecte suivante rattrape tout.

**Quand refaire le modèle.** À la main, pour relire ses scores avant de le
mettre en service. Trois alertes demandent aussi de le refaire
(`docs/surveillance.md`) :

- `ModeleSeTrompe` : le bon ministère est moins souvent dans les trois proposés ;
- `ConfianceDuModeleBasse` : le score moyen du premier choix baisse ;
- `MinistereSansPerimetre` : une fois le nouveau nom rangé dans
  `perimetres.csv` et la collecte relancée.

## Le résultat

Le 9 décembre 2026, sur une base jetable, après la mise à jour de la base du
Sénat puis le fichier CSV :

- 48 653 questions ;
- les 47 555 questions écrites ont toutes leur texte ;
- les 1 098 questions sans texte sont les questions orales et d'actualité du
  fichier CSV ;
- 32 285 questions écrites ont une réponse rattachée à un des 24 périmètres.
  Ce sont les exemples du modèle ;
- aucun nom de ministère sans périmètre (195 sur 195).

Les sorties et les commandes sont dans
`docs/executions/2026-12-09-base-du-jour.md`.

Le 8 décembre, sur la copie de septembre et avec les questions de rappel, il
y en avait 54 603, dont 52 462 avec texte, et 35 987 exemples
(`docs/executions/2026-12-08-base-senat-et-modele.md`).

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de
titres sans saut de niveau. Il n'a pas de figure : les commandes et les
sorties sont en texte. Les tableaux ont une ligne d'en-tête et aucune
cellule fusionnée. Aucune information n'est portée par la couleur seule.
Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en
français et titre renseigné. Recommandations suivies : Atalan, guides
AcceDe pour les documents bureautiques et PDF accessibles ; association
Valentin Haüy, recommandations pour la rédaction de documents accessibles.
