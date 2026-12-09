# Tout refait sur la base du Sénat du jour — 9 décembre 2026

Sur une pile jetable : le Docker Compose du projet sous un autre nom de projet
(`COMPOSE_PROJECT_NAME=parlia-corrections`), la base `db` publiée sur le port
5461 au lieu de 5434 par un fichier d'override, une base vide au départ. Les
mots de passe de l'essai étaient tirés au hasard et ne figurent pas ici :
`$DATABASE_URL` et `$SENAT_SOURCE_URL` les contiennent, lus dans un fichier
d'environnement hors du dépôt (`essai.env`). La pile a été supprimée à la fin,
avec son volume.

Le fichier du Sénat a été téléchargé directement sur `data.senat.fr`, sans
serveur local : `URL_DUMP_SENAT` n'était pas réglée, la commande a pris
l'adresse par défaut.

`psql` n'est pas installé sur le poste : les commandes `psql` ci-dessous sont
lancées dans le conteneur, `docker compose exec -T db psql -U parlia -d <base> -c "…"`.

## 1. La mise à jour de la base du Sénat, en une commande

```
$ uv run --env-file essai.env python -m bloc1_donnees.mettre_a_jour_base_senat
INFO mettre_a_jour_base_senat Téléchargement de https://data.senat.fr/data/questions/questions.zip
INFO mettre_a_jour_base_senat Archive téléchargée : 284 Mo
INFO mettre_a_jour_base_senat Dump extrait : 998 Mo
INFO mettre_a_jour_base_senat Dump restauré (2 erreur(s) de psql, 2 attendues sur le rôle postgres)
INFO mettre_a_jour_base_senat 294837 questions dans la base du Sénat
INFO collecte_base_senat 4666 questions rangées
…
INFO collecte_base_senat 47555 questions rangées
INFO mettre_a_jour_base_senat Base senat_source effacée
INFO mettre_a_jour_base_senat Fichiers téléchargés effacés
INFO mettre_a_jour_base_senat Terminé : 47555 questions de la base du Sénat rangées dans ParlIA
real 9:57
```

(Les heures sont retirées des lignes du journal.) Le téléchargement a pris 9
minutes 14 ; l'extraction 1 seconde ; la restauration 14 secondes ; la
collecte 26 secondes. Les tailles sont en millions d'octets : 284 922 556
octets pour l'archive.

Après la commande, la copie n'existe plus, et le dossier temporaire non plus :

```
$ psql -d parlia -c "SELECT datname FROM pg_database"
  datname
-----------
 postgres
 parlia
 template1
 template0
$ ls $TMPDIR | grep parlia-senat
(rien)
```

## 2. Les deux autres sources : l'API de data.gouv.fr, puis le fichier CSV

```
$ uv run --env-file essai.env python -m bloc1_donnees.collecte
INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
INFO collecte 4737 questions après nettoyage
INFO collecte 4737 questions rangées dans la base
```

Le fichier compte 5 230 lignes, dont 493 questions de rappel (questions
écrites dont « Référence de la question rappelée » est remplie) : 4 737
restent après le nettoyage.

## 3. La base du projet

```
$ psql -d parlia -c "SELECT count(*) AS questions, count(texte) AS avec_texte, count(ministere_reponse_id) AS avec_reponse, min(date_publication), max(date_publication) FROM question"
questions | avec_texte | avec_reponse |    min     |    max     
-----------+------------+--------------+------------+------------
     48653 |      47555 |        33200 | 2017-01-05 | 2026-12-03
(1 row)

$ psql -d parlia -c "SELECT nature, count(*) AS questions, count(texte) AS avec_texte, count(*) - count(texte) AS sans_texte, count(ministere_reponse_id) AS avec_reponse, count(*) - count(ministere_reponse_id) AS sans_reponse FROM question GROUP BY 1 ORDER BY 1"
 nature | questions | avec_texte | sans_texte | avec_reponse | sans_reponse 
--------+-----------+------------+------------+--------------+--------------
 QE     |     47555 |      47555 |          0 |        32285 |        15270
 QG     |       507 |          0 |        507 |          507 |            0
 QOSD   |       591 |          0 |        591 |          408 |          183
(3 rows)

$ psql -d parlia -c "SELECT count(*) AS ministeres, count(perimetre) AS rattaches FROM ministere"
 ministeres | rattaches 
------------+-----------
        195 |       195
(1 row)

$ psql -d parlia -c "SELECT count(*) AS exemples FROM question q JOIN ministere m ON m.id = q.ministere_reponse_id WHERE q.nature = 'QE' AND m.perimetre IS NOT NULL"
 exemples 
----------
    32285
(1 row)
```

48 653 questions rangées. Les 47 555 questions écrites ont toutes leur
texte : les 1 043 questions récentes « sans texte » de la copie de septembre
l'ont dans la base du jour. Les questions sans texte sont les 1 098 questions
orales et d'actualité, qui ne viennent que du fichier CSV. 32 285 questions
écrites ont une réponse rattachée à un périmètre : ce sont les exemples du
modèle.

## 4. La base du Sénat du jour, avant son effacement

Ces comptages ont tourné sur une copie restaurée à la main, comme pour les
notebooks (`docs/collecte-et-nettoyage.md`, étape 4), à partir du même
fichier du 9 décembre (en-tête `Last-Modified` : 9 décembre 2026, 3 h 01),
effacée à la fin.

```
$ psql -d senat_source -c "SELECT count(*) AS toutes, min(datejodepot)::date AS plus_ancienne, max(datejodepot)::date AS plus_recente FROM questions.tam_questions"
 toutes | plus_ancienne | plus_recente 
--------+---------------+--------------
 294837 | 1978-02-14    | 2026-12-03
(1 row)

$ psql -d senat_source -c "SELECT count(*) AS qe_depuis_2017, count(txtque) AS avec_texte, count(*) - count(txtque) AS sans_texte, count(minreplib1) AS avec_reponse, count(*) - count(minreplib1) AS sans_reponse, count(refquerappelee) AS rappels, count(refquerappelee) FILTER (WHERE minreplib1 IS NOT NULL) AS rappels_avec_reponse FROM questions.tam_questions WHERE natquecod = 'QE' AND datejodepot >= '2017-01-01' AND reference IS NOT NULL"
 qe_depuis_2017 | avec_texte | sans_texte | avec_reponse | sans_reponse | rappels | rappels_avec_reponse 
----------------+------------+------------+--------------+--------------+---------+----------------------
          53505 |      53505 |          0 |        36084 |        17421 |    5950 |                 3799
(1 row)

$ psql -d senat_source -c "SELECT refquerappelee IS NOT NULL AS rappel, txtque ~* 'de sa question n' AS motif_du_texte, count(*) FROM questions.tam_questions WHERE natquecod = 'QE' AND datejodepot >= '2017-01-01' AND reference IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2"
 rappel | motif_du_texte | count 
--------+----------------+-------
 f      | f              | 47550
 f      | t              |     5
 t      | f              |    29
 t      | t              |  5921
(4 rows)

$ psql -d senat_source -c "SELECT count(*) AS paires_repondues, count(*) FILTER (WHERE btrim(r.minreplib1) = btrim(o.minreplib1)) AS meme_ministere FROM questions.tam_questions r JOIN questions.tam_questions o ON o.reference = r.refquerappelee WHERE r.natquecod = 'QE' AND r.datejodepot >= '2017-01-01' AND r.minreplib1 IS NOT NULL AND o.minreplib1 IS NOT NULL"
 paires_repondues | meme_ministere 
------------------+----------------
             3797 |           3793
(1 row)
```

### Le sort des questions écrites depuis 2017 (`sorquecod`)

```
$ psql -d senat_source -c "SELECT t.sorquecod, s.sorquelib, count(*) AS questions, count(minreplib1) AS avec_reponse, count(refquerappelee) AS dont_rappels FROM questions.tam_questions t LEFT JOIN questions.sortquestion s ON s.sorquecod = t.sorquecod::text WHERE natquecod = 'QE' AND datejodepot >= '2017-01-01' AND reference IS NOT NULL GROUP BY 1, 2 ORDER BY 3 DESC"
 sorquecod |          sorquelib          | questions | avec_reponse | dont_rappels 
-----------+-----------------------------+-----------+--------------+--------------
        10 | Réponse reçue               |     36021 |        36021 |         3788
       100 | Caduque                     |     12321 |            0 |         1585
         0 | En cours                    |      2826 |           63 |          279
        70 | Retirée (fin de mandat)     |      1718 |            0 |          157
        50 | Retirée                     |       259 |            0 |           52
        20 | Transformée (QE en QOSD)    |       225 |            0 |           23
        60 | Retirée (décès)             |        69 |            0 |            0
        80 | Retirée (rappelée répondue) |        66 |            0 |           66
(8 rows)
```

Sur 53 505 questions écrites depuis 2017 : 36 084 ont une réponse ; 17 421
n'en ont pas, dont 12 321 caduques, 2 763 en cours (63 autres questions
« en cours » ont déjà leur réponse) et 2 112 retirées. La colonne `dont_rappels` compte les rappels, que la
collecte écarte : 53 505 − 5 950 = 47 555, les questions écrites de la
section 3 ; 36 084 − 3 799 = 32 285, les exemples du modèle.

Les questions de rappel ont presque toujours la même réponse que leur
question d'origine : 3 793 des 3 797 paires où les deux ont une réponse ont
le même ministère de réponse. Le motif du texte (« de sa question n ») ne les
reconnaît pas aussi bien que la colonne `refquerappelee` : il rate 29 rappels
et en voit 5 qui n'en sont pas.

## 5. Le découpage d'`entrainer.py`, stable

Quatre entraînements : l'ancien `entrainer.py` (sans `ORDER BY`, pris sur
`main`) et le nouveau, avant puis après un changement de l'ordre des lignes
sur le disque. Le script : `UPDATE question SET titre = titre` sur 20 000
lignes, que PostgreSQL réécrit en fin de table, sans changer aucune valeur.

```
$ bash stabilite.sh
== 1. l'ordre des lignes tel que la collecte l'a laissé
$ PYTHONPATH=. uv run python entrainer_ancien.py   # ancien entrainer.py (sans ORDER BY)
Scores : {'exemples_appris': 25828, 'exemples_test': 6457, 'perimetres': 24, 'exactitude': 0.741, 'exactitude_top_3': 0.949, 'f1_macro': 0.69, 'confiance_moyenne': 0.435}
$ uv run python -m bloc2_modele.entrainer   # nouveau entrainer.py (ORDER BY q.reference)
32285 exemples, 24 périmètres
Scores : {'exemples_appris': 25828, 'exemples_test': 6457, 'perimetres': 24, 'exactitude': 0.735, 'exactitude_top_3': 0.945, 'f1_macro': 0.684, 'confiance_moyenne': 0.441}
== 2. on change l'ordre sur le disque : 20 000 lignes réécrites passent en fin de table
UPDATE 20000
$ PYTHONPATH=. uv run python entrainer_ancien.py   # ancien entrainer.py (sans ORDER BY)
Scores : {'exemples_appris': 25828, 'exemples_test': 6457, 'perimetres': 24, 'exactitude': 0.734, 'exactitude_top_3': 0.947, 'f1_macro': 0.684, 'confiance_moyenne': 0.443}
$ uv run python -m bloc2_modele.entrainer   # nouveau entrainer.py (ORDER BY q.reference)
32285 exemples, 24 périmètres
Scores : {'exemples_appris': 25828, 'exemples_test': 6457, 'perimetres': 24, 'exactitude': 0.735, 'exactitude_top_3': 0.945, 'f1_macro': 0.684, 'confiance_moyenne': 0.441}
```

Avec l'ancien code, les mêmes données donnent 0,741 puis 0,734 au premier
rang : le tirage au hasard tombe sur d'autres questions. Avec le nouveau, les
deux entraînements donnent exactement les mêmes scores. Ce sont les scores du
tirage au hasard sur la base du jour : 0,735 au premier rang, 0,945 dans les
trois, 0,684 de F1 macro, sur 6 457 questions de test.

## 6. La formule d'ouverture, avant et après l'ajout de « que »

```
$ uv run --env-file essai.env python formule_base.py
avant (sans « que ») : 47555 textes, formule restée (texte entier) 727 (1.53%), un ministre dans les 80 premiers caractères 738 (1.55%)
après (avec « que », « qu' ») : 47555 textes, formule restée (texte entier) 353 (0.74%), un ministre dans les 80 premiers caractères 408 (0.86%)
Textes coupés autrement : 623, dont 374 qui restaient entiers et 249 coupés plus tôt (avant : sur un « sur » plus loin)
Textes où un ministre arrive en tête à cause du changement : 3

Vingt textes changés, tirés au hasard (graine 0) : les 70 premiers caractères après la coupe,
les mots à majuscule remplacés par X (aucun nom de personne) :
  avant : X question écrite du 27 avril 2017 n'ayant pas obtenu de réponse sous
  après : selon certains cahiers des charges de concession de plages naturelles 

  avant : X X X expose à M. le ministre de l'X et des affaires
  après : une importante partie du plan de réforme « justice 21 » concerne les r

  avant : M. X X expose à X la secrétaire d'X, auprès du X
  après : dans un récent rapport, le X conseil à l'égalité (X), appelle à «

  avant : X question écrite n° 14303 du 25 décembre 2014 n'ayant pas obtenu de 
  après : rencontrent les écoles de musique agréées suite au renforcement des di

  avant : X X X expose à X la ministre de la cohésion des terri
  après : elle a été édifiée, cette maison est affectée à la location touristiqu

  avant : ce principe peut s'appliquer à une commune dont le territoire est trav
  après : la jurisprudence (X X, 17NT01379) admet régulièrement qu'une co

  avant : l'enseignement en classes de lycée de la langue portugaise, la réforme
  après : fait peser, sur l'enseignement en classes de lycée de la langue portug

  avant : M. X X expose à M. le ministre d'X, ministre de la tran
  après : près de trois ans après l'entrée en vigueur de la loi n° 2015-992 du 1

  avant : M. X X X expose à M. le ministre de l'intérieur le fait qu
  après : certaines communes rurales fournissent des prestations de service au b

  avant : X X X demande à M. le ministre délégué auprès de la mini
  après : ce service autotrain était un service ferroviaire de transport d'autom

  avant : X X X demande à M. le ministre de l'intérieur, d'interdi
  après : la profession d'artisan fleuriste a été reconnue comme essentielle ave

  avant : M. X X X expose à X la ministre de la cohésion des terri
  après : quelques jours avant l'échéance du délai de trois mois en permettant l

  avant : M. X X demande à M. le ministre de l'économie, des f
  après : la loi n° 2018-515 du 27 juin 2018 pour un nouveau pacte ferroviaire p

  avant : un terrain militaire, pour lequel le ministère de la défense a consent
  après : elle était ainsi rédigée : « X question écrite du 2 novembre 2017 n'a

  avant : X question écrite du 21 mai 2020 n'ayant pas obtenu de réponse sous l
  après : dans les communes de moins de 3 500 habitants, l'article 432-12 du cod

  avant : M. X X expose à M. le ministre de la santé et de l
  après : entre 2012 et 2015, une convention avait été signée entre la caisse de

  avant : M. X X rappelle à M. le ministre de la santé et de la préven
  après : , bien qu'étant reconnue par l'organisation mondiale de la santé (X)

  avant : pour ce motif, le maire peut prendre un arrêté d'interdiction de fonct
  après : un chantier voisin de mise en oeuvre d'un permis de construire générai

  avant : les 273 suicides et tentatives de suicides recensés chez les pompiers 
  après : à l'occasion de la conférence nationale des services d'incendie et de 

  avant : à l'émergence possible de méthaniseurs en milieu agricole, et ce, sans
  après : , devant la complexité des réglementations applicables, à la croisée d
```

Le script compare l'ancienne fonction (prise sur `main`) et la nouvelle sur
les 47 555 textes de la base. La formule reste entière dans 1,53 % des textes
avant, 0,74 % après. Un ministre reste dans les 80 premiers caractères du
texte préparé dans 1,55 % des textes avant, 0,86 % après. 249 textes déjà
coupés le sont plus tôt : l'ancienne coupe tombait sur un « sur » du sujet
et en perdait le début (sur les vingt exemples, « avant » commence au milieu
d'une phrase, « après » au début du sujet). Trois textes seulement ont un
ministre en tête à cause du changement, quand la formule cite une question
précédente (« elle était ainsi rédigée : « M. X demande à M. le ministre… »).

## 7. Les requêtes, avec et sans leur index (trois essais chacun)

```
$ bash mesure_index.sh
== requete_base_senat.sql, avec l'index ixi_datejodepot
Incremental Sort | 197.4 ms
Incremental Sort | 82.5 ms
Incremental Sort | 70.4 ms
DROP INDEX
== requete_base_senat.sql, sans l'index
Gather Merge | 116.9 ms
Gather Merge | 70.1 ms
Gather Merge | 72.9 ms
== GET /questions (limite 100), avec l'index question_date_idx
Limit | 0.3 ms
Limit | 0.3 ms
Limit | 0.3 ms
DROP INDEX
== GET /questions (limite 100), sans l'index
Limit | 27.5 ms
Limit | 20.1 ms
Limit | 21.0 ms
CREATE INDEX
```

Le script lance `EXPLAIN (ANALYZE)` trois fois sur chaque requête, puis
supprime l'index et recommence (l'index de la copie du Sénat part avec elle ;
celui de `question` est recréé à la fin). Ce que ça dit, honnêtement :

- **la requête de la collecte** (`requete_base_senat.sql`) ne gagne rien
  de mesurable à l'index `ixi_datejodepot` : 70 à 197 ms avec, 70 à 117 ms
  sans. Le premier essai de chaque série est plus lent (le cache se
  remplit). Elle rend 53 505 lignes sur 294 837, presque un cinquième de la
  table : PostgreSQL lit vite la table entière, en parallèle. Le temps de la
  collecte (26 secondes) est dans l'écriture ligne par ligne, pas dans cette
  requête ;
- **la liste de l'API de données** (`GET /questions`, 100 questions) passe de
  20 à 27 ms sans l'index `question_date_idx` à 0,3 ms avec : PostgreSQL lit
  les 100 premières lignes de l'index et s'arrête.

## 8. Les deux notebooks, réexécutés

Les deux notebooks lisent la base du projet, et une copie de la base du Sénat
(`SENAT_SOURCE_URL`) restaurée à la main pour eux, puis effacée
(`DROP DATABASE senat_source WITH (FORCE)`, après les deux exécutions).

```
$ uv run --env-file essai.env jupyter nbconvert --to notebook --execute --inplace notebooks/01-explorer-les-donnees.ipynb
[NbConvertApp] Writing 198058 bytes to notebooks/01-explorer-les-donnees.ipynb
real 7,8 s
$ uv run --env-file essai.env jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 notebooks/02-entrainer-et-comparer.ipynb
[NbConvertApp] Writing 205255 bytes to notebooks/02-entrainer-et-comparer.ipynb
real 6 min 37 s
```

Les sorties sont gardées dans les notebooks ; les plus utiles, recopiées :

### Notebook 01, section 11 : pourquoi un autre périmètre a répondu

```
Questions écrites avec réponse : 32285
Ministère de réponse différent : 9641 (29.9%)
Périmètre de réponse différent : 6051 (18.7%)

         jour  transmissions
0  2017-06-23           4348
1  2020-07-07           3669
2  2022-05-23           5927
3  2024-09-24           3699
4  2024-12-24           1469
5  2025-10-13           1738

Questions répondues par un autre périmètre : 6051
                                  questions   part
transmise et réattribuée               5932  0.980
un jour de transmission en masse        780  0.129
déposée au Premier ministre             419  0.069
aucune des trois                         84  0.014
```

Les trois raisons se recoupent : leurs parts ne s'additionnent pas.

### Notebook 02, sections 4 et 6 : les deux découpages

```
Tirage au hasard : 25828 pour apprendre, 6457 pour le test
Coupure dans le temps : le 26/11/2025
Douze derniers mois : 30481 pour apprendre, 1804 pour le test
Questions sans texte dans le test du hasard : 0.0%
Questions sans texte dans le test des douze mois : 0.0%

                                       modèle  questions apprises  questions de test  premier rang  dans les trois  F1 macro  secondes
0     régression logistique, tirage au hasard               25828               6457         0.735           0.945     0.684      53.8
1  régression logistique, douze derniers mois               30481               1804         0.708           0.940     0.648      66.4
```

Le tirage au hasard du notebook donne les mêmes scores qu'`entrainer.py`
(section 5) : 0,735, 0,945 et 0,684.

### Notebook 02, section 14 : le modèle face au choix du sénateur

```
                                              règle  premier rang  dans les trois
0                             le périmètre du dépôt         0.795             NaN
1                                         le modèle         0.708            0.94
2  le dépôt, puis les deux premiers choix du modèle           NaN            0.97

Questions de test : 1804
Mal adressées : 370 (20.5%)
Le modèle, premier rang : 0.486
Le modèle, dans les trois : 0.884
Le modèle recopie le dépôt : 0.300
Le dépôt, puis deux choix du modèle : 0.854
```

Sur les douze derniers mois, le périmètre du dépôt est le bon 79,5 fois sur
100, le premier choix du modèle 70,8 fois (marge du test : 2,1 points). Sur
les 370 questions mal adressées, le modèle trouve le bon périmètre dans ses
trois propositions 88,4 fois sur 100. Le script du relecteur
(`relecture-modele/scripts/`) a servi de point de départ ; ces chiffres sont
ceux du notebook, sur la base du jour.

## 9. Les tests

```
$ uv run --env-file essai.env pytest --cov -q
TOTAL                                        1153     33    97%
351 passed, 2 warnings in 20.79s
$ uv run --env-file essai.env pytest -m integration -q
17 passed, 334 deselected, 1 warning in 6.34s
$ uv run ruff check . && uv run ruff format --check .
Ruff: No issues found
Ruff format: All files formatted correctly
$ uv run bandit -q -r bloc1_donnees bloc2_modele bloc3_application commun
(aucun problème ; deux avertissements sur un nosec existant de commun/securite.py)
$ uv run --with mypy mypy bloc1_donnees bloc2_modele
Found 11 errors in 4 files (checked 12 source files)
```

Les 11 erreurs de mypy sont les mêmes que sur `main` : des bibliothèques sans
annotations de types (pandas, joblib, sklearn) et une erreur ancienne dans
`collecte.py`. Le nouveau module n'en ajoute aucune.
