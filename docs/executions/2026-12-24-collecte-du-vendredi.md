# Essai du 24 décembre 2026 · La collecte automatique du vendredi

La collecte était programmée dans la première version du projet. Cette
programmation s'est perdue quand j'ai réécrit le code : le README proposait
des lignes `cron`, mais rien n'était installé pour cette version, et ma base n'avait plus bougé
depuis le 9 décembre. Une seule commande, `planification/collecte.sh`, la
remplace, et le planificateur du Mac la lance chaque vendredi.

L'essai se fait sur une base jetable (PostgreSQL 18, dans un conteneur à
part), avec les vraies données du Sénat. Deux différences avec le vrai
usage : la programmation d'essai n'a pas de jour, je la déclenche avec
`launchctl kickstart`, et les réglages viennent d'elle et non du fichier
`.env`.

## 1. Sur une base vide

`launchd` lance le script, qui démarre la base puis lit les sources (lignes
de Docker et lots de questions coupés) :

```
=== Collecte du 24/12/2026 à 12:53
2026-12-24 12:53:29,475 INFO mettre_a_jour_base_senat Téléchargement de https://data.senat.fr/data/questions/questions.zip
2026-12-24 12:55:00,427 INFO mettre_a_jour_base_senat Archive téléchargée : 285 Mo
2026-12-24 12:55:01,781 INFO mettre_a_jour_base_senat Dump extrait : 999 Mo
2026-12-24 12:55:18,134 INFO mettre_a_jour_base_senat Dump restauré (2 erreur(s) de psql, 2 attendues sur le rôle postgres)
2026-12-24 12:55:18,186 INFO mettre_a_jour_base_senat 295128 questions dans la base du Sénat
2026-12-24 12:55:44,372 INFO mettre_a_jour_base_senat Base senat_source_essai effacée
2026-12-24 12:55:44,374 INFO mettre_a_jour_base_senat Fichiers téléchargés effacés
2026-12-24 12:55:44,374 INFO mettre_a_jour_base_senat Terminé : 47781 questions de la base du Sénat rangées dans ParlIA
2026-12-24 12:55:45,138 INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-24 12:55:45,646 INFO collecte 4789 questions après nettoyage
2026-12-24 12:55:47,200 INFO collecte 4789 questions rangées dans la base
=== Collecte réussie
```

| Nature | Questions | Avec leur texte | Avec l'adresse de la page | La plus récente |
|---|---:|---:|---:|---|
| Questions écrites | 47 781 | 47 781 | 3 689 | 17 décembre 2026 |
| Questions orales sans débat | 598 | 0 | 598 | 17 décembre 2026 |
| Questions d'actualité | 502 | 0 | 502 | 17 décembre 2026 |

Il y a 32 438 réponses, et les 195 noms de ministères ont tous un périmètre.
La copie de la base du Sénat et les fichiers téléchargés sont effacés.

## 2. Une deuxième fois, sur la base remplie

Mêmes nombres : 47 781, 598 et 502 questions, 32 438 réponses. Relancer la
collecte ne crée donc aucun doublon.

## 3. Avec le tri de l'historique

J'ai ensuite ajouté une dernière étape au script, le tri de l'historique de
plus de 12 mois (`docs/rgpd.md`, procédure 1). Troisième passage :

```
=== Collecte du 24/12/2026 à 12:59
2026-12-24 12:59:08,363 INFO mettre_a_jour_base_senat Téléchargement de https://data.senat.fr/data/questions/questions.zip
2026-12-24 13:01:10,966 INFO mettre_a_jour_base_senat Archive téléchargée : 285 Mo
2026-12-24 13:01:12,453 INFO mettre_a_jour_base_senat Dump extrait : 999 Mo
2026-12-24 13:01:30,587 INFO mettre_a_jour_base_senat Dump restauré (2 erreur(s) de psql, 2 attendues sur le rôle postgres)
2026-12-24 13:01:30,630 INFO mettre_a_jour_base_senat 295128 questions dans la base du Sénat
2026-12-24 13:02:05,735 INFO mettre_a_jour_base_senat Base senat_source_essai effacée
2026-12-24 13:02:05,735 INFO mettre_a_jour_base_senat Fichiers téléchargés effacés
2026-12-24 13:02:05,735 INFO mettre_a_jour_base_senat Terminé : 47781 questions de la base du Sénat rangées dans ParlIA
2026-12-24 13:02:06,749 INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-24 13:02:07,776 INFO collecte 4789 questions après nettoyage
2026-12-24 13:02:09,547 INFO collecte 4789 questions rangées dans la base
2026-12-24 13:02:09,735 INFO tri_des_donnees Tri de l'historique : 0 prédiction(s) effacée(s)
=== Collecte réussie
```

La base d'essai n'a pas d'historique, donc rien n'est effacé. L'effacement
lui-même est vérifié sur une vraie base par `tests/test_base.py`.

## 4. Quand une étape échoue

`tests/test_planification.py` lance le vrai script avec de faux programmes à
la place de `docker` et de `uv`. Si une étape échoue, les suivantes ne
partent pas, la notification est demandée et le script sort avec le code 1.

## 5. Le premier passage sur la vraie base, le vendredi 25 décembre

La collecte est installée sur mon poste, comme le dit le README (« Tenir les
données à jour »). Je déclenche le premier passage à la main, avec
`launchctl kickstart gui/$(id -u)/parlia.collecte`. Il dure moins de deux
minutes. Voici `journaux/collecte.log`, coupé comme plus haut :

```
=== Collecte du 25/12/2026 à 08:40
2026-12-25 08:40:21,197 INFO mettre_a_jour_base_senat Téléchargement de https://data.senat.fr/data/questions/questions.zip
2026-12-25 08:41:12,572 INFO mettre_a_jour_base_senat Archive téléchargée : 285 Mo
2026-12-25 08:41:13,852 INFO mettre_a_jour_base_senat Dump extrait : 999 Mo
2026-12-25 08:41:30,133 INFO mettre_a_jour_base_senat Dump restauré (2 erreur(s) de psql, 2 attendues sur le rôle postgres)
2026-12-25 08:41:30,184 INFO mettre_a_jour_base_senat 295249 questions dans la base du Sénat
2026-12-25 08:41:59,126 INFO mettre_a_jour_base_senat Base senat_source effacée
2026-12-25 08:41:59,127 INFO mettre_a_jour_base_senat Fichiers téléchargés effacés
2026-12-25 08:41:59,127 INFO mettre_a_jour_base_senat Terminé : 47884 questions de la base du Sénat rangées dans ParlIA
2026-12-25 08:41:59,958 INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-25 08:42:00,351 INFO collecte 4828 questions après nettoyage
2026-12-25 08:42:01,996 INFO collecte 4828 questions rangées dans la base
2026-12-25 08:42:02,146 INFO tri_des_donnees Tri de l'historique : 0 prédiction(s) effacée(s)
=== Collecte réussie
```

| Dans ma base | Avant | Après |
|---|---:|---:|
| Questions écrites | 47 555 | 47 884 |
| Questions orales sans débat | 591 | 628 |
| Questions d'actualité | 507 | 534 |
| Réponses | 32 285 | 32 442 |

Les 195 noms de ministères ont tous un périmètre. `launchctl print` répond
`runs = 1` et `last exit code = 0`.

Il manque alors le vecteur des 157 nouvelles réponses : la collecte ne le
calcule pas, car ce calcul appelle un service payant. La page « Interroger
les réponses » ne les trouve qu'après la commande `calculer_les_embeddings`.
