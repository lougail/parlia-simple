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
machines de GitHub sont gratuites pour un dépôt public, et un lancement prend
moins de dix minutes. Chaque lancement garde son journal, étape par étape, dans
l'onglet « Actions » du dépôt.

## Les déclencheurs

| Déclencheur | Quand | Pourquoi |
|---|---|---|
| `workflow_dispatch` | À la main, depuis l'onglet « Actions » ou avec `gh workflow run modele.yml` | Réentraîner quand on le décide, ou essayer un refus avec un seuil forcé |
| `schedule` | Chaque lundi à 6 h (UTC), `cron: "0 6 * * 1"` | Le Sénat publie de nouvelles réponses chaque semaine. La chaîne vérifie que tout le chemin marche, et montre ce que vaudrait un modèle refait ce jour-là |
| `push` | Quand une fusion dans `main` touche `bloc2_modele/**`, `bloc1_donnees/**` ou le fichier de la chaîne | Un changement du modèle ou de la collecte doit être vérifié tout de suite |

GitHub ne propose le lancement à la main et celui du lundi qu'une fois le
fichier de la chaîne dans la branche `main`. Un envoi sur une autre branche ne
lance rien, car un lancement télécharge 285 Mo. Avant de fusionner un
changement du modèle, on la lance à la main sur la branche :

```bash
gh workflow run modele.yml --ref <nom-de-la-branche>
```

## Les étapes

Chaque étape est une ligne du fichier, avec son nom numéroté. On la retrouve
telle quelle dans le journal de GitHub.

| N° | Étape | Commande | Elle échoue si |
|---:|---|---|---|
| 1 | Installer les dépendances | `uv sync --frozen` | `uv.lock` manque, ou une dépendance ne s'installe pas |
| 2 | Démarrer la base et créer les tables | `docker compose up -d --wait db` | la base ne démarre pas, ou le schéma a une erreur |
| 3 | Collecter la base complète du Sénat, puis son fichier CSV | `mettre_a_jour_base_senat`, puis `collecte` | data.gouv.fr ou le Sénat ne répondent pas |
| 4 | Contrôler les données | `uv run python -m bloc2_modele.verifier_les_donnees` | un des quatre contrôles échoue (ci-dessous) |
| 5 | Entraîner le modèle | `uv run python -m bloc2_modele.entrainer` | il n'y a aucun exemple |
| 6 | Afficher les scores | écrit `modele/scores.json` dans le résumé du lancement | — |
| 7 | Valider le modèle | `uv run python -m bloc2_modele.valider_le_modele` | le score est sous le seuil |
| 8 | Garder le modèle et ses scores | `actions/upload-artifact` : `modele.joblib` et `scores.json`, gardés 30 jours | — |

### Les données de la chaîne

**Ce qu'elle collecte.** Les mêmes sources que le poste, dans le même ordre : la
base complète du Sénat, puis son fichier CSV. Elle entraîne donc le même modèle,
sur le titre et le texte des questions écrites depuis 2017.

**Pourquoi c'est possible.** La base du Sénat pèse 285 Mo à télécharger et 1 Go
une fois ouverte, et l'entraînement demande un peu plus de 3 Go de mémoire. Une
machine de GitHub en a 16. Le 26 décembre 2026, tout le chemin a pris 7 minutes
et demie, dont 4 de téléchargement.

**Avant le 26 décembre 2026**, la chaîne n'apprenait que sur le fichier d'un an,
avec le titre seul. Ce petit modèle n'était pas celui de l'application, et son
score changeait beaucoup d'un lancement à l'autre : 0,651 le 23 décembre, 0,706 le 25.

**Elle ne met rien en service.** Un modèle accepté est gardé 30 jours. C'est une
personne qui décide de le mettre à la place de l'ancien, après avoir comparé ses
scores à ceux du modèle en place (« Récupérer le modèle de la chaîne », plus bas).

**Quand refaire le modèle complet.** On remplace le modèle en service à deux moments :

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
| Assez d'exemples (questions écrites avec une réponse rattachée) | 30 000 au moins | La base complète en donne 32 442 (26 décembre 2026), et ce nombre augmente chaque semaine |
| Aucun titre vide | 0 | Une question sans titre n'a rien à apprendre au modèle |
| Chaque ministère a un périmètre | 0 ministère sans | Un nom absent de `perimetres.csv` fait disparaître ses questions de l'entraînement |
| Assez de périmètres ont au moins 10 exemples | les 24 | S'il en manque un, le modèle ne pourrait plus proposer ce ministère |

Chaque problème est écrit dans le journal, par exemple
`Données refusées : le ministère « … » n'a pas de périmètre (perimetres.csv)`.
Puis le script s'arrête avec le code 1.

### La validation du modèle (étape 7)

**Le score suivi.** C'est la part des questions où le bon ministère est dans
les trois propositions (`exactitude_top_3`). C'est ce que voit l'utilisateur.

**Le seuil.** `SEUIL_TOP_3 = 0.90`, écrit dans `valider_le_modele.py`. C'est le
même que celui de l'alerte `ModeleSeTrompe` (`docs/surveillance.md`) : sous 90 fois
sur 100, on demande de refaire le modèle, donc on n'en accepte pas un nouveau.
Le modèle en service fait 0,946 (`docs/executions/2026-12-09-base-du-jour.md`),
et celui de la chaîne 0,944 le 26 décembre.

**Avant.** Le seuil était de 0,65, le score du tout premier modèle. Il convenait
au petit modèle de l'ancienne chaîne, mais il aurait laissé passer un très mauvais
modèle complet.

Sous le seuil, le script écrit `Modèle refusé` et s'arrête avec le code 1.
L'étape 8 ne tourne pas : le modèle n'est pas gardé.

**Sur le poste, une garde de plus.** `entrainer.py` compare aussi le nouveau modèle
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
- **Lancer la même chose sur son poste**, avec une base PostgreSQL,
  `DATABASE_URL` et `SENAT_SOURCE_URL` (README) :

  ```bash
  uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat
  ```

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

## Récupérer le modèle de la chaîne

1. On télécharge le modèle du lancement choisi, dans un dossier à part. Le
   numéro du lancement est à la fin de l'adresse de sa page :

   ```bash
   gh run download <numéro-du-lancement> --name modele --dir /tmp/modele-de-la-chaine
   ```

2. On compare son `scores.json` à celui du dossier `modele/`. S'il perd plus d'un
   point dans les trois, on garde l'ancien : c'est la règle d'`entrainer.py`.
3. S'il est aussi bon, on copie ses deux fichiers dans `modele/`, puis on
   relance l'API :

   ```bash
   docker compose restart api-modele
   ```

## L'essayer

1. **Un lancement normal.** Onglet « Actions », « Chaîne du modèle »,
   « Run workflow », sans rien remplir. Ou en ligne de commande :

   ```bash
   gh workflow run modele.yml
   ```

   Les huit étapes passent au vert, et le résumé affiche les scores.

2. **Un refus, à dessein.** On lance la chaîne avec un seuil impossible. La
   variable `SEUIL_FORCE` remplace alors le seuil du code, mais seulement
   s'il est plus haut. On ne peut donc pas faire passer un modèle sous 0,90.

   ```bash
   gh workflow run modele.yml -f seuil=0.99
   ```

   L'étape 7 passe au rouge avec `Modèle refusé`, et l'étape 8 ne tourne pas.

3. **Les tests des deux gardes**, sans réseau ni base :

   ```bash
   uv run pytest tests/test_chaine_du_modele.py
   ```

Les traces d'un lancement accepté et d'un refus à dessein, sur la base complète,
sont dans `docs/executions/2026-12-26-chaine-du-modele.md`.

Les traces du 8 et du 14 décembre, dans le même dossier, viennent de l'ancienne
chaîne, sur le fichier d'un an. La seconde montre aussi le premier lancement par
le calendrier : il est parti le 15 décembre à 0 h 49 (UTC), près de 19 heures
après l'heure prévue.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de
titres sans saut de niveau. Il n'a pas de figure : les commandes et les
sorties sont en texte. Les tableaux ont une ligne d'en-tête et aucune
cellule fusionnée. Aucune information n'est portée par la couleur seule.
Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en
français et titre renseigné. Recommandations suivies : Atalan, guides
AcceDe pour les documents bureautiques et PDF accessibles ; association
Valentin Haüy, recommandations pour la rédaction de documents accessibles.
