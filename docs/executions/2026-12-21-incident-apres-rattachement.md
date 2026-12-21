# Essai du 21 décembre 2026 · L'incident du remaniement, après le rattachement du ministère

Le ticket : https://github.com/lougail/parlia-simple/issues/4.
Le récit : `docs/incidents/2026-12-remaniement.md`.
L'essai du 8 décembre (reproduction, correctif, alerte) :
`docs/executions/2026-12-08-incident-remaniement.md`.

Le 8 décembre, j'ai montré qu'une question au ministère inventé « Santé,
solidarités et territoires » était écartée de l'entraînement. Il me manquait la
dernière étape de la marche à suivre : une fois le ministère ajouté dans
`perimetres.csv`, la question revient-elle dans les exemples ? Cet essai le
mesure.

Tout se passe sur mon poste, à partir d'une copie neuve du dépôt, branche
`main`, commit `0b0cb12`. La base est jetable : PostgreSQL 18 dans un projet
Docker Compose à part (`essai-e5`), sur le port 5561, avec un mot de passe
généré pour l'essai, supprimée à la fin. Elle s'appelle
`parlia_csv` et ne reçoit que la collecte du fichier CSV, comme la base de
reproduction du 8 décembre.

Le script `reproduire.py` est celui du 8 décembre, mot pour mot. Il range une
question au ministère inventé avec la vraie fonction de rangement de la
collecte, `collecte.charger`. Dans les commandes, `psql` est lancé dans le
conteneur de la base jetable.

## 1. La base de l'essai

```
$ git log --oneline -1
0b0cb12 Merge pull request #29 from lougail/preuves-du-14-decembre

$ export DATABASE_URL=postgresql://parlia:***@127.0.0.1:5561/parlia_csv

$ uv run python -m bloc1_donnees.collecte
2026-12-21 12:16:35,993 INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-21 12:16:36,735 INFO collecte 4779 questions après nettoyage
2026-12-21 12:16:38,266 INFO collecte 4779 questions rangées dans la base

$ psql -d parlia_csv -c "SELECT count(*) AS questions FROM question" -c "SELECT count(*) AS ministeres_sans_perimetre FROM ministere WHERE perimetre IS NULL"
 questions 
-----------
      4779
(1 row)

 ministeres_sans_perimetre 
---------------------------
                         0
(1 row)
```

Le fichier du Sénat couvre l'année écoulée : le 21 décembre, il compte 4 779
questions, contre 5 230 le 8 décembre. Les chiffres de cet essai ne se
comparent donc pas à ceux du 8 décembre, seulement entre eux, avant et après
le rattachement.

## 2. Avant le rattachement : la question est écartée

```
$ PYTHONPATH=. uv run python reproduire.py
2026-12-21 12:16:39,350 WARNING collecte 1 ministère(s) sans périmètre, à ajouter dans perimetres.csv : Santé, solidarités et territoires
questions rangées : 1

$ psql -d parlia_csv -c "SELECT q.reference, m.nom, m.perimetre FROM question q JOIN ministere m ON m.id = q.ministere_reponse_id WHERE q.reference = 'SEQINCIDENT1'"
  reference   |                nom                | perimetre 
--------------+-----------------------------------+-----------
 SEQINCIDENT1 | Santé, solidarités et territoires | 
(1 row)

$ psql -d parlia_csv -c "SELECT count(*) FILTER (WHERE m.perimetre IS NOT NULL) AS exemples_gardes, count(*) FILTER (WHERE m.perimetre IS NULL) AS questions_ecartees FROM question q JOIN ministere m ON m.id = q.ministere_reponse_id WHERE q.nature = 'QE'"
 exemples_gardes | questions_ecartees 
-----------------+--------------------
            1673 |                  1
(1 row)

$ uv run python -m bloc2_modele.entrainer
2026-12-21 12:16:50,835 INFO entrainer 1661 exemples, 21 périmètres
2026-12-21 12:16:50,978 INFO entrainer Scores : {'exemples_appris': 1328, 'exemples_test': 333, 'perimetres': 21, 'exactitude': 0.48, 'exactitude_top_3': 0.664, 'f1_macro': 0.418, 'confiance_moyenne': 0.143}
```

Avec le correctif, la collecte nomme le ministère inconnu. Le ministère n'a pas
de périmètre, et la requête de l'entraînement garde 1 673 questions écrites et
écarte celle-ci. L'entraînement annonce 1 661 exemples : il retire ensuite les
périmètres de moins de 10 questions.

## 3. Le rattachement

J'ajoute une ligne à la fin de `bloc1_donnees/perimetres.csv`, sans
l'enregistrer dans Git : le ministère est inventé.

```
$ echo "Santé, solidarités et territoires;Santé, familles et autonomie" >> bloc1_donnees/perimetres.csv
$ git diff --stat
 bloc1_donnees/perimetres.csv | 1 +
 1 file changed, 1 insertion(+)
```

## 4. Après le rattachement : la question revient

Je range la question une seconde fois, comme la collecte le ferait : le
rangement remplit le périmètre du ministère déjà en base. Puis je compte et je
relance l'entraînement.

```
$ PYTHONPATH=. uv run python reproduire.py
questions rangées : 1

$ psql -d parlia_csv -c "SELECT q.reference, m.nom, m.perimetre FROM question q JOIN ministere m ON m.id = q.ministere_reponse_id WHERE q.reference = 'SEQINCIDENT1'"
  reference   |                nom                |          perimetre           
--------------+-----------------------------------+------------------------------
 SEQINCIDENT1 | Santé, solidarités et territoires | Santé, familles et autonomie
(1 row)

$ psql -d parlia_csv -c "SELECT count(*) FILTER (WHERE m.perimetre IS NOT NULL) AS exemples_gardes, count(*) FILTER (WHERE m.perimetre IS NULL) AS questions_ecartees FROM question q JOIN ministere m ON m.id = q.ministere_reponse_id WHERE q.nature = 'QE'"
 exemples_gardes | questions_ecartees 
-----------------+--------------------
            1674 |                  0
(1 row)

$ uv run python -m bloc2_modele.entrainer
2026-12-21 12:16:54,563 INFO entrainer 1662 exemples, 21 périmètres
2026-12-21 12:16:54,693 INFO entrainer Scores : {'exemples_appris': 1329, 'exemples_test': 333, 'perimetres': 21, 'exactitude': 0.489, 'exactitude_top_3': 0.664, 'f1_macro': 0.425, 'confiance_moyenne': 0.144}
```

La collecte ne prévient plus : le nom est connu. Le ministère a son périmètre,
la requête garde 1 674 questions écrites et n'en écarte plus aucune.
L'entraînement passe de 1 661 à 1 662 exemples : la question est revenue.
Les scores bougent un peu, parce que le découpage entre apprentissage et test
change avec une question de plus ; ils ne servent pas à juger cet essai.

## 5. Le retour à l'état de départ

```
$ git checkout bloc1_donnees/perimetres.csv
1 chemin mis à jour depuis l'index
$ git status --short

$ docker compose -p essai-e5 down -v
 Container essai-e5-db-1 Stopping 
 Container essai-e5-db-1 Stopped 
 Container essai-e5-db-1 Removing 
 Container essai-e5-db-1 Removed 
 Volume essai-e5_donnees Removing 
 Network essai-e5_default Removing 
 Volume essai-e5_donnees Removed 
 Network essai-e5_default Removed 
```

`perimetres.csv` est rétabli, et la base jetable est supprimée avec son volume.

## Ce que montre cet essai

La marche à suivre de `docs/incidents/2026-12-remaniement.md` fonctionne
jusqu'au bout : une ligne dans `perimetres.csv`, un nouveau rangement, et la
question écartée revient dans les exemples de l'entraînement (1 673 gardées et
1 écartée avant, 1 674 et 0 après ; 1 661 puis 1 662 exemples). Une limite
reste : l'entraînement ne dit toujours pas combien de questions il écarte. On
le lit par la requête de comptage, pas dans son journal.
