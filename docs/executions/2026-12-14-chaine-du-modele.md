# Sorties du 14 et du 15 décembre 2026 · La chaîne du modèle, à la main puis par le calendrier

Ce que cette page montre : la chaîne du modèle se lance à la main, sur `main`,
et ses huit étapes passent ; elle passe de peu ; son calendrier du lundi
l'a lancée pour la première fois dans la nuit du 14 au 15 décembre, avec
près de 19 heures de retard. La chaîne est décrite dans
`docs/chaine-du-modele.md`, et ses premiers lancements dans
`docs/executions/2026-12-08-chaine-du-modele.md`.

Les sorties viennent de GitHub Actions, lues avec l'outil `gh`. Je n'ai gardé
que les lignes utiles, sans l'horodatage de GitHub. Le dépôt est public depuis
le 15 décembre 2026 : ces lancements se voient dans son onglet « Actions ».

## 1. Le lancement à la main

La commande, depuis mon poste :

```bash
gh workflow run modele.yml --ref main
```

Elle crée le lancement 49293096959, sur le commit `eb62459` de `main`. Il
dure 46 secondes, et ses huit étapes passent
(`gh run view 49293096959 --json jobs`) :

```text
1. Installer les dépendances, versions verrouillées : success
2. Créer les tables : success
3. Collecter le fichier CSV du Sénat : success
4. Contrôler les données : success
5. Entraîner le modèle : success
6. Afficher les scores dans le résumé de la chaîne : success
7. Valider le modèle contre le seuil : success
8. Garder le modèle et ses scores : success
```

Les lignes du journal (`gh run view 49293096959 --log`) :

```text
INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
INFO collecte 4756 questions après nettoyage
INFO collecte 4756 questions rangées dans la base
INFO verifier_les_donnees 1675 exemples, 24 périmètres, dont 21 avec au moins 10 exemples
INFO verifier_les_donnees Données valides : les quatre contrôles sont passés
INFO entrainer 1663 exemples, 21 périmètres
INFO entrainer Scores : {'exemples_appris': 1330, 'exemples_test': 333, 'perimetres': 21, 'exactitude': 0.441, 'exactitude_top_3': 0.664, 'f1_macro': 0.375, 'confiance_moyenne': 0.149}
INFO valider_le_modele Modèle accepté, bon ministère dans les trois : 0.664 (seuil : 0.65)
```

Ce que j'y lis :

- La chaîne apprend sur le fichier d'un an du Sénat, pas sur la base complète.
  Ses scores sont donc ceux d'un petit modèle : ils ne sont pas ceux du modèle
  servi, qui sont dans le README.
- Elle passe de peu. Le contrôle des données demande 20 périmètres avec au
  moins 10 exemples : il y en a 21. La validation demande 0,65 : le modèle
  fait 0,664. Le 8 décembre, le même fichier donnait 1 983 exemples
  (`docs/executions/2026-12-08-chaine-du-modele.md`). Avec un peu moins de
  questions répondues dans l'année, un prochain lancement peut être refusé.
- Ce lancement a tourné en Python 3.14.4, comme les tests de `main` ce
  jour-là (`docs/executions/2026-12-14-chaine-github.md`, partie 1).

## 2. Tous les lancements de la chaîne

La commande, lancée le 15 décembre :

```bash
gh run list --workflow modele.yml --limit 30 --json databaseId,createdAt,event,headBranch,conclusion
```

| Lancement | Date (UTC) | Déclencheur | Branche | Résultat |
|---|---|---|---|---|
| 49432702036 | 2026-12-15 00:49 | calendrier | main | réussi |
| 49293096959 | 2026-12-14 13:06 | à la main | main | réussi |
| 48541672528 | 2026-12-10 12:03 | envoi de code | main | réussi |
| 48535499862 | 2026-12-10 11:27 | envoi de code | docs-accordees-au-code | réussi |
| 48512121039 | 2026-12-10 09:12 | envoi de code | main | réussi |
| 48500418949 | 2026-12-10 07:59 | envoi de code | relecture-lisible-3 | réussi |
| 48500075578 | 2026-12-10 07:56 | envoi de code | commentaires-lisibles | réussi |
| 48316815941 | 2026-12-09 13:50 | envoi de code | main | réussi |
| 48315724606 | 2026-12-09 13:44 | envoi de code | base-a-jour-et-corrections | réussi |
| 48310978715 | 2026-12-09 13:19 | envoi de code | base-a-jour-et-corrections | réussi |
| 48285693354 | 2026-12-09 10:53 | envoi de code | main | réussi |
| 48285127723 | 2026-12-09 10:49 | envoi de code | perimetre-partout | réussi |
| 48032827727 | 2026-12-08 09:46 | envoi de code | main | réussi |
| 48032783249 | 2026-12-08 09:46 | envoi de code | main | réussi |
| 48029459415 | 2026-12-08 09:26 | envoi de code | journaux-et-remaniement | réussi |
| 48026528934 | 2026-12-08 09:09 | envoi de code | chaine-du-modele | réussi |
| 48025653190 | 2026-12-08 09:04 | envoi de code | essai-chaine-rouge | refusé, à dessein |
| 48025592902 | 2026-12-08 09:04 | envoi de code | chaine-du-modele | réussi |

Dix-huit lancements : seize sur un envoi de code, du 8 au 10 décembre, un à
la main, et un par le calendrier.

## 3. Le lancement par le calendrier

La chaîne est programmée chaque lundi à 6 h (UTC). Le lundi 14 décembre, rien
n'est parti à cette heure. Le lancement 49432702036 est parti le 15 décembre
à 0 h 49 (UTC), soit 18 heures 49 après l'heure prévue. GitHub l'attribue
bien au calendrier (`gh run view 49432702036 --json event` répond
`schedule`). GitHub prévient que ses lancements programmés peuvent partir en
retard quand ses machines sont très demandées.

Il tourne sur le commit `eb62459` de `main`, dure 42 secondes, et ses huit
étapes passent. Les lignes du journal (`gh run view 49432702036 --log`) :

```text
INFO collecte 4756 questions après nettoyage
INFO collecte 4756 questions rangées dans la base
INFO verifier_les_donnees 1675 exemples, 24 périmètres, dont 21 avec au moins 10 exemples
INFO verifier_les_donnees Données valides : les quatre contrôles sont passés
INFO entrainer 1663 exemples, 21 périmètres
INFO valider_le_modele Modèle accepté, bon ministère dans les trois : 0.664 (seuil : 0.65)
```

Ce sont les mêmes nombres que le lancement à la main de la veille : le
fichier du Sénat n'avait pas changé entre les deux.

## Ce qui n'est pas montré ici

- Un seul lancement par le calendrier, et en retard. L'heure écrite dans le
  fichier de la chaîne est une heure au plus tôt, pas une heure garantie.
- Le modèle produit par ce lancement n'est pas mis en service : il reste
  30 jours sur GitHub.
