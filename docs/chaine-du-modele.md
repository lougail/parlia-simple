# La chaîne du modèle

La chaîne du modèle refait tout le chemin du modèle sur une machine neuve de
GitHub. Elle collecte les données, les contrôle et entraîne le modèle. Puis
elle le valide contre un seuil fixé à l'avance, et garde le modèle et ses
scores. Si une étape échoue, les suivantes ne tournent pas. Un modèle n'est
donc gardé que si les données et les scores sont bons.

- Le fichier de la chaîne : `.github/workflows/modele.yml`.
- Le contrôle des données : `bloc2_modele/verifier_les_donnees.py`.
- La validation du modèle : `bloc2_modele/valider_le_modele.py`.
- Leurs tests : `tests/test_chaine_du_modele.py`.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Chaîne | Une suite d'étapes lancées l'une après l'autre par une machine, sans geste humain entre elles |
| GitHub Actions | Le service de GitHub qui lance une chaîne sur une machine prêtée le temps du travail |
| Déclencheur | L'événement qui lance la chaîne : un clic, une date, un envoi de code |
| UTC | L'heure de référence mondiale, sur laquelle GitHub règle ses lancements |
| Journal | Les messages qu'un programme écrit pendant qu'il tourne, pour dire ce qu'il fait |
| Code de sortie | Le nombre qu'un script rend en s'arrêtant. 0 veut dire « réussi », 1 veut dire « échoué » et arrête la chaîne |
| Seuil | La valeur sous laquelle un contrôle refuse |
| Périmètre | Un ministère d'aujourd'hui, avec tous ses anciens noms. Le modèle en connaît 24 |
| Artefact | Un fichier que la chaîne garde après son lancement, pour qu'on le télécharge |
| Dump | La copie complète d'une base de données, écrite dans un fichier |

## L'outil : GitHub Actions

**Ce qu'il fait.** La chaîne tourne sur GitHub Actions, comme l'intégration
continue (`.github/workflows/ci.yml`).

**Pourquoi.** Le code est déjà sur GitHub. Il n'y a rien à installer : les
minutes gratuites de GitHub suffisent, et un lancement prend environ une
minute. Chaque lancement garde son journal, étape par étape, dans l'onglet
« Actions » du dépôt.

## Les déclencheurs

| Déclencheur | Quand | Pourquoi |
|---|---|---|
| `workflow_dispatch` | À la main, depuis l'onglet « Actions » ou avec `gh workflow run modele.yml` | Réentraîner quand on le décide, ou essayer un refus avec un seuil forcé |
| `schedule` | Chaque lundi à 6 h (UTC), `cron: "0 6 * * 1"` | Le fichier du Sénat change chaque jour. La chaîne vérifie chaque semaine que tout le chemin marche sur le fichier du moment. Elle ne remplace pas le vrai modèle, réentraîné sur le poste une fois par mois (README, « Tenir les données à jour ») |
| `push` | Quand un envoi touche `bloc2_modele/**`, `bloc1_donnees/perimetres.csv` ou le fichier de la chaîne | Un changement du modèle ou du rattachement des ministères doit être vérifié tout de suite |

GitHub ne propose le lancement à la main et celui du lundi qu'une fois le
fichier de la chaîne dans la branche `main`. Le déclencheur `push`, lui,
marche sur toutes les branches.

## Les étapes

Chaque étape est une ligne du fichier, avec son nom numéroté. On la retrouve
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

**Ce qu'elle collecte.** Le fichier CSV public du Sénat : un an de questions,
avec leur titre seulement.

**Pourquoi pas la base complète.** La base complète du Sénat est un dump de
285 Mo à télécharger, près d'1 Go une fois décompressé. Il faut ensuite la
restaurer : une dizaine de minutes le 9 décembre 2026. C'est trop lourd pour
une machine qui repart de zéro à chaque lancement. Le modèle complet, sur le
titre et le texte depuis 2017, s'entraîne donc sur le poste (README, « Lancer
le projet »). La chaîne vérifie que tout le chemin marche et que le modèle
reste au-dessus du seuil. Elle ne remplace pas le modèle complet.

**Quand refaire le modèle complet.** Sur le poste, à deux moments :

- une fois par mois, et avant une démonstration ;
- quand une alerte de la surveillance sonne : `ModeleSeTrompe`,
  `ConfianceDuModeleBasse`, ou `MinistereSansPerimetre` une fois le nouveau nom rangé dans
  `perimetres.csv`.

La collecte du vendredi a déjà mis la base à jour. Pour les données du jour,
on la relance d'abord :

```bash
./planification/collecte.sh
```

On regarde ensuite ce que vaut le modèle en place. La commande compare ses
propositions au ministère qui a répondu, pour les réponses arrivées depuis son
entraînement. Le jour de l'entraînement est écrit dans `modele/scores.json`
(`entraine_le`). Un modèle entraîné avant le 26 décembre 2026 n'a pas cette ligne :
il faut l'y ajouter, sinon la comparaison ne se fait pas et le journal le dit. La collecte du vendredi la lance déjà : son résultat est dans
Grafana. À la main :

```bash
uv run --env-file .env python -m bloc2_modele.comparer_aux_reponses
```

On la regarde avant de refaire le modèle : le nouveau aura appris ces
réponses. Le premier résultat est dans
`docs/executions/2026-12-25-comparaison-aux-reponses.md`.

Puis on refait le modèle, entre ses deux contrôles :

```bash
uv run --env-file .env python -m bloc2_modele.verifier_les_donnees \
  && uv run --env-file .env python -m bloc2_modele.entrainer \
  && uv run python -m bloc2_modele.valider_le_modele
```

S'il est accepté, on le met en service :

```bash
docker compose restart api-modele
```

On relance enfin la comparaison : elle repart de zéro avec le nouveau modèle, et
l'alerte de l'ancien s'éteint. Elle peut sonner à nouveau dès que 100 réponses
sont arrivées.

### Le contrôle des données (étape 4)

Quatre contrôles sont écrits dans `verifier_les_donnees.py`, chacun avec son
seuil et l'origine de ce seuil.

| Contrôle | Seuil | Origine |
|---|---|---|
| Assez d'exemples (questions écrites avec une réponse rattachée) | 1 000 au moins | Le fichier d'un an en donne environ 2 000 (1 983 le 8 décembre 2026), la base complète 32 285 (9 décembre 2026) |
| Aucun titre vide | 0 | Une question sans titre n'a rien à apprendre au modèle |
| Chaque ministère a un périmètre | 0 ministère sans | Un nom absent de `perimetres.csv` fait disparaître ses questions de l'entraînement |
| Assez de périmètres ont au moins 10 exemples | 20 au moins | Le fichier d'un an en donne 22 sur 24, la base complète 24 |

Chaque problème est écrit dans le journal, par exemple
`Données refusées : le ministère « … » n'a pas de périmètre (perimetres.csv)`.
Puis le script s'arrête avec le code 1.

### La validation du modèle (étape 7)

**Le score suivi.** C'est la part des questions où le bon ministère est dans
les trois propositions (`exactitude_top_3`). C'est ce que voit l'utilisateur.

**Le seuil.** `SEUIL_TOP_3 = 0.65`, écrit dans `valider_le_modele.py` avant
tout entraînement. On ne le choisit pas après avoir vu le score.

**Son origine.** Le premier modèle publié faisait 0,653. Il date du
7 décembre 2026, lisait le titre seul, sur un an, questions orales comprises.
Le seuil est ce plancher, arrondi à 0,65. Il ne bouge plus. Dans la chaîne,
lui seul compte : le 23 décembre, elle a accepté un modèle à 0,651.

**Depuis.** L'entraînement ne garde que les questions écrites. Le 8 décembre,
la chaîne mesure 0,74 sur le fichier d'un an, et le modèle complet 0,937 sur
le poste. Le 9 décembre, sur la base du jour, le modèle complet mesure 0,946
(`docs/executions/2026-12-09-base-du-jour.md`).

Sous le seuil, le script écrit `Modèle refusé` et s'arrête avec le code 1.
L'étape 8 ne tourne pas : le modèle n'est pas gardé.

**Sur le poste, une garde de plus.** Le seuil de 0,65 est bas pour le modèle
complet, qui fait 0,946. `entrainer.py` compare donc aussi le nouveau modèle
à celui du dossier `modele/`. S'il perd plus d'un point sur cent dans les
trois (`BAISSE_ACCEPTEE`), il n'est pas enregistré, et l'ancien reste en
place. Pour accepter quand même une baisse voulue, on efface
`modele/scores.json` avant de relancer. Sur GitHub, la machine est neuve : il
n'y a pas d'ancien modèle, et seul le seuil compte. La limite : on compare au
dernier modèle, pas au meilleur. Plusieurs petites baisses de suite
passeraient, d'où la relecture des scores à chaque fois.

## Installer et configurer

Il n'y a rien à installer. GitHub lit le fichier `.github/workflows/modele.yml`
dès qu'il est dans le dépôt.

- **Les secrets** : aucun. La base de la chaîne est jetable, son mot de passe
  (`parlia`) n'existe que le temps du lancement, et les données sont
  publiques.
- **Les droits** : `permissions: contents: read`. La chaîne lit le dépôt et
  n'écrit que ses artefacts.
- **Changer le jour du lancement** : la ligne `cron`. Elle donne, dans
  l'ordre, la minute, l'heure, le jour du mois, le mois et le jour de la
  semaine, en heure UTC.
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

1. **Un lancement normal.** Onglet « Actions », « Chaîne du modèle »,
   « Run workflow », sans rien remplir. Ou en ligne de commande :

   ```bash
   gh workflow run modele.yml
   ```

   Les huit étapes passent au vert, et le résumé affiche les scores.
   L'artefact `modele` se télécharge en bas de la page du lancement, ou
   avec :

   ```bash
   gh run download --name modele
   ```

2. **Un refus, à dessein.** On lance la chaîne avec un seuil impossible. La
   variable `SEUIL_FORCE` remplace alors le seuil du code, mais seulement
   s'il est plus haut. On ne peut donc pas faire passer un modèle sous 0,65.

   ```bash
   gh workflow run modele.yml -f seuil=0.99
   ```

   L'étape 7 passe au rouge avec `Modèle refusé`, et l'étape 8 ne tourne pas.

3. **Les tests des deux gardes**, sans réseau ni base :

   ```bash
   uv run pytest tests/test_chaine_du_modele.py
   ```

Les traces d'un lancement vert et d'un lancement rouge à dessein sont dans
`docs/executions/2026-12-08-chaine-du-modele.md`. Celle d'un lancement à la
main, avec la liste de tous les lancements, est dans
`docs/executions/2026-12-14-chaine-du-modele.md`, avec le premier lancement
par le calendrier : il est parti le 15 décembre à 0 h 49 (UTC), près de
19 heures après l'heure prévue.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de
titres sans saut de niveau. Il n'a pas de figure : les commandes et les
sorties sont en texte. Les tableaux ont une ligne d'en-tête et aucune
cellule fusionnée. Aucune information n'est portée par la couleur seule.
Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en
français et titre renseigné. Recommandations suivies : Atalan, guides
AcceDe pour les documents bureautiques et PDF accessibles ; association
Valentin Haüy, recommandations pour la rédaction de documents accessibles.
