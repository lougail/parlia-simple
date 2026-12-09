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
$ time uv run --env-file essai.env python -m bloc1_donnees.mettre_a_jour_base_senat
13:49:22,724 INFO mettre_a_jour_base_senat Téléchargement de https://data.senat.fr/data/questions/questions.zip
13:58:36,814 INFO mettre_a_jour_base_senat Archive téléchargée : 284 Mo
13:58:38,001 INFO mettre_a_jour_base_senat Dump extrait : 998 Mo
13:58:52,354 INFO mettre_a_jour_base_senat Dump restauré (2 erreur(s) de psql, 2 attendues sur le rôle postgres)
13:58:52,413 INFO mettre_a_jour_base_senat 294837 questions dans la base du Sénat
13:59:18,891 INFO mettre_a_jour_base_senat Base senat_source effacée
13:59:18,892 INFO mettre_a_jour_base_senat Fichiers téléchargés effacés
13:59:18,892 INFO mettre_a_jour_base_senat Terminé : 47555 questions de la base du Sénat rangées dans ParlIA
(les lignes « N questions rangées » de la collecte, une par lot de 5 000, sont retirées)
real 9:57
```

Les durées se lisent dans les heures du journal : le téléchargement prend 9
minutes 14 (de 13:49:22 à 13:58:36) ; l'extraction 1 seconde ; la
restauration 14 secondes (jusqu'à 13:58:52) ; la collecte 26 secondes
(jusqu'à 13:59:18). Les tailles sont en millions d'octets : 284 922 556
octets pour l'archive.

Un second passage a eu lieu à 14:30, après les corrections de la règle de la
formule (section 6) : le même fichier du 9 décembre, servi par un petit
serveur local (`python -m http.server 8765` dans le dossier du fichier,
`URL_DUMP_SENAT=http://127.0.0.1:8765/questions.zip`), pour ne pas le
télécharger une seconde fois :

```
$ time uv run --env-file essai.env python -m bloc1_donnees.mettre_a_jour_base_senat
14:30:33,454 INFO mettre_a_jour_base_senat Téléchargement de http://127.0.0.1:8765/questions.zip
14:30:33,680 INFO mettre_a_jour_base_senat Archive téléchargée : 284 Mo
14:30:34,939 INFO mettre_a_jour_base_senat Dump extrait : 998 Mo
14:30:51,893 INFO mettre_a_jour_base_senat Dump restauré (2 erreur(s) de psql, 2 attendues sur le rôle postgres)
14:30:51,939 INFO mettre_a_jour_base_senat 294837 questions dans la base du Sénat
14:31:12,218 INFO mettre_a_jour_base_senat Base senat_source effacée
14:31:12,219 INFO mettre_a_jour_base_senat Fichiers téléchargés effacés
14:31:12,219 INFO mettre_a_jour_base_senat Terminé : 47555 questions de la base du Sénat rangées dans ParlIA
real 0:40
```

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
n'en ont pas : 12 321 caduques, 2 763 en cours (63 autres questions
« en cours » ont déjà leur réponse), 2 112 retirées et 225 transformées en
question orale (12 321 + 2 763 + 2 112 + 225 = 17 421). La colonne `dont_rappels` compte les rappels, que la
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

L'ancien `entrainer.py` est celui de `main` avant cette correction (commit
`d41eb4d`) ; il ne diffère du nouveau que par le tri :

```
$ git show d41eb4d:bloc2_modele/entrainer.py > $ESSAI/ancien/entrainer_ancien.py
$ git diff d41eb4d 7b04ba4 -- bloc2_modele/entrainer.py | grep "^[-+][^-+]"
+# ORDER BY : sans lui, PostgreSQL rend les lignes dans l'ordre où elles sont
+# rangées sur le disque, qui change après une collecte. Le tirage au hasard,
+# même avec random_state fixé, tomberait alors sur d'autres questions.
+    ORDER BY q.reference
-        random_state=42,  # le même découpage à chaque lancement
+        random_state=42,  # avec l'ORDER BY de la requête : le même découpage à chaque lancement
```

Le script, `stabilite.sh` (`$ESSAI` : le dossier de l'essai, hors du dépôt,
qui contient `essai.env`) :

```bash
#!/bin/bash
# Deux entraînements avant et après un changement d'ordre des lignes sur le disque,
# avec l'ancien entrainer.py (sans ORDER BY) et le nouveau.
cd $ESSAI/parlia-simple && set -a && . $ESSAI/essai.env && set +a
ancien() { (cd $ESSAI/ancien && PYTHONPATH=$ESSAI/parlia-simple uv run --project $ESSAI/parlia-simple --env-file $ESSAI/essai.env python entrainer_ancien.py 2>&1 | grep -o "Scores.*"); }
nouveau() { uv run --env-file $ESSAI/essai.env python -m bloc2_modele.entrainer 2>&1 | grep -oE "[0-9]+ exemples.*|Scores.*"; }
echo "== 1. l'ordre des lignes tel que la collecte l'a laissé"
echo "-- ancien entrainer.py (sans ORDER BY)"; ancien
echo "-- nouveau entrainer.py (ORDER BY q.reference)"; nouveau
echo "== 2. on change l'ordre sur le disque : 20 000 lignes réécrites passent en fin de table"
docker compose exec -T db psql -U parlia -d parlia -c "UPDATE question SET titre = titre WHERE reference IN (SELECT reference FROM question ORDER BY md5(reference) LIMIT 20000)"
echo "-- ancien entrainer.py (sans ORDER BY)"; ancien
echo "-- nouveau entrainer.py (ORDER BY q.reference)"; nouveau
```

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
tirage au hasard sur la base du jour, avec la règle de la formule du commit
`797787f` : 0,735 au premier rang, 0,945 dans les trois, 0,684 de F1 macro,
sur 6 457 questions de test.

Avec la règle retenue (section 6), le même entraînement, sur la base du
second passage :

```
$ time uv run --env-file essai.env python -m bloc2_modele.entrainer
14:33:45,176 INFO entrainer 32285 exemples, 24 périmètres
14:34:27,544 INFO entrainer Scores : {'exemples_appris': 25828, 'exemples_test': 6457, 'perimetres': 24, 'exactitude': 0.734, 'exactitude_top_3': 0.946, 'f1_macro': 0.683, 'confiance_moyenne': 0.44}
real 0:46
```

0,734 au premier rang, 0,946 dans les trois, 0,683 de F1 macro : à un
millième près, les mêmes scores. L'entraînement prend 46 secondes.

## 6. La formule d'ouverture : sans « que », avec « que », et la règle retenue

Trois versions de `retirer_la_formule()` comparées sur les 47 555 textes :
celle de `main` (sans « que »), celle du commit `797787f` (avec « que » et
« qu' »), et la règle retenue, où « alors que », « ainsi que » et « tandis
que » n'ouvrent pas le sujet. Le script, `formule_base.py` :

```python
"""La formule d'ouverture sur les questions écrites de la base, avec trois versions de la règle.

Lancement, depuis le dépôt, la base du projet remplie :
    git show main:bloc2_modele/preparer_texte.py > preparer_ancien.py
    git show 797787f:bloc2_modele/preparer_texte.py > preparer_avec_que.py
    uv run --env-file .env python formule_base.py
"""

import collections
import os
import random
import re
import sys

sys.path[:0] = [".", os.environ["ESSAI"] + "/ancien"]
import preparer_ancien as sans_que
import preparer_avec_que as avec_que

from bloc2_modele import preparer_texte as retenue
from commun.base_de_donnees import connexion

with connexion() as conn:
    textes = [
        t.strip()
        for (t,) in conn.execute(
            "SELECT texte FROM question WHERE nature = 'QE' AND texte IS NOT NULL ORDER BY reference"
        )
    ]
MINISTRE = re.compile(r"\b(ministre|secrétaire d'[ÉE]tat|garde des sceaux)\b", re.I)
versions = {
    "sans « que » (main)": [sans_que.retirer_la_formule(t) for t in textes],
    "avec « que » (797787f)": [avec_que.retirer_la_formule(t) for t in textes],
    "avec « que », sauf alors, ainsi, tandis que": [retenue.retirer_la_formule(t) for t in textes],
}
for nom, coupes in versions.items():
    entiers = sum(c == t for c, t in zip(coupes, textes))
    ministre = sum(bool(MINISTRE.search(c[:80])) for c in coupes)
    print(
        f"{nom} : {len(textes)} textes, formule restée (texte entier) {entiers} "
        f"({entiers / len(textes):.2%}), un ministre dans les 80 premiers caractères "
        f"{ministre} ({ministre / len(textes):.2%})"
    )

# Les textes que « que » coupe autrement : le mot juste avant le « que » qui coupe.
a, b, c = versions.values()
change = [i for i in range(len(textes)) if a[i] != b[i]]
mot_avant = collections.Counter()
for i in change:
    avant_coupe = textes[i][: len(textes[i]) - len(b[i])].rstrip()
    m = re.search(r"(\S+)\s+(?:que|qu'|qu’)\S*$", avant_coupe)
    mot_avant[m.group(1).lower().strip(",;") if m else "?"] += 1
# Noms suivis d'un « que » relatif, relevés à la main dans la liste complète.
NOMS = [
    "difficultés",
    "mesures",
    "inquiétudes",
    "dispositions",
    "l'importance",
    "situation",
    "moyens",
    "formalités",
    "problèmes",
    "informations",
    "sanctions",
    "discriminations",
    "document",
    "réponse",
]
print(f"\nTextes que « que » coupe autrement qu'avant : {len(change)}")
for mot in ["alors", "ainsi", "tandis"]:
    print(f"  « {mot} que » : {mot_avant[mot]}")
print(f"  un « que » relatif après un nom (relevé à la main) : {sum(mot_avant[n] for n in NOMS)}")
devenus = [i for i in change if not MINISTRE.search(a[i][:80]) and MINISTRE.search(b[i][:80])]
print(f"  un ministre arrive en tête à cause de « que » : {len(devenus)}")

change = [i for i in range(len(textes)) if a[i] != c[i]]
plus_tot = [i for i in change if a[i] != textes[i]]
devenus = [i for i in change if not MINISTRE.search(a[i][:80]) and MINISTRE.search(c[i][:80])]
print(
    f"\nRègle retenue, comparée à main : {len(change)} textes coupés autrement, dont "
    f"{len(change) - len(plus_tot)} qui restaient entiers et {len(plus_tot)} coupés plus tôt ; "
    f"un ministre arrive en tête dans {len(devenus)}"
)
print(
    "\nVingt textes changés, tirés au hasard (graine 0) : les 70 premiers caractères après la coupe,"
)
print("les mots à majuscule remplacés par X (aucun nom de personne) :")


def masque(s: str) -> str:
    return re.sub(r"\b[A-ZÀ-Ý][\w'’-]+", "X", s[:70]).replace("\n", " ")


for i in sorted(random.Random(0).sample(change, 20)):
    print(f"  avant : {masque(a[i])}\n  après : {masque(c[i])}\n")
```

```
$ git show main:bloc2_modele/preparer_texte.py > $ESSAI/ancien/preparer_ancien.py
$ git show 797787f:bloc2_modele/preparer_texte.py > $ESSAI/ancien/preparer_avec_que.py
$ ESSAI=$ESSAI uv run --env-file essai.env python formule_base.py
sans « que » (main) : 47555 textes, formule restée (texte entier) 727 (1.53%), un ministre dans les 80 premiers caractères 738 (1.55%)
avec « que » (797787f) : 47555 textes, formule restée (texte entier) 353 (0.74%), un ministre dans les 80 premiers caractères 408 (0.86%)
avec « que », sauf alors, ainsi, tandis que : 47555 textes, formule restée (texte entier) 370 (0.78%), un ministre dans les 80 premiers caractères 424 (0.89%)

Textes que « que » coupe autrement qu'avant : 623
  « alors que » : 16
  « ainsi que » : 17
  « tandis que » : 0
  un « que » relatif après un nom (relevé à la main) : 28
  un ministre arrive en tête à cause de « que » : 3

Règle retenue, comparée à main : 601 textes coupés autrement, dont 357 qui restaient entiers et 244 coupés plus tôt ; un ministre arrive en tête dans 3

Vingt textes changés, tirés au hasard (graine 0) : les 70 premiers caractères après la coupe,
les mots à majuscule remplacés par X (aucun nom de personne) :
  avant : M. X X expose à M. le X ministre que les pays membre
  après : les pays membres des X unies se sont engagés à consacrer 0,7 %  

  avant : une propriété privée jouxtant une voie communale, avaient leurs racine
  après : des arbres anciens plantés sur une propriété privée jouxtant une voie 

  avant : le dispositif peut s'appliquer sans différence à des titulaires ou à d
  après : certains employés travaillent régulièrement le dimanche. X lui dema

  avant : X X X expose à M. le ministre d'X, ministre de l'int
  après : il est victime d'une mutation interne illégale. X lui demande comme

  avant : le territoire national des cimetières privés. X lui demande si la c
  après : il existe sur le territoire national des cimetières privés. X lui d

  avant : M. X X X expose à X la garde des sceaux, ministre de la 
  après : les maires établissent souvent des certificats administratifs rapporta

  avant : une propriété privée menace de s'abattre sur une propriété riveraine. 
  après : un arbre planté sur une propriété privée menace de s'abattre sur une p

  avant : X X X expose à X la ministre des solidarités et de la s
  après : lorsqu'un retraité utilise le portail national : https://www.lassuranc

  avant : la commune peut provoquer la saisine du comité médical ou du médecin d
  après : il serait inapte physiquement. X lui demande si la commune peut pro

  avant : M. X X appelle l'attention de M. le ministre de l'i
  après : aux candidats des communes de plus de 9 000 habitants. X, c

  avant : M. X X X expose à M. le ministre de l'intérieur le fait qu
  après : certaines communes rencontrent des difficultés pour maintenir l'entret

  avant : X X X expose à M. le ministre de l'intérieur le fait qu
  après : l'ordonnance n°2013-1184 du 19 décembre 2013 relative à l'amélioration

  avant : M. X X X expose à M. le ministre de la cohésion des territ
  après : la notion de zones d'activités touristiques n'a pas fait l'objet, de l

  avant : X X X demande à M. le ministre délégué auprès du ministr
  après : ce service autotrain était un service ferroviaire de transport d'autom

  avant : le fait qu'un terrain militaire occupe 1 672 hectares sur le ban commu
  après : elle était ainsi rédigée : « X question écrite du 13 juillet 2017 n'a

  avant : M. X X rappelle à M. le ministre de la transition écologique
  après : , par une décision du 1er juillet 2021, le X d'X a reconnu le

  avant : M. X X souligne à M. le ministre de l'agriculture et de la s
  après : la mise en œuvre, dès ce 1er janvier 2023, de la certification haute v

  avant : le service public peut procéder d'office à l'exécution des travaux de 
  après : un administré déversait les eaux pluviales de son immeuble dans le rés

  avant : M. X X X expose à M. le ministre de l'intérieur et des out
  après : le lancement du chantier nécessite la levée de l'arrêté de péril, il l

  avant : X X X appelle l'attention de X la ministre de la 
  après : les examens médicaux et analyses soient plus fréquents pour que la mal
```

Ce que disent ces mesures :

- sans « que », la formule reste entière dans 1,53 % des textes ; avec
  « que », dans 0,74 % ; avec la règle retenue, dans 0,78 % ;
- parmi les 623 textes que « que » coupe autrement, 16 le sont sur « alors
  que » et 17 sur « ainsi que » (aucun sur « tandis que ») : 33 textes, plus
  qu'une vingtaine. Couper là perd le sujet (« … la situation des AESH, alors
  que la rentrée approche ») ou garde un ministre en tête (« … ainsi que de
  M. le ministre de l'intérieur… ») : la règle retenue les exclut ;
- la limite qui reste : un « que » relatif placé après un nom (« le nombre de
  réservistes que compte… »), quand rien n'ouvre le sujet avant lui. Le mot
  qui précède le « que » de la coupe a été relevé à la main dans la liste
  complète des 623 textes : 28 fois un nom (« difficultés » 8, « mesures »
  3, « inquiétudes » 3, « dispositions » 2…). C'est une estimation ; la
  coupe y tombe trop loin et perd le début du sujet ;
- comparée à `main`, la règle retenue coupe autrement 601 textes, dont 357
  qui restaient entiers. Les scores du modèle ne bougent qu'au millième
  (section 5).

## 7. Les requêtes, avec et sans leur index (trois essais chacun)

Le script, `mesure_index.sh`, lancé quand la copie `senat_source` est
restaurée (elle est effacée après) :

```bash
#!/bin/bash
# Mesure la requête de la collecte et celle de l'API, avec puis sans leur index (trois essais).
cd $ESSAI/parlia-simple
P() { docker compose exec -T db psql -U parlia -d "$1" -At -c "$2"; }
REQ=$(grep -v '^--' bloc1_donnees/requete_base_senat.sql | tr '\n' ' ')
temps() { P "$1" "EXPLAIN (ANALYZE, FORMAT JSON) $2" | python3 -I -c "import json,sys; d=json.load(sys.stdin)[0]; print(d['Plan']['Node Type'], '|', round(d['Execution Time'],1), 'ms')"; }
echo "== requete_base_senat.sql, avec l'index ixi_datejodepot"
for i in 1 2 3; do temps senat_source "$REQ"; done
P senat_source "DROP INDEX questions.ixi_datejodepot"
echo "== requete_base_senat.sql, sans l'index"
for i in 1 2 3; do temps senat_source "$REQ"; done
API="SELECT q.reference, q.titre, q.date_publication, m.nom, m.perimetre FROM question AS q LEFT JOIN ministere AS m ON m.id = q.ministere_reponse_id WHERE NULL::text IS NULL OR m.perimetre = NULL ORDER BY q.date_publication DESC NULLS LAST, q.reference LIMIT 100 OFFSET 0"
echo "== GET /questions (limite 100), avec l'index question_date_idx"
for i in 1 2 3; do temps parlia "$API"; done
P parlia "DROP INDEX question_date_idx"
echo "== GET /questions (limite 100), sans l'index"
for i in 1 2 3; do temps parlia "$API"; done
P parlia "CREATE INDEX question_date_idx ON question (date_publication DESC NULLS LAST)"
```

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
[NbConvertApp] Writing 209566 bytes to notebooks/01-explorer-les-donnees.ipynb
real 8,1 s
$ uv run --env-file essai.env jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 notebooks/02-entrainer-et-comparer.ipynb
[NbConvertApp] Writing 208402 bytes to notebooks/02-entrainer-et-comparer.ipynb
real 7 min 2 s
```

Ces exécutions sont celles du second passage (section 1), avec la règle de
la formule retenue (section 6).

Les sorties sont gardées dans les notebooks ; les plus utiles, recopiées :

### Notebook 01, section 11 : pourquoi un autre périmètre a répondu

Chaque question écrite avec réponse est rangée dans un seul de quatre cas :
le périmètre du dépôt a répondu ; sinon, transmise un jour de transmission
en masse (au moins 100 transmissions ce jour-là, toutes natures, depuis
2017) ; sinon, déposée au périmètre « Premier ministre » ; sinon, réadressée
un jour ordinaire. Le délai est `delaijoursrep1`, calculé par le Sénat. Le
code est dans le notebook.

```
Questions écrites avec réponse : 32285
Ministère de réponse différent : 9641 (29.9%)
Périmètre de réponse différent : 6051 (18.7%)

               jours
tranche             
moins de 30     1792
30 à 99           21
100 à 299          7
300 à 999          3
1 000 et plus      6

          jour  transmissions
0   2017-06-23           4348
1   2018-09-05            160
2   2018-10-18            733
3   2018-11-13            180
4   2019-07-19            143
5   2020-07-07           3669
6   2022-05-21            225
7   2022-05-23           5927
8   2022-11-29            187
9   2023-07-21            541
10  2024-01-12            446
11  2024-09-23            237
12  2024-09-24           3699
13  2024-12-24           1469
14  2025-10-13           1738
15  2026-02-27            295

Questions écrites avec réponse : 32285

                                    questions   part  delai_median  \
cas                                                                  
1. le périmètre du dépôt a répondu      26234  0.813         112.0   
2. transmise après un remaniement        1280  0.040         223.0   
3. déposée au Premier ministre            340  0.011         111.0   
4. réadressée un jour ordinaire          4431  0.137         118.0   

                                    en_60_jours_ou_moins  
cas                                                       
1. le périmètre du dépôt a répondu                 0.228  
2. transmise après un remaniement                  0.012  
3. déposée au Premier ministre                     0.224  
4. réadressée un jour ordinaire                    0.186

Jours entre le dépôt et la transmission, médiane : 8
annee      2017  2018  2019  2020  2021  2022  2023  2024  2025  2026
questions   310   559   605   386   431   654   413   322   489   262

                                                                     questions
perimetre_depot                   perimetre_reponse                           
Intérieur                         Territoires et décentralisation          432
Économie, finances et entreprises Comptes publics                          360
Comptes publics                   Économie, finances et entreprises        244
Économie, finances et entreprises Industrie et énergie                     164
Travail et solidarités            Santé, familles et autonomie             157
Transition écologique             Transports                               103
                                  Logement et ville                        102
                                  Territoires et décentralisation           99
```

Le cas « Premier ministre » prend les quatre noms rangés dans ce périmètre
par `perimetres.csv` (« Premier ministre » 343 questions, « Première
ministre » 71, et deux noms des relations avec le Parlement, 5), moins
celles transmises un jour de transmission en masse : 340. Compter le seul
nom « Premier ministre » rendrait le cas 3 plus petit, et le cas 4 plus
grand d'autant.

### Notebook 02, sections 4 et 6 : les deux découpages

```
Tirage au hasard : 25828 pour apprendre, 6457 pour le test
Coupure dans le temps : le 26/11/2025
Douze derniers mois : 30481 pour apprendre, 1804 pour le test
Questions sans texte dans le test du hasard : 0.0%
Questions sans texte dans le test des douze mois : 0.0%

                                       modèle  questions apprises  questions de test  premier rang  dans les trois  F1 macro  secondes
0     régression logistique, tirage au hasard               25828               6457         0.734           0.946     0.683      42.7
1  régression logistique, douze derniers mois               30481               1804         0.708           0.940     0.648      70.7
```

Le tirage au hasard du notebook donne les mêmes scores qu'`entrainer.py`
(section 5, règle retenue) : 0,734, 0,946 et 0,683.

### Notebook 02, section 14 : le modèle face au choix du sénateur

```
                                              règle  premier rang  dans les trois
0                             le périmètre du dépôt         0.795             NaN
1                                         le modèle         0.708           0.940
2  le dépôt, puis les deux premiers choix du modèle           NaN           0.971

Questions de test : 1804
Mal adressées : 370 (20.5%)
Le modèle, premier rang : 0.489
Le modèle, dans les trois : 0.886
Le modèle recopie le dépôt : 0.295
Le dépôt, puis deux choix du modèle : 0.857
```

Sur les douze derniers mois, le périmètre du dépôt est le bon 79,5 fois sur
100, le premier choix du modèle 70,8 fois (marge du test : 2,1 points). Sur
les 370 questions mal adressées, le modèle trouve le bon périmètre dans ses
trois propositions 88,6 fois sur 100.

## 9. Les tests

```
$ uv run --env-file essai.env pytest --cov -q
TOTAL                                        1161     33    97%
364 passed, 2 warnings in 21.69s
$ uv run --env-file essai.env pytest -m integration -q
18 passed, 346 deselected, 1 warning in 6.36s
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
