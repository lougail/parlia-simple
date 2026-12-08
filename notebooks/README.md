# Les notebooks

Deux notebooks, exécutés sur les vraies données, avec leurs sorties gardées :
on peut les lire sur GitHub sans rien lancer.

| Notebook | La question | Durée |
|---|---|---|
| `01-explorer-les-donnees.ipynb` | Sur quelles questions le modèle apprend-il ? Les trois sources, volumes par année et par nature, part des questions avec réponse, exemples par portefeuille, longueur des titres et des textes, formule d'ouverture, valeurs vides, ministères non rattachés, questions transmises | quelques secondes |
| `02-entrainer-et-comparer.ipynb` | Quel modèle choisir, et comment le mesurer ? Tirage au hasard contre douze derniers mois, référence naïve, marge d'erreur, trois algorithmes, équilibrage des classes, titre seul contre titre et texte, année de départ, confusions, mots qui pèsent | environ sept minutes |

Avant chaque cellule de code, une cellule de texte dit ce qu'on cherche. Après
chaque résultat, une autre dit ce qu'on voit et ce qu'on en conclut.

Le code qui tourne chaque jour reste dans les fichiers Python
(`bloc1_donnees/`, `bloc2_modele/`) : les notebooks l'importent et le mesurent,
ils ne le remplacent pas. Aucun texte brut de question ni aucun nom de personne
n'est affiché : le texte commence par le nom de son auteur.

## Lancer les notebooks

Il faut la base de ParlIA remplie par les trois collectes, et la base du Sénat
restaurée (README principal, « Installer, collecter, entraîner »). Les
notebooks lisent deux variables du fichier `.env` :

- `DATABASE_URL`, la base de ParlIA (les deux notebooks) ;
- `SENAT_SOURCE_URL`, la base du Sénat (le notebook 02 seulement, pour les
  questions de 2012 à 2016).

Les commandes se lancent depuis la racine du dépôt, là où se trouve `.env` :

1. installer les outils des notebooks (le groupe `dev` de `pyproject.toml`) ;
2. exécuter le notebook 01 de bout en bout, et garder ses sorties dans le fichier ;
3. exécuter le notebook 02 de la même façon.

```bash
uv sync
```

```bash
uv run --env-file .env jupyter nbconvert --to notebook --execute --inplace notebooks/01-explorer-les-donnees.ipynb
```

```bash
uv run --env-file .env jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 notebooks/02-entrainer-et-comparer.ipynb
```

Pour les ouvrir et les exécuter cellule par cellule dans le navigateur,
JupyterLab s'ajoute le temps de la commande, sans entrer dans les dépendances
du projet :

```bash
uv run --env-file .env --with jupyterlab jupyter lab notebooks/
```

Les chiffres peuvent bouger un peu d'une exécution à l'autre si la base a été
recollectée entre-temps, et les durées d'entraînement dépendent de
l'ordinateur.
