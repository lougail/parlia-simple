# La chaîne du modèle sur la base complète, le 26 décembre 2026

Jusqu'ici, la chaîne entraînait un petit modèle, sur le fichier d'un an et avec
le titre seul. Ce n'était pas celui de l'application. Elle entraîne maintenant
le vrai modèle, sur la base complète du Sénat. Cet essai vérifie qu'une machine
de GitHub en est capable, et que la chaîne refuse un modèle trop faible.

## 1. Un lancement normal : le modèle est accepté

Lancement 51959388484, sur la branche du changement :
<https://github.com/lougail/parlia-simple/actions/runs/51959388484>

```text
Archive téléchargée : 285 Mo
Dump extrait : 999 Mo
Terminé : 47884 questions de la base du Sénat rangées dans ParlIA
32442 exemples, 24 périmètres, dont 24 avec au moins 10 exemples
Données valides : les quatre contrôles sont passés
Scores : {'exemples_appris': 25953, 'exemples_test': 6489, 'perimetres': 24,
  'exactitude': 0.739, 'exactitude_top_3': 0.944, 'f1_macro': 0.701,
  'confiance_moyenne': 0.444, 'entraine_le': '2026-12-26'}
Modèle accepté, bon ministère dans les trois : 0.944 (seuil : 0.9)
```

Les huit étapes sont vertes, en 7 minutes 46. Un premier essai, le même jour
(lancement 51958203152), avait pris 7 minutes 29 et donné les mêmes scores.

## 2. Le même modèle que sur le poste

| | Sur le poste, le 9 décembre | Sur GitHub, le 26 décembre |
|---|---:|---:|
| Exemples | 32 285 | 32 442 |
| Premier périmètre juste | 0,734 | 0,739 |
| Bon périmètre dans les trois | 0,946 | 0,944 |

Les 157 exemples de plus sont les réponses arrivées entre les deux dates. L'écart
entre les deux modèles est trop petit pour dire que l'un est meilleur. Celui de
la chaîne n'a donc pas été mis en service.

## 3. Un refus, à dessein

La même chaîne, avec un seuil impossible à atteindre :

```bash
gh workflow run modele.yml -f seuil=0.99
```

Lancement 51959407443 :
<https://github.com/lougail/parlia-simple/actions/runs/51959407443>

```text
Modèle refusé, bon ministère dans les trois : 0.944 (seuil : 0.99)
```

L'étape 7 est rouge, l'étape 8 n'a pas tourné : aucun modèle n'a été gardé.
