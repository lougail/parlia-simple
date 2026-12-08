# La chaîne du modèle sur GitHub — 8 décembre 2026

Deux lancements de `.github/workflows/modele.yml` sur GitHub Actions : un vert,
un rouge à dessein. Les lignes ci-dessous sont extraites des journaux de
GitHub (`gh run view <numéro> --log`), en gardant le journal de nos scripts.

## 1. Le lancement vert

- Déclencheur : `push` de la branche `chaine-du-modele` (le fichier de la chaîne a changé).
- Lancement : https://github.com/lougail/parlia-simple/actions/runs/48025592902
- Durée du travail : 38 secondes. Les huit étapes passent ; l'artefact `modele`
  (704 264 octets : `modele.joblib` et `scores.json`) est gardé.

```
[3. Collecter le fichier CSV du Sénat] 2026-12-08 09:04:27,049 INFO Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
[3. Collecter le fichier CSV du Sénat] 2026-12-08 09:04:29,415 INFO 5230 questions après nettoyage
[3. Collecter le fichier CSV du Sénat] 2026-12-08 09:04:34,318 INFO 5230 questions rangées dans la base
[4. Contrôler les données] 2026-12-08 09:04:37,228 INFO 1983 exemples, 24 portefeuilles
[4. Contrôler les données] 2026-12-08 09:04:37,229 INFO Données valides : les quatre contrôles sont passés
[5. Entraîner le modèle] 2026-12-08 09:04:38,722 INFO 1979 exemples, 22 périmètres
[5. Entraîner le modèle] 2026-12-08 09:04:39,405 INFO Scores : {'exemples_appris': 1583, 'exemples_test': 396, 'perimetres': 22, 'exactitude': 0.561, 'exactitude_top_3': 0.74, 'f1_macro': 0.509, 'confiance_moyenne': 0.152}
[7. Valider le modèle contre le seuil] 2026-12-08 09:04:39,791 INFO Modèle accepté, bon ministère dans les trois : 0.74 (seuil : 0.65)
[8. Garder le modèle et ses scores] Artifact modele has been successfully uploaded! Final size is 704264 bytes. Artifact ID is 16151504652
```

## 2. Le lancement rouge, à dessein

Le lancement à la main (`gh workflow run modele.yml -f seuil=0.99`) n'est
possible qu'une fois le fichier de la chaîne dans `main`. Pour l'essai, une
branche jetable, `essai-chaine-rouge`, a reçu un seul commit qui remplace,
dans le fichier de la chaîne, `SEUIL_FORCE: ${{ inputs.seuil }}` par
`SEUIL_FORCE: "0.99"`. La branche a été supprimée après l'essai.

- Déclencheur : `push` de la branche `essai-chaine-rouge`.
- Lancement : https://github.com/lougail/parlia-simple/actions/runs/48025653190
- Résultat : l'étape 7 échoue, l'étape 8 ne tourne pas : le modèle n'est pas gardé.

```
$ gh run view 48025653190 --json jobs -q '.jobs[0].steps[] | "\(.number) \(.name) : \(.conclusion)"'
5 1. Installer les dépendances, versions verrouillées : success
6 2. Créer les tables : success
7 3. Collecter le fichier CSV du Sénat : success
8 4. Contrôler les données : success
9 5. Entraîner le modèle : success
10 6. Afficher les scores dans le résumé de la chaîne : success
11 7. Valider le modèle contre le seuil : failure
12 8. Garder le modèle et ses scores : skipped
```

```
[3. Collecter le fichier CSV du Sénat] 2026-12-08 09:04:56,971 INFO Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
[3. Collecter le fichier CSV du Sénat] 2026-12-08 09:05:00,890 INFO 5230 questions après nettoyage
[3. Collecter le fichier CSV du Sénat] 2026-12-08 09:05:04,400 INFO 5230 questions rangées dans la base
[4. Contrôler les données] 2026-12-08 09:05:06,939 INFO 1983 exemples, 24 portefeuilles
[4. Contrôler les données] 2026-12-08 09:05:06,939 INFO Données valides : les quatre contrôles sont passés
[5. Entraîner le modèle] 2026-12-08 09:05:08,081 INFO 1979 exemples, 22 périmètres
[5. Entraîner le modèle] 2026-12-08 09:05:09,506 INFO Scores : {'exemples_appris': 1583, 'exemples_test': 396, 'perimetres': 22, 'exactitude': 0.561, 'exactitude_top_3': 0.74, 'f1_macro': 0.509, 'confiance_moyenne': 0.152}
[7. Valider le modèle contre le seuil] 2026-12-08 09:05:09,793 ERROR Modèle refusé, bon ministère dans les trois : 0.74 (seuil : 0.99)
[7. Valider le modèle contre le seuil] ##[error]Process completed with exit code 1.
```

## 3. Les mêmes gardes, sur le poste

Sur une base jetable remplie par le seul fichier CSV (`parlia_csv`, port 5441) :

```
$ uv run python -m bloc2_modele.verifier_les_donnees
2026-12-08 10:03:21,351 INFO 1983 exemples, 24 portefeuilles
2026-12-08 10:03:21,352 INFO Données valides : les quatre contrôles sont passés
code 0
$ uv run python -m bloc2_modele.entrainer
2026-12-08 10:03:23,759 INFO Scores : {'exemples_appris': 1583, 'exemples_test': 396, 'perimetres': 22, 'exactitude': 0.561, 'exactitude_top_3': 0.74, 'f1_macro': 0.509, 'confiance_moyenne': 0.152}
$ uv run python -m bloc2_modele.valider_le_modele
2026-12-08 10:03:23,896 INFO Modèle accepté, bon ministère dans les trois : 0.74 (seuil : 0.65)
code 0
$ SEUIL_FORCE=0.99 uv run python -m bloc2_modele.valider_le_modele
2026-12-08 10:03:23,952 ERROR Modèle refusé, bon ministère dans les trois : 0.74 (seuil : 0.99)
code 1
```

Et le contrôle des données qui refuse, quand un ministère n'a pas de
portefeuille. Le ministère a été mis dans la base par le rangement de la
collecte, avec une question inventée dont le ministère a un nom absent de
`perimetres.csv` (le remaniement reproduit pour le ticket d'incident) :

```python
import pandas as pd
from bloc1_donnees import collecte

ligne = {
    "reference": "SEQINCIDENT1",
    "titre": "Fermeture des maternités en zone rurale",
    "nature": "QE",
    "date_publication": "2026-12-08",
    "ministere_depot": "Santé, solidarités et territoires",
    "ministere_reponse": "Santé, solidarités et territoires",
    "url": None,
}
collecte.charger(pd.DataFrame([ligne]))
```

```
$ uv run python -m bloc2_modele.verifier_les_donnees
2026-12-08 10:05:19,821 INFO 1983 exemples, 24 portefeuilles
2026-12-08 10:05:19,822 ERROR Données refusées : le ministère « Santé, solidarités et territoires » n'a pas de portefeuille (perimetres.csv)
code 1
```

Sur le fichier CSV seul, le modèle (titre seul, questions écrites d'un an) met
le bon ministère dans les trois 74 fois sur 100 : au-dessus du seuil de 0,65.
Le modèle complet, sur le titre et le texte depuis 2017, fait 0,937
(`docs/executions/2026-12-08-base-senat-et-modele.md`).
