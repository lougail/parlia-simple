# La recherche des questions proches, sur la base du Sénat — 10 décembre 2026

Sur une base PostgreSQL 18 jetable, dans un conteneur à part
(`postgres:18-alpine`, publié sur le port 5547 de cet ordinateur), supprimé à
la fin avec ses données. Le mot de passe de l'essai ne figure pas ici :
`$DATABASE_URL` et `$SENAT_SOURCE_URL` le contiennent, lus dans un fichier
d'environnement hors du dépôt (`essai.env`).

La base du Sénat est une copie plus ancienne que celle du 9 décembre (293 520
questions au lieu de 294 837). Elle a été restaurée depuis un fichier
`questions.sql` déjà sur le poste, lu sans être modifié.

Aucun appel n'est parti chez Mistral pendant cet essai : la clé
`MISTRAL_API_KEY` n'était pas donnée. La réponse écrite par Mistral reste donc
à essayer.

`psql` n'est pas installé sur le poste : les commandes `psql` ci-dessous sont
lancées dans le conteneur, `docker exec rag-essai-pg psql -U parlia -d <base> -c "…"`.

## 1. Restaurer la copie de la base du Sénat

```
$ psql -d parlia -c "CREATE ROLE opendata" -c "CREATE DATABASE senat_source"
$ time (docker exec -i rag-essai-pg psql -U parlia -d senat_source -q < questions.sql 2>&1 | grep -c ERROR)
2
17,1 s au total
```

Les deux erreurs sont les deux attendues, sur le rôle `postgres` absent
(`mettre_a_jour_base_senat.py`, `ERREURS_ATTENDUES`).

## 2. Combien de réponses a une question

Les questions que la collecte garde : écrites, depuis 2017, avec une
référence, sans les questions de rappel.

```
$ psql -d senat_source -c "WITH f AS (SELECT q.id FROM questions.tam_questions q
    WHERE natquecod='QE' AND datejodepot>='2017-01-01' AND reference IS NOT NULL
    AND refquerappelee IS NULL),
  n AS (SELECT f.id, count(r.idque) AS nb FROM f
    LEFT JOIN questions.tam_reponses r ON r.idque=f.id GROUP BY f.id)
  SELECT nb, count(*) FROM n GROUP BY nb ORDER BY nb"
 nb | count
----+-------
  0 | 14975
  1 | 31647
```

Une question a donc zéro ou une réponse, jamais deux. Sur toute la base
(depuis 1978), quelques questions plus anciennes en ont deux :

```
$ psql -d senat_source -c "SELECT count(*), count(DISTINCT idque) FROM questions.tam_reponses"
 count  | count
--------+--------
 235239 | 235067
```

Les errata ne sont pas des lignes en plus. Le Sénat les range sur la même
ligne, dans la colonne `txterrrep`. Pour les questions écrites depuis 2017,
rappels compris :

```
$ psql -d senat_source -c "SELECT count(*) FILTER (WHERE btrim(txterrrep)<>'') errata_non_vides
    FROM questions.tam_reponses r JOIN questions.tam_questions q ON q.id=r.idque
    WHERE natquecod='QE' AND datejodepot>='2017-01-01'"
 errata_non_vides
------------------
               34
```

Sans les questions de rappel, il en reste 28 (partie 3). Un erratum dit ce
qu'il faut changer (« Remplacer le texte de la réponse par… », « Après la
phrase… ») : la collecte le place donc avant le texte, au lieu de remplacer
la réponse. Avant, et pas après : l'extrait envoyé à Mistral coupe les
longues réponses, et l'erratum doit y rester.

Deux autres constats, sur les mêmes 31 647 lignes :

```
$ psql -d senat_source -c "WITH f AS (SELECT q.id FROM questions.tam_questions q
    WHERE natquecod='QE' AND datejodepot>='2017-01-01' AND reference IS NOT NULL
    AND refquerappelee IS NULL)
  SELECT count(*) FILTER (WHERE urlrep IS NOT NULL) avec_url,
         count(DISTINCT idrepunique) idrep, count(*)
  FROM questions.tam_reponses r JOIN f ON f.id=r.idque"
 avec_url | idrep | count
----------+-------+-------
        0 | 24994 | 31647

$ psql -d senat_source -c "SELECT idrepunique, count(*) FROM questions.tam_reponses r
    JOIN questions.tam_questions q ON q.id=r.idque
    WHERE natquecod='QE' AND datejodepot>='2017-01-01'
    GROUP BY 1 HAVING count(*)>1 ORDER BY 2 DESC LIMIT 1"
 idrepunique                | count
----------------------------+-------
 49d49f6d:168ff33bf6e:-7fe7 |    56
```

- la colonne `urlrep`, l'adresse de la réponse, est vide sur toutes ces
  lignes : l'adresse d'une source vient du fichier CSV, qui ne couvre que
  l'année écoulée ;
- une même réponse peut servir à plusieurs questions : 24 994 identifiants
  de réponse (`idrepunique`) pour 31 647 lignes, jusqu'à 56 questions pour une
  seule réponse. Chaque question garde sa copie du texte.

## 3. La collecte des questions et des réponses

```
$ psql -d parlia < bloc1_donnees/schema.sql
$ time uv run --env-file essai.env python -m bloc1_donnees.collecte_base_senat
… INFO collecte_base_senat Terminé : 46622 questions de la base du Sénat rangées dans ParlIA
31,5 s au total
(les lignes « N questions rangées » de la collecte, une par lot de 5 000, sont retirées)

$ psql -d parlia -c "SELECT (SELECT count(*) FROM question) questions,
    (SELECT count(*) FROM reponse) reponses,
    (SELECT count(*) FROM reponse WHERE texte LIKE '%Erratum : %') errata,
    (SELECT round(avg(length(texte))) FROM reponse) long_moy"
 questions | reponses | errata | long_moy
-----------+----------+--------+----------
     46622 |    31647 |     28 |     2972
```

Le texte d'une réponse avec erratum commence par « Erratum : ». Les 28
errata sont comptés après la dernière collecte, celle qui place l'erratum
avant le texte (la première, ci-dessus, le plaçait encore après) :

```
$ psql -d parlia -c "SELECT count(*), count(*) FILTER (WHERE texte LIKE 'Erratum : %') FROM reponse"
31647|28
```

La collecte relancée une deuxième fois ne crée aucun doublon :

```
$ time uv run --env-file essai.env python -m bloc1_donnees.collecte_base_senat
… INFO collecte_base_senat Terminé : 46622 questions de la base du Sénat rangées dans ParlIA
24,6 s au total
$ psql -d parlia -c "SELECT (SELECT count(*) FROM question), (SELECT count(*) FROM reponse)"
 count | count
-------+-------
 46622 | 31647
```

Une troisième collecte, après le changement de place de l'erratum, rend encore
46 622 questions et 31 647 réponses.

Rejouer `schema.sql` sur cette base déjà remplie ajoute la colonne
`recherche` et son index sans rien effacer :

```
$ psql -d parlia -c "SELECT pg_size_pretty(pg_total_relation_size('question'))"
 163 MB
```

## 4. Le choix du classement

Trois formes ont été essayées sur les douze questions de la partie 5, avec la
recherche en « ou » (`plainto_tsquery`, puis « et » remplacé par « ou ») :

| Forme | Ce qu'on a vu |
|---|---|
| `ts_rank_cd`, titre et texte au même poids | Les longs textes gagnent. « Comment lutter contre les déserts médicaux ? » rend d'abord des questions sur les violences faites aux femmes, qui partagent « lutter » et « contre ». Les questions hors sujet ont des scores proches de celles du domaine |
| `ts_rank_cd`, titre au poids A, texte au poids D, options 1 et 32 (32 ne change pas l'ordre) | Meilleur, mais « Quelles aides pour les agriculteurs touchés par la sécheresse ? » rend d'abord une contribution de solidarité sur les transactions |
| `ts_rank`, titre au poids A, texte au poids D, options 1 et 32, puis 1 seule (même ordre) | Retenu : la première question trouvée parle du sujet dans sept cas sur huit (pas pour les maternités), et l'écart avec les questions hors sujet est le plus net |

`ts_rank_cd` tient compte de la distance entre les mots trouvés. Avec une
question en langage naturel, cette distance compte peu, et elle favorise les
textes où des mots courants se suivent. `ts_rank` compte seulement les mots
partagés, et leur poids.

## 5. Les douze questions

Commande : un script d'essai, gardé hors du dépôt, recopié ici. Il lance
`REQUETE_QUESTIONS_PROCHES` de `bloc2_service_ia/repondre.py` avec `nombre`
à 5, puis applique le seuil de `configuration.py` (0,04). Pour les questions
qui ont des sources, il compte la longueur du message que
`preparer_les_extraits()` enverrait à Mistral. Les huit premières questions
sont dans le domaine, les quatre dernières hors sujet.

```python
"""Essai de la recherche des questions proches sur la base jetable : résultats et durées."""

import sys, time
from bloc2_service_ia import configuration, repondre
from commun.base_de_donnees import connexion

QUESTIONS = [
    "Quelles aides pour les agriculteurs touchés par la sécheresse ?",
    "Fermeture des maternités en zone rurale",
    "Comment lutter contre les déserts médicaux ?",
    "Le prix de l'électricité pour les communes",
    "Que fait l'éducation nationale contre le harcèlement scolaire ?",
    "Le frelon asiatique menace les apiculteurs",
    "La sécurité des passages à niveau",
    "La retraite des agriculteurs est-elle revalorisée ?",
    "Quelle est la meilleure recette de tarte aux pommes ?",
    "Comment configurer le wifi de ma box internet à la maison ?",
    "Qui a gagné la coupe du monde de football en 2018 ?",
    "Quel temps fera-t-il demain à Lille ?",
]
mode = sys.argv[1]
if mode == "resultats":
    for q in QUESTIONS:
        with connexion() as conn:
            lignes = conn.execute(
                repondre.REQUETE_QUESTIONS_PROCHES, {"question": q, "nombre": 5}
            ).fetchall()
        gardees = [l for l in lignes if l[7] >= configuration.SEUIL_DE_PROXIMITE]
        print(f"\n### {q}\n")
        print(
            f"Meilleur score : {lignes[0][7]:.4f} ; gardées au-dessus du seuil : {len(gardees)} sur {len(lignes)}\n"
        )
        for l in lignes:
            marque = "gardée" if l[7] >= configuration.SEUIL_DE_PROXIMITE else "écartée"
            print(f"- {l[7]:.4f} {marque} · {l[0]} · {l[1][:90]}")
        if gardees:
            sources = [repondre.Source(*l) for l in gardees]
            message = repondre.preparer_les_extraits(q, sources)
            print(f"\nMessage pour Mistral : {len(message)} caractères")
else:
    durees = []
    for q in QUESTIONS:
        with connexion() as conn:
            plan = conn.execute(
                "EXPLAIN (ANALYZE) " + repondre.REQUETE_QUESTIONS_PROCHES,
                {"question": q, "nombre": 5},
            ).fetchall()
        texte = "\n".join(p[0] for p in plan)
        ms = float(texte.rsplit("Execution Time: ", 1)[1].split(" ")[0])
        index = "question_recherche_idx" in texte
        durees.append(ms)
        print(f"{ms:8.1f} ms  index utilisé : {'oui' if index else 'non'}  · {q}")
    durees.sort()
    print(f"médiane : {durees[len(durees) // 2]:.1f} ms ; maximum : {durees[-1]:.1f} ms")
```

```
$ PYTHONPATH=. DATABASE_URL=… .venv/bin/python mesurer_recherche.py resultats
```

### Quelles aides pour les agriculteurs touchés par la sécheresse ?

Meilleur score : 0.0488 ; gardées au-dessus du seuil : 5 sur 5

- 0.0488 gardée · SEQ181007038 · Canicule et sécheresse, mettent les agriculteurs de la région Bourgogne en grande difficul
- 0.0487 gardée · SEQ190711577 · Défaillance dans les aides aux agriculteurs
- 0.0473 gardée · SEQ180806603 · Soutien aux agriculteurs touchés par la sécheresse
- 0.0468 gardée · SEQ190912394 · Conséquences de la sécheresse pour les agriculteurs de l'Eure
- 0.0464 gardée · SEQ181107548 · Retards dans les paiements des aides aux agriculteurs

Message pour Mistral : 14122 caractères

### Fermeture des maternités en zone rurale

Meilleur score : 0.0739 ; gardées au-dessus du seuil : 5 sur 5

- 0.0739 gardée · SEQ180303586 · Seuil de fermeture d'une classe en zone rurale
- 0.0711 gardée · SEQ180203361 · Fermeture des classes en zones rurales
- 0.0705 gardée · SEQ180304029 · Nombreuses fermetures de classes ou d'écoles dans les zones rurales
- 0.0683 gardée · SEQ210321216 · Moratoire sur la fermeture de classes dans les zones rurales
- 0.0670 gardée · SEQ241001770 · Fermetures de classes en zone rurale

Message pour Mistral : 13522 caractères

### Comment lutter contre les déserts médicaux ?

Meilleur score : 0.0771 ; gardées au-dessus du seuil : 5 sur 5

- 0.0771 gardée · SEQ170124726 · Lutter contre les déserts médicaux
- 0.0757 gardée · SEQ220700743 · Formation des médecins maîtres de stage et lutte contre les déserts médicaux
- 0.0709 gardée · SEQ220701406 · Développement de la maîtrise de stage ambulatoire pour lutter contre les déserts médicaux
- 0.0688 gardée · SEQ171001553 · Lutte contre les déserts médicaux
- 0.0587 gardée · SEQ230607454 · Lutte contre les dérives de l'intérim médical et application de la loi n°2021-502 du 26 av

Message pour Mistral : 14469 caractères

### Le prix de l'électricité pour les communes

Meilleur score : 0.0798 ; gardées au-dessus du seuil : 5 sur 5

- 0.0798 gardée · SEQ220700964 · Blocage du prix de l'électricité pour les collectivités
- 0.0781 gardée · SEQ220902498 · Prix d'achat et de revente de l'énergie par les sociétés pétrolières, gazières et électriq
- 0.0692 gardée · SEQ210723907 · Menace d'une hausse significative du prix de l'électricité pour les usagères et les usager
- 0.0677 gardée · SEQ241001919 · Diagnostic électrique dans les parties communes
- 0.0668 gardée · SEQ220902497 · Abolition du mécanisme de formation du prix européen de l'électricité basé sur les énergie

Message pour Mistral : 12865 caractères

### Que fait l'éducation nationale contre le harcèlement scolaire ?

Meilleur score : 0.0548 ; gardées au-dessus du seuil : 5 sur 5

- 0.0548 gardée · SEQ211125493 · Plan visant à lutter contre le harcèlement scolaire et le cyber-harcèlement
- 0.0541 gardée · SEQ221103816 · Lutte contre le harcèlement scolaire
- 0.0516 gardée · SEQ210422391 · Lutte contre le harcèlement scolaire
- 0.0486 gardée · SEQ211024895 · Lutte contre le harcèlement scolaire
- 0.0485 gardée · SEQ181107882 · Lutte contre le harcèlement scolaire

Message pour Mistral : 13539 caractères

### Le frelon asiatique menace les apiculteurs

Meilleur score : 0.0660 ; gardées au-dessus du seuil : 5 sur 5

- 0.0660 gardée · SEQ260408589 · Soutenir les apiculteurs face au frelon asiatique
- 0.0534 gardée · SEQ181107784 · Lutte contre les frelons asiatiques
- 0.0523 gardée · SEQ251106830 · Stratégie de lutte contre les frelons asiatiques
- 0.0471 gardée · SEQ181007352 · Lutte contre les frelons asiatiques
- 0.0469 gardée · SEQ221103914 · Obligation de destruction d'un nid de frelons asiatiques

Message pour Mistral : 14237 caractères

### La sécurité des passages à niveau

Meilleur score : 0.0900 ; gardées au-dessus du seuil : 5 sur 5

- 0.0900 gardée · SEQ170901244 · Sécurité des passages à niveau
- 0.0616 gardée · SEQ241001210 · Responsabilité des maires au sujet des passages à niveau
- 0.0533 gardée · SEQ241001435 · Niveau de dépenses nécessaires des programmes budgétaires relevant du ministère chargé de 
- 0.0415 gardée · SEQ210221077 · Droit de passage
- 0.0406 gardée · SEQ241001889 · Sécurité des écoliers à proximité de l'école

Message pour Mistral : 12479 caractères

### La retraite des agriculteurs est-elle revalorisée ?

Meilleur score : 0.0659 ; gardées au-dessus du seuil : 5 sur 5

- 0.0659 gardée · SEQ210723651 · Revalorisation des retraites des conjoints d'agriculteurs
- 0.0597 gardée · SEQ250604963 · Conséquences du mode de calcul de la revalorisation des retraites pour les agriculteurs ay
- 0.0511 gardée · SEQ191213579 · Prise en compte de la pénibilité pour les agriculteurs dans la réforme des retraites
- 0.0511 gardée · SEQ220802114 · Revalorisation des retraites agricoles les plus faibles et retraite d'élu
- 0.0507 gardée · SEQ171202512 · Préjudice causé aux agriculteurs retraités

Message pour Mistral : 13753 caractères

### Quelle est la meilleure recette de tarte aux pommes ?

Meilleur score : 0.0347 ; gardées au-dessus du seuil : 0 sur 5

- 0.0347 écartée · SEQ250404045 · Modalités d'encaissement de la taxe d'aménagement pour garantir une meilleure perception d
- 0.0224 écartée · SEQ201018131 · Conditions de notification par les collectivités locales de titres de recettes
- 0.0220 écartée · SEQ220126247 · Délai de recours pour la contestation de titres de recettes
- 0.0217 écartée · SEQ190611128 · Modalités d'encaissement des recettes liées aux ventes de bois
- 0.0210 écartée · SEQ210220995 · Meilleure prise en compte des communes dans les contrats de relance et de transition écolo

### Comment configurer le wifi de ma box internet à la maison ?

Meilleur score : 0.0202 ; gardées au-dessus du seuil : 0 sur 5

- 0.0202 écartée · SEQ231109031 · Distance minimale entre une maison d'habitation et un silo d'herbage
- 0.0202 écartée · SEQ191012534 · Labellisation de la maison de services au public de Kédange-sur-Canner en maison France se
- 0.0200 écartée · SEQ171202586 · Construction d'une maison d'habitation pour un trufficulteur en zone agricole
- 0.0197 écartée · SEQ230205384 · Financement du raccordement au réseau électrique d'une maison isolée en cours de construct
- 0.0196 écartée · SEQ210220828 · Diffusion sur internet de la réunion du conseil municipal

### Qui a gagné la coupe du monde de football en 2018 ?

Meilleur score : 0.0286 ; gardées au-dessus du seuil : 0 sur 5

- 0.0286 écartée · SEQ180102934 · Prise en compte du monde rural dans le plan loup 2018-2023
- 0.0207 écartée · SEQ181107695 · Conséquences du décret n° 2018-767 du 31 août 2018
- 0.0205 écartée · SEQ190409985 · Régularisations a posteriori des constructions illégales
- 0.0202 écartée · SEQ210321523 · Application de la loi n° 2018-938 du 30 octobre 2018
- 0.0200 écartée · SEQ190711732 · Application de l'article 44 de la loi n° 2018-938 du 30 octobre 2018

### Quel temps fera-t-il demain à Lille ?

Meilleur score : 0.0216 ; gardées au-dessus du seuil : 0 sur 5

- 0.0216 écartée · SEQ180304137 · Compte épargne temps
- 0.0207 écartée · SEQ221103723 · Accession au bouclier tarifaire aux petites communes et calcul du temps des moins de dix s
- 0.0199 écartée · SEQ180304144 · Cité administrative de Lille
- 0.0195 écartée · SEQ230406363 · Calcul de la retraite des agents de la fonction publique hospitalière travaillant à temps 
- 0.0194 écartée · SEQ181107811 · Fonctionnaire territorial en congé de maladie ordinaire depuis plus d‘une année et compte

**Le bilan.**

- Les quatre questions hors sujet sont toutes écartées : leur meilleur score
  va de 0,020 à 0,035, sous le seuil de 0,04.
- Pour les huit questions du domaine, le meilleur score va de 0,049 à 0,090.
  L'écart avec les questions hors sujet est faible : 0,014 entre la plus
  basse du domaine et la plus haute hors sujet. Le seuil est fragile, et
  devra être revu sur plus de questions.
- La première source parle bien du sujet pour sept questions sur huit.
- Les cinq sources parlent du sujet pour trois questions (le harcèlement
  scolaire, le frelon asiatique, la retraite des agriculteurs). Pour trois
  autres, une ou deux sources s'en écartent : l'intérim médical pour les
  déserts médicaux, un diagnostic électrique dans les parties communes pour le
  prix de l'électricité, des retards de paiement des aides pour la sécheresse.
- « La sécurité des passages à niveau » a deux bonnes sources, puis trois qui
  partagent seulement « niveau », « passage » ou « sécurité ».
- « Fermeture des maternités en zone rurale » est un échec : les cinq sources
  parlent de fermetures de classes en zone rurale. Il y a pourtant 43
  questions répondues dont le titre parle de maternité
  (`SELECT count(*) FROM question q JOIN reponse USING (reference) WHERE q.titre ILIKE '%maternit%'`
  rend 43). La recherche compte
  les mots partagés sans savoir qu'un mot rare (« maternité ») pèse plus que
  des mots courants (« zone », « rural »).
- Le message envoyé à Mistral fait de 12 479 à 14 469 caractères, soit de
  l'ordre de 4 000 jetons.

## 6. La durée de la recherche, avec et sans l'index

Commande : le même script, avec l'argument `durees`, lance
`EXPLAIN (ANALYZE)` sur la requête pour chacune des douze questions, et lit
la durée d'exécution et si l'index `question_recherche_idx` a servi. Deux
passages de suite à chaque fois ; le tableau donne le second.

```
$ .venv/bin/python mesurer_recherche.py durees     (deux fois, avec l'index)
$ psql -d parlia -c "DROP INDEX question_recherche_idx"
$ .venv/bin/python mesurer_recherche.py durees     (deux fois, sans l'index)
$ psql -d parlia < bloc1_donnees/schema.sql        (l'index est recréé)
$ psql -d parlia -c "ANALYZE question"
```

Médiane du premier passage : 198,0 ms avec l'index, 140,0 ms sans. Le
premier passage avec l'index a un maximum de 643,4 ms, pour la première
question lancée : la base n'avait pas encore les pages en mémoire.

| Question | Avec l'index | Sans l'index |
|---|---:|---:|
| Quelles aides pour les agriculteurs touchés par la sécheresse ? | 185,8 ms | 180,0 ms |
| Fermeture des maternités en zone rurale | 98,7 ms | 92,4 ms |
| Comment lutter contre les déserts médicaux ? | 172,1 ms | 162,7 ms |
| Le prix de l'électricité pour les communes | 215,6 ms | 163,1 ms |
| Que fait l'éducation nationale contre le harcèlement scolaire ? | 166,7 ms | 131,1 ms |
| Le frelon asiatique menace les apiculteurs | 183,3 ms | 172,4 ms |
| La sécurité des passages à niveau | 121,7 ms | 105,8 ms |
| La retraite des agriculteurs est-elle revalorisée ? | 25,8 ms (index utilisé) | 87,4 ms |
| Quelle est la meilleure recette de tarte aux pommes ? | 124,6 ms | 112,4 ms |
| Comment configurer le wifi de ma box internet à la maison ? | 25,7 ms (index utilisé) | 89,1 ms |
| Qui a gagné la coupe du monde de football en 2018 ? | 158,3 ms | 137,0 ms |
| Quel temps fera-t-il demain à Lille ? | 128,4 ms | 116,2 ms |
| **Médiane** | **158,3 ms** | **131,1 ms** |

L'index ne sert que pour deux questions sur douze. La raison : la
configuration `french` ramène « les » à « le » et le garde, comme « quel » et
« comment ». Ces mots sont dans presque toutes les questions :

```
$ psql -d parlia -c "SELECT word, ndoc FROM ts_stat('SELECT recherche FROM question')
    ORDER BY ndoc DESC LIMIT 2"
 ministr | 46620
 le      | 45294
```
 Une recherche en « ou » qui contient l'un d'eux trouve
presque toute la table, et PostgreSQL choisit alors de la lire en entier. Il a
raison : avec l'index, la durée est la même. Quand la question n'a que des
mots plus rares, l'index divise la durée par trois ou quatre (26 ms au lieu de
87 à 89 ms). Dans tous les cas, la recherche prend moins d'un quart de
seconde, à côté des quelques secondes de la réponse de Mistral.

## 7. La commande, sans appel à Mistral

```
$ env -u MISTRAL_API_KEY uv run python -m bloc2_service_ia.repondre "Quelle est la meilleure recette de tarte aux pommes ?"
2026-12-10 16:00:18,979 INFO repondre 0 question(s) proche(s) trouvée(s)
Je ne sais pas : aucune question écrite du Sénat ayant reçu une réponse n'est assez proche de la vôtre.
code de sortie : 0

$ env -u MISTRAL_API_KEY uv run python -m bloc2_service_ia.repondre "Quel temps fera-t-il demain à Lille ?"
2026-12-10 16:00:19,450 INFO repondre 0 question(s) proche(s) trouvée(s)
Je ne sais pas : aucune question écrite du Sénat ayant reçu une réponse n'est assez proche de la vôtre.
code de sortie : 0

$ env -u MISTRAL_API_KEY uv run python -m bloc2_service_ia.repondre "Le frelon asiatique menace les apiculteurs"
2026-12-10 16:00:19,928 INFO repondre 5 question(s) proche(s) trouvée(s)
2026-12-10 16:00:19,932 ERROR repondre La variable MISTRAL_API_KEY est vide : voir docs/service-ia.md
code de sortie : 1

$ env -u MISTRAL_API_KEY uv run python -m bloc2_service_ia.repondre
2026-12-10 16:00:20,218 ERROR repondre Il manque la question : python -m bloc2_service_ia.repondre "ma question"
code de sortie : 1
```

Pour une question hors sujet, la commande répond qu'elle ne sait pas sans
chercher la clé : Mistral n'est pas appelé. Pour une question du domaine, elle
trouve cinq sources, puis s'arrête faute de clé, avant tout envoi.

## 8. Ce qui reste à faire

- L'appel réel à Mistral, sur quelques questions de la partie 5, pour lire la
  réponse et vérifier qu'elle cite bien ses références.
- Revoir le seuil sur plus de questions, hors sujet et dans le domaine.
