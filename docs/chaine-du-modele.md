# La chaîne du modèle

La chaîne du modèle refait tout le chemin du modèle sur une machine neuve de
GitHub : elle collecte les données, les contrôle, entraîne le modèle, le valide
contre un seuil fixé à l'avance, puis garde le modèle et ses scores. Si une
étape échoue, les suivantes ne tournent pas : un modèle n'est gardé que si les
données et les scores sont bons.

- Le fichier de la chaîne : `.github/workflows/modele.yml`.
- Le contrôle des données : `bloc2_modele/verifier_les_donnees.py`.
- La validation du modèle : `bloc2_modele/valider_le_modele.py`.
- Leurs tests : `tests/test_chaine_du_modele.py`.

## L'outil : GitHub Actions

La chaîne tourne sur GitHub Actions, comme l'intégration continue
(`.github/workflows/ci.yml`). Pourquoi : le code est déjà sur GitHub, il n'y a
rien à installer (les minutes gratuites de GitHub suffisent : un lancement prend environ une minute), et chaque lancement garde
son journal, étape par étape, dans l'onglet « Actions » du dépôt.

## Les déclencheurs

| Déclencheur | Quand | Pourquoi |
|---|---|---|
| `workflow_dispatch` | À la main, depuis l'onglet « Actions » ou avec `gh workflow run modele.yml` | Réentraîner quand on le décide, ou essayer un refus avec un seuil forcé |
| `schedule` | Chaque lundi à 6 h (UTC), `cron: "0 6 * * 1"` | Le fichier du Sénat change chaque jour : la chaîne vérifie chaque semaine que tout le chemin marche sur le fichier du moment. Elle ne remplace pas le vrai modèle, réentraîné sur le poste après chaque base complète (README, « Tenir les données à jour ») |
| `push` | Quand un envoi touche `bloc2_modele/**`, `bloc1_donnees/perimetres.csv` ou le fichier de la chaîne | Un changement du modèle ou du rattachement des ministères doit être vérifié tout de suite |

GitHub ne propose le lancement à la main et le lancement du lundi qu'une fois
le fichier de la chaîne dans la branche `main`. Le déclencheur `push`, lui,
marche sur toutes les branches.

## Les étapes

Chaque étape est une ligne du fichier, avec son nom numéroté : on la retrouve
telle quelle dans le journal de GitHub.

| N° | Étape | Commande | Elle échoue si |
|---:|---|---|---|
| — | Service PostgreSQL | une base `postgres:18-alpine` jetable, le temps de la chaîne | la base ne démarre pas |
| 1 | Installer les dépendances | `uv sync --frozen` | `uv.lock` manque, ou une dépendance ne s'installe pas |
| 2 | Créer les tables | `psql "$DATABASE_URL" -f bloc1_donnees/schema.sql` | le schéma a une erreur |
| 3 | Collecter le fichier CSV du Sénat | `uv run python -m bloc1_donnees.collecte` | data.gouv.fr ou le Sénat ne répondent pas |
| 4 | Contrôler les données | `uv run python -m bloc2_modele.verifier_les_donnees` | un des quatre contrôles échoue (ci-dessous) |
| 5 | Entraîner le modèle | `uv run python -m bloc2_modele.entrainer` | il n'y a aucun exemple |
| 6 | Afficher les scores | écrit `modele/scores.json` dans le résumé du lancement | — |
| 7 | Valider le modèle | `uv run python -m bloc2_modele.valider_le_modele` | le score est sous le seuil |
| 8 | Garder le modèle et ses scores | `actions/upload-artifact` : `modele.joblib` et `scores.json`, gardés 30 jours | — |

### Les données de la chaîne

La chaîne collecte le fichier CSV public du Sénat : un an de questions, avec
leur titre seulement. La base complète du Sénat (un dump de 285 Mo à
télécharger, près d'1 Go une fois décompressé, à restaurer : une dizaine de
minutes le 9 décembre 2026) est trop lourde pour une machine qui repart de zéro
à chaque lancement. Le modèle complet, sur le titre et le texte depuis 2017,
s'entraîne sur le poste (README, « Lancer le projet »). La chaîne vérifie donc
que tout le chemin marche et que le modèle reste au-dessus du seuil ; elle ne
remplace pas le modèle complet.

Le modèle complet se refait sur le poste à deux moments : juste après chaque
mise à jour de la base complète du Sénat (une fois par mois, et avant une
démonstration), et quand une alerte de la surveillance sonne (`ConfianceDuModeleBasse`,
ou `MinistereSansPerimetre` une fois le nouveau nom rangé dans
`perimetres.csv`). Les commandes :

```bash
uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat
```

```bash
uv run --env-file .env python -m bloc1_donnees.collecte
```

```bash
uv run --env-file .env python -m bloc2_modele.entrainer
```

```bash
docker compose restart api-modele
```

### Le contrôle des données (étape 4)

Quatre contrôles, avec leur seuil et son origine, écrits dans
`verifier_les_donnees.py` :

| Contrôle | Seuil | Origine |
|---|---|---|
| Assez d'exemples (questions écrites avec une réponse rattachée) | 1 000 au moins | Le fichier d'un an en donne environ 2 000 (1 983 le 8 décembre 2026), la base complète 32 285 (9 décembre 2026) |
| Aucun titre vide | 0 | Une question sans titre n'a rien à apprendre au modèle |
| Chaque ministère a un périmètre | 0 ministère sans | Un nom absent de `perimetres.csv` fait disparaître ses questions de l'entraînement |
| Assez de périmètres ont au moins 10 exemples | 20 au moins | Le fichier d'un an en donne 22 sur 24, la base complète 24 |

Chaque problème est écrit dans le journal, par exemple
`Données refusées : le ministère « … » n'a pas de périmètre (perimetres.csv)`,
puis le script s'arrête avec le code 1.

### La validation du modèle (étape 7)

Le score suivi est la part des questions où le bon ministère est dans les
trois propositions (`exactitude_top_3`), ce que voit l'utilisateur. Le seuil,
`SEUIL_TOP_3 = 0.65`, est écrit dans `valider_le_modele.py` avant tout
entraînement : on ne le choisit pas après avoir vu le score. Son origine : le
premier modèle publié (7 décembre 2026, titre seul, un an, questions orales
comprises) faisait 0,653. C'est le plancher, arrondi à 0,65 : un nouveau modèle
qui fait moins bien que le premier est refusé. Depuis, l'entraînement ne garde
que les questions écrites ; le 8 décembre, la chaîne mesure 0,74 sur le fichier
d'un an, et le modèle complet 0,937 sur le poste.

Sous le seuil, le script écrit `Modèle refusé` et s'arrête avec le code 1 :
l'étape 8 ne tourne pas, le modèle n'est pas gardé.

## Installer et configurer

Il n'y a rien à installer : GitHub lit le fichier `.github/workflows/modele.yml`
dès qu'il est dans le dépôt.

- **Les secrets** : aucun. La base de la chaîne est jetable, son mot de passe
  (`parlia`) n’existe que le temps du lancement, et les données sont publiques.
- **Les droits** : `permissions: contents: read`. La chaîne lit le dépôt et
  n'écrit que ses artefacts.
- **Changer le jour du lancement** : la ligne `cron` (minute, heure, jour du
  mois, mois, jour de la semaine, en heure UTC).
- **Changer un seuil** : la constante dans le script, avec son origine en
  commentaire, dans une pull request.
- **Lancer la même chose sur son poste**, avec une base PostgreSQL et
  `DATABASE_URL` (README) :

  ```bash
  uv run --env-file .env python -m bloc1_donnees.collecte
  ```

  ```bash
  uv run --env-file .env python -m bloc2_modele.verifier_les_donnees
  ```

  ```bash
  uv run --env-file .env python -m bloc2_modele.entrainer
  ```

  ```bash
  uv run python -m bloc2_modele.valider_le_modele
  ```

## L'essayer

1. **Un lancement normal** : onglet « Actions », « Chaîne du modèle »,
   « Run workflow », sans rien remplir. Ou en ligne de commande :

   ```bash
   gh workflow run modele.yml
   ```

   Les huit étapes passent au vert ; le résumé affiche les scores ; l'artefact
   `modele` se télécharge en bas de la page du lancement, ou avec :

   ```bash
   gh run download --name modele
   ```

2. **Un refus, à dessein** : lancer la chaîne avec un seuil impossible. La
   variable `SEUIL_FORCE` remplace alors le seuil du code, seulement s'il est
   plus haut : on ne peut pas faire passer un modèle sous 0,65.

   ```bash
   gh workflow run modele.yml -f seuil=0.99
   ```

   L'étape 7 passe au rouge avec `Modèle refusé`, et l'étape 8 ne tourne pas.

3. **Les tests des deux gardes**, sans réseau ni base :

   ```bash
   uv run pytest tests/test_chaine_du_modele.py
   ```

Les traces d'un lancement vert et d'un lancement rouge à dessein sont dans
`docs/executions/2026-12-08-chaine-du-modele.md`.
