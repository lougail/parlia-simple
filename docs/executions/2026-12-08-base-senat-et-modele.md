# La troisième source et le modèle sur le titre et le texte — 8 décembre 2026

Sur une base jetable (PostgreSQL 18 dans un conteneur à part, port 5441), avec
les vraies données du Sénat. Les mots de passe de l'essai étaient tirés au
hasard et ne figurent pas ici : `$DATABASE_URL` et `$SENAT_SOURCE_URL` les
contiennent.

## 1. Restaurer la base du Sénat

Le dump publié par le Sénat (`questions.sql`, 937 Mo, état du 10 septembre 2026)
est restauré dans une base à part, `senat_source`. Il donne les tables au rôle
`opendata` : on crée ce rôle avant, pour que la restauration passe.

```
$ docker exec parlia-construction-db psql -U parlia -d parlia -c "CREATE ROLE opendata" -c "CREATE DATABASE senat_source"
CREATE ROLE
CREATE DATABASE
$ docker exec -i parlia-construction-db psql -U parlia -d senat_source -q < questions.sql
ERROR:  role "postgres" does not exist
ERROR:  role "postgres" does not exist
```

Les deux erreurs viennent de droits donnés à un rôle `postgres` qui n'existe
pas ici : elles ne changent rien aux données. La restauration prend 15 secondes.

```
$ psql -d senat_source -c "SELECT natquecod, count(*), count(minreplib1) AS avec_reponse FROM questions.tam_questions WHERE datejodepot >= '2017-01-01' GROUP BY 1"
 natquecod | count | avec_reponse
-----------+-------+--------------
 QE        | 52462 |        35357
 QG        |  4398 |         4398
 QOSD      |  4830 |         3800
```

## 2. Les trois sources, l'une après l'autre

```
$ docker exec -i parlia-construction-db psql -U parlia -d parlia -q < bloc1_donnees/schema.sql
$ uv run python -m bloc1_donnees.collecte
2026-12-08 09:39:49,084 INFO Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-08 09:39:52,511 INFO 5230 questions après nettoyage
2026-12-08 09:39:54,314 INFO 5230 questions rangées dans la base
$ uv run python -m bloc1_donnees.collecte_base_senat
...
2026-12-08 09:40:14,513 INFO 50000 questions rangées
2026-12-08 09:40:15,314 INFO 52462 questions rangées
2026-12-08 09:40:15,316 INFO Terminé : 52462 questions de la base du Sénat rangées dans ParlIA
```

La collecte de la base du Sénat prend 21 secondes, par lots de 5 000.

```
$ psql -d parlia -c "SELECT count(*), count(texte), count(ministere_reponse_id), min(date_publication), max(date_publication) FROM question"
 count | count | count |    min     |    max
-------+-------+-------+------------+------------
 54603 | 52462 | 36902 | 2017-01-05 | 2026-12-03
```

54 603 questions : les 52 462 de la base du Sénat, plus les questions du fichier
CSV qu'elle n'a pas (les plus récentes, et les questions orales). 52 462 ont
leur texte.

## 3. Le rattachement des ministères

Avant de compléter `perimetres.csv`, 137 noms de ministère sur 195 n'avaient
pas de portefeuille. Ils ont été rangés dans les 24 portefeuilles existants, en
suivant la succession des ministères tenue par le Sénat (la colonne `minidremp`
de `tam_ministeres`), et les rattachements déjà vérifiés dans parlia-mini. Les
cas ambigus ont été tranchés à la main, par le domaine (par exemple
« Jeunesse et engagement » dans « Sports, jeunesse et vie associative »).

Après la mise à jour du fichier, on relance la collecte : chaque ministère
reçoit son portefeuille.

```
$ uv run python -m bloc1_donnees.collecte_base_senat
2026-12-08 09:41:00,072 INFO Terminé : 52462 questions de la base du Sénat rangées dans ParlIA
$ psql -d parlia -c "SELECT count(*) AS ministeres, count(perimetre) AS rattaches FROM ministere"
 ministeres | rattaches
------------+-----------
        195 |       195
$ psql -d parlia -c "SELECT nom FROM ministere WHERE perimetre IS NULL"
 nom
-----
(0 rows)
```

Aucun ministère sans portefeuille. Les exemples par portefeuille (questions
avec une réponse) :

```
$ psql -d parlia -c "SELECT m.perimetre, count(*) FROM question q JOIN ministere m ON m.id = q.ministere_reponse_id GROUP BY 1 ORDER BY 2"
               perimetre                | count
----------------------------------------+-------
 Outre-mer                              |    75
 Mer et pêche                           |   147
 Égalité entre les femmes et les hommes |   207
 Numérique et intelligence artificielle |   300
 Premier ministre                       |   332
 Sports, jeunesse et vie associative    |   412
 Fonction publique                      |   472
 Enseignement supérieur et recherche    |   558
 Armées et anciens combattants          |   597
 Industrie et énergie                   |   757
 Logement et ville                      |   798
 Culture                                |   816
 Transports                             |  1216
 Justice                                |  1309
 Travail et solidarités                 |  1530
 Comptes publics                        |  1575
 Europe et affaires étrangères          |  1717
 Éducation nationale                    |  2079
 Transition écologique                  |  2504
 Agriculture et alimentation            |  2926
 Territoires et décentralisation        |  3640
 Économie, finances et entreprises      |  3662
 Intérieur                              |  3693
 Santé, familles et autonomie           |  5580
```

## 4. La formule d'ouverture retirée

Commande : un court script qui applique `retirer_la_formule` à chaque texte de
la base et compte ceux qu'elle a raccourcis.

```python
from bloc2_modele.preparer_texte import retirer_la_formule
from commun.base_de_donnees import connexion

with connexion() as conn:
    textes = [t for (t,) in conn.execute("SELECT texte FROM question WHERE texte IS NOT NULL")]
retiree = sum(retirer_la_formule(t) != t.strip() for t in textes)
print(f"{len(textes)} textes, formule retirée dans {retiree} ({retiree / len(textes):.1%})")
```

```
52462 textes, formule retirée dans 51722 (98.6%)
```

## 5. L'entraînement sur le titre et le texte

```
$ uv run python -m bloc2_modele.entrainer
2026-12-08 09:43:55,008 INFO 36902 exemples, 24 périmètres
2026-12-08 09:45:05,188 INFO Scores : {'exemples_appris': 29521, 'exemples_test': 7381, 'perimetres': 24, 'exactitude': 0.736, 'exactitude_top_3': 0.932, 'f1_macro': 0.688, 'confiance_moyenne': 0.433}
```

L'entraînement prend 1 minute 13 secondes. Sur 7 381 questions que le modèle
n'a pas vues, le bon portefeuille est proposé en premier 74 fois sur 100, et il
est dans les trois propositions 93 fois sur 100 (F1 macro : 0,69). Le
7 décembre, sur le titre seul et un an de questions : 47, 65 et 0,41.

## 6. D'où vient le gain : deux mesures simples

Commande : un script ponctuel qui reprend `REQUETE_EXEMPLES`, `preparer`,
`creer_le_modele` et le même découpage (`random_state=42`) que `entrainer.py`.
Il mesure (a) le modèle ci-dessus quand on ne lui donne que le titre, et (b) un
modèle appris sur le titre seul des mêmes 36 902 questions.

```
modele titre+texte, test sur le titre seul : top1 0.629 top3 0.844 confiance moyenne 0.291
modele appris sur le titre seul (memes questions) : top1 0.649 top3 0.86 confiance moyenne 0.358 4 s
```

| Ce que lit le modèle | Questions | Premier rang | Dans les trois | F1 macro |
|---|---:|---:|---:|---:|
| Titre seul, un an (7 décembre) | 2 864 | 0,466 | 0,653 | 0,412 |
| Titre seul, depuis 2017 | 36 902 | 0,649 | 0,860 | — |
| Titre et texte, depuis 2017 | 36 902 | 0,736 | 0,932 | 0,688 |

Le plus gros du gain vient du nombre d'exemples (de 65 à 86 dans les trois),
le texte ajoute le reste (de 86 à 93).

Un réglage du TF-IDF a aussi été essayé (`sublinear_tf=True`, `min_df=3`,
300 000 mots au plus) : 0,732, 0,931 et 0,684, pas mieux. Le réglage du
7 décembre est gardé.

## 7. L'API du modèle, avec et sans texte

Commande : l'API lancée avec `uvicorn bloc2_modele.api_modele:app --port 8731`,
puis appelée avec `curl` (un jeton demandé à `/token`, puis `/predire`).

```
== santé ==
{"statut":"ok","modele_charge":true}
== titre seul : Fermeture des bureaux de poste en zone rurale ==
{"propositions":[{"perimetre":"Numérique et intelligence artificielle","score":0.273},{"perimetre":"Premier ministre","score":0.203},{"perimetre":"Économie, finances et entreprises","score":0.095}]}
== titre seul : Effectifs de la gendarmerie dans les communes rurales ==
{"propositions":[{"perimetre":"Intérieur","score":0.549},{"perimetre":"Territoires et décentralisation","score":0.167},{"perimetre":"Premier ministre","score":0.035}]}
== titre seul : Prix du gazole non routier pour les agriculteurs ==
{"propositions":[{"perimetre":"Agriculture et alimentation","score":0.284},{"perimetre":"Économie, finances et entreprises","score":0.123},{"perimetre":"Comptes publics","score":0.1}]}
== titre et texte (texte inventé, avec sa formule d'ouverture) ==
{"propositions":[{"perimetre":"Agriculture et alimentation","score":0.611},{"perimetre":"Économie, finances et entreprises","score":0.092},{"perimetre":"Industrie et énergie","score":0.062}]}
== texte trop long ==
code 422
```

Avec son texte, la question sur le gazole non routier passe de 28 % à 61 % pour
l'agriculture.

## 8. Le seuil de l'alerte « confiance basse »

Le score moyen du premier ministère proposé vaut 0,433 avec le texte, et 0,291
quand on ne donne que le titre (section 6). L'application accepte une question
sans texte : le seuil doit rester sous le niveau du titre seul. Il passe de
0,10 à 0,20 (`monitoring/alertes.yml`).

## 9. Les plans des requêtes (EXPLAIN)

La requête de la base du Sénat utilise l'index de la date du Sénat :

```
$ psql -d senat_source -c "EXPLAIN ANALYZE <requete_base_senat.sql>"
 Incremental Sort  (actual time=4.968..196.740 rows=52462.00 loops=1)
   Sort Key: datejodepot, reference
   Presorted Key: datejodepot
   ->  Index Scan using ixi_datejodepot on tam_questions  (actual time=0.463..156.387 rows=52462.00 loops=1)
         Index Cond: (datejodepot >= '2017-01-01 00:00:00'::timestamp without time zone)
         Filter: ((reference IS NOT NULL) AND ((natquecod)::text = 'QE'::text))
         Rows Removed by Filter: 9228
 Execution Time: 198.467 ms
```

La liste des questions récentes de l'API de données utilise l'index
`question_date_idx`, et ne lit que 20 lignes sur 54 603 :

```
$ psql -d parlia -c "EXPLAIN ANALYZE <REQUETE_QUESTIONS, sans filtre, limite 20>"
 Limit  (actual time=0.022..0.029 rows=20.00 loops=1)
   ->  Nested Loop Left Join  (actual time=0.022..0.028 rows=20.00 loops=1)
         ->  Index Scan using question_date_idx on question q  (actual time=0.016..0.018 rows=20.00 loops=1)
         ->  Memoize  (actual time=0.000..0.000 rows=0.00 loops=20)
               ->  Index Scan using ministere_pkey on ministere m
 Execution Time: 0.061 ms
```

## 10. Les tests

```
$ DATABASE_URL=... uv run pytest --cov
92 passed, 2 warnings in 5.67s
TOTAL                                    392     23    94%
$ uv run ruff check . && uv run ruff format --check .
Ruff: No issues found
28 files already formatted
$ uv run bandit -r commun bloc1_donnees bloc2_modele bloc3_application -q
(aucun problème)
```
