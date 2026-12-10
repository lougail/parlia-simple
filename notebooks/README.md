# Les notebooks

Un notebook est un cahier où le code et ses résultats se lisent ensemble.

Ce dossier en contient deux. Ils ont été exécutés sur les vraies données, et
leurs sorties sont gardées dans le fichier : on peut les lire sur GitHub sans
rien lancer.

| Notebook | La question | Durée |
|---|---|---|
| `01-explorer-les-donnees.ipynb` | Sur quelles questions le modèle apprend-il ? Les trois sources, volumes par année et par nature, part des questions avec réponse, exemples par périmètre, longueur des titres et des textes, formule d'ouverture, valeurs vides, ministères non rattachés, questions transmises et pourquoi | quelques secondes |
| `02-entrainer-et-comparer.ipynb` | Quel modèle choisir, et comment le mesurer ? Tirage au hasard contre douze derniers mois, référence naïve, marge d'erreur, trois algorithmes, équilibrage des classes, titre seul contre titre et texte, année de départ, confusions, mots qui pèsent, le modèle face au choix du sénateur | environ sept minutes |

**Comment ils se lisent.** Avant chaque cellule de code, une cellule de texte
dit ce qu'on cherche. Après chaque résultat, une autre dit ce qu'on voit et ce
qu'on en conclut.

**Ce qu'ils ne font pas.** Le code qui tourne chaque jour reste dans les
fichiers Python (`bloc1_donnees/`, `bloc2_modele/`). Les notebooks l'importent
et le mesurent, ils ne le remplacent pas.

**Ce qu'ils n'affichent pas.** Aucun texte brut de question ni aucun nom de
personne : le texte d'une question commence par le nom de son auteur.

## Lancer les notebooks

**Ce qu'il faut avant.**

- La base de ParlIA, remplie par les trois collectes (README principal,
  « Installer, collecter, entraîner »).
- Une copie de la base du Sénat, restaurée à la main : la commande de mise à
  jour efface la sienne à la fin. Les commandes sont dans
  `docs/collecte-et-nettoyage.md`, étape 4, avec l'effacement à faire après les
  notebooks (procédure de tri n° 4).

**Les deux variables lues dans le fichier `.env`.**

- `DATABASE_URL`, la base de ParlIA (les deux notebooks) ;
- `SENAT_SOURCE_URL`, la copie de la base du Sénat : le notebook 01 pour la
  transmission des questions (section 11), le notebook 02 pour les questions
  de 2012 à 2016 (section 11). Les deux la lisent en lecture seule.

**Les commandes.** Elles se lancent depuis la racine du dépôt, là où se trouve
`.env` :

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

**Pour les ouvrir dans le navigateur** et les exécuter cellule par cellule,
JupyterLab s'ajoute le temps de la commande. Il n'entre pas dans les
dépendances du projet.

```bash
uv run --env-file .env --with jupyterlab jupyter lab notebooks/
```

**Ce qui peut varier.** Les chiffres peuvent bouger un peu d'une exécution à
l'autre si la base a été collectée à nouveau entre-temps. Les durées
d'entraînement dépendent de l'ordinateur.
