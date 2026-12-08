# Essai du 8 décembre 2026 · L'incident du remaniement, reproduit, corrigé, et son alerte

Le ticket : https://github.com/lougail/parlia-simple/issues/4.
Le récit : `docs/incidents/2026-12-remaniement.md`.

Tout se passe sur un poste de développement, dans une base jetable :
PostgreSQL 18 dans un conteneur à part, sur un port libre, supprimé après
l'essai. Deux bases y vivent :

- `parlia_csv` : remplie par `python -m bloc1_donnees.collecte` seule
  (5 230 questions du fichier CSV), pour la reproduction ;
- `parlia` : remplie par les trois sources (54 603 questions, voir
  `2026-12-08-base-senat-et-modele.md`), pour l'essai du correctif et de l'alerte.
  La question de l'essai s'y ajoute.

## 1. La reproduction, avant le correctif

Branche `chaine-du-modele`, commit `c669f5a`. Le script range une question
dont le ministère porte un nom nouveau, inventé sur le modèle d'un
remaniement, avec la vraie fonction de rangement de la collecte :

```python
import logging
import pandas as pd
from bloc1_donnees import collecte

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
ligne = {
    "reference": "SEQINCIDENT1",
    "titre": "Fermeture des maternités en zone rurale",
    "nature": "QE",
    "date_publication": "2026-12-08",
    "ministere_depot": "Santé, solidarités et territoires",
    "ministere_reponse": "Santé, solidarités et territoires",
    "url": None,
}
print("questions rangées :", collecte.charger(pd.DataFrame([ligne])))
```

Les commandes tournent avec l'adresse de la base de reproduction (mot de
passe masqué) :

```
$ export DATABASE_URL=postgresql://parlia:***@127.0.0.1:5441/parlia_csv

$ PYTHONPATH=. uv run python reproduire.py
questions rangées : 1

$ psql -d parlia_csv -c "SELECT q.reference, m.nom, m.perimetre FROM question q JOIN ministere m ON m.id = q.ministere_reponse_id WHERE q.reference = 'SEQINCIDENT1'"
  reference   |                nom                | perimetre
--------------+-----------------------------------+-----------
 SEQINCIDENT1 | Santé, solidarités et territoires |
(1 row)

$ uv run python -m bloc2_modele.entrainer
2026-12-08 10:10:02,862 INFO 1979 exemples, 22 périmètres

$ psql -d parlia_csv -c "SELECT count(*) FILTER (WHERE m.perimetre IS NOT NULL) AS exemples_gardes, count(*) FILTER (WHERE m.perimetre IS NULL) AS questions_ecartees FROM question q JOIN ministere m ON m.id = q.ministere_reponse_id WHERE q.nature = 'QE'"
 exemples_gardes | questions_ecartees
-----------------+--------------------
            1983 |                  1
(1 row)
```

Aucune ligne de journal pendant la collecte. La requête de l'entraînement
garde 1 983 questions écrites et écarte celle-ci ; l'entraînement retire
ensuite les portefeuilles de moins de 10 questions et annonce 1 979 exemples.
Son journal ne dit rien de la question écartée : elle disparaît sans bruit.

## 2. Les tests, avant et après le correctif

Commande : `uv run pytest -q tests/test_remaniement.py`.

Au commit `495b84f` (les tests seuls, sans le correctif) :

```
FAILED tests/test_remaniement.py::test_ministeres_inconnus_les_nomme_une_fois_chacun
FAILED tests/test_remaniement.py::test_ministeres_inconnus_ignore_les_cases_vides
FAILED tests/test_remaniement.py::test_ministeres_inconnus_d_un_tableau_vide
FAILED tests/test_remaniement.py::test_la_collecte_previent_quand_un_ministere_n_a_pas_de_portefeuille
FAILED tests/test_remaniement.py::test_l_api_de_donnees_publie_le_nombre_de_ministeres_sans_portefeuille
FAILED tests/test_remaniement.py::test_sans_base_la_mesure_est_inconnue_et_metrics_repond
FAILED tests/test_remaniement.py::test_une_alerte_sonne_quand_un_ministere_n_a_pas_de_portefeuille
7 failed, 1 passed, 1 warning in 0.64s
```

Après la relecture, le dernier test a été renommé `test_la_regle_d_alerte_existe` :
il vérifie que la règle est écrite. Qu'elle sonne, c'est la partie 4.

Le test qui passe déjà vérifie que la collecte se tait quand tous les noms
sont connus : c'était déjà vrai.

Au commit `98478c1` (le correctif) :

```
8 passed, 1 warning in 0.56s
```

## 3. La reproduction, après le correctif

Le même script, sur la base `parlia` :

```
$ export DATABASE_URL=postgresql://parlia:***@127.0.0.1:5441/parlia

$ PYTHONPATH=. uv run python reproduire.py
2026-12-08 10:15:02,777 WARNING collecte 1 ministère(s) sans portefeuille, à ajouter dans perimetres.csv : Santé, solidarités et territoires
questions rangées : 1
```

## 4. L'alerte, dans un Prometheus jetable

L'API de données tourne avec `uvicorn` sur le poste (port 8731), branchée sur
la base `parlia`. Un Prometheus jetable (`prom/prometheus:v3.16.0`, la version
de `docker-compose.yml`) la lit toutes les 15 secondes, avec les règles de
`monitoring/alertes.yml` telles quelles :

```
$ uv run uvicorn bloc1_donnees.api_donnees:app --host 0.0.0.0 --port 8731
$ docker run -d --name parlia-essai-prometheus -p 127.0.0.1:9095:9090 \
    -v ./prometheus-essai.yml:/etc/prometheus/prometheus.yml:ro \
    -v ./monitoring/alertes.yml:/etc/prometheus/alertes.yml:ro prom/prometheus:v3.16.0
```

`prometheus-essai.yml` reprend `monitoring/prometheus.yml` avec une seule
cible, l'API lancée sur le poste :

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
rule_files:
  - alertes.yml
scrape_configs:
  - job_name: api-donnees
    static_configs:
      - targets: ["host.docker.internal:8731"]
```

À 10 h 15, le journal de l'API :

```
2026-12-08 10:15:08,614 INFO api_donnees API de données démarrée
```

À 10 h 16 min 42 s, la mesure, puis l'API de Prometheus :

```
$ curl -s localhost:8731/metrics | grep parlia_ministeres
# HELP parlia_ministeres_sans_perimetre Nombre de ministères absents de perimetres.csv, donc sans portefeuille
# TYPE parlia_ministeres_sans_perimetre gauge
parlia_ministeres_sans_perimetre 1.0

$ curl -s localhost:9095/api/v1/alerts | python3 -m json.tool
{
  "status": "success",
  "data": {
    "alerts": [
      {
        "labels": {
          "alertname": "MinistereSansPortefeuille",
          "gravite": "moyenne",
          "instance": "host.docker.internal:8731",
          "job": "api-donnees"
        },
        "annotations": {
          "resume": "1 ministère(s) sans portefeuille : les ajouter dans perimetres.csv, puis relancer la collecte."
        },
        "state": "firing",
        "activeAt": "2026-12-08T09:15:40.564709465Z",
        "value": "1e+00"
      }
    ]
  }
}

$ curl -s 'localhost:9095/api/v1/rules?type=alert' | python3 -c "import sys, json; d = json.load(sys.stdin); [print(r['name'], r['state'], r.get('health')) for g in d['data']['groups'] for r in g['rules']]"
ServiceArrete inactive ok
ErreursServeur inactive ok
ConfianceDuModeleBasse inactive ok
MinistereSansPortefeuille firing ok
```

`json.tool` écrit les accents en `\u00e8` ; ils sont rétablis ici pour la
lecture. Après la relecture, le texte d'aide de la mesure est devenu « Nombre
de ministères de la base sans portefeuille (perimetre vide) » ; la mesure et
sa valeur n'ont pas changé.

`activeAt` est en heure UTC : 09 h 15 UTC, soit 10 h 15 à Paris. L'alerte
est passée à « firing » une minute plus tard, comme le veut `for: 1m`.

## 5. Le rattachement éteint l'alerte

Pour l'essai, une ligne est ajoutée dans `perimetres.csv`, sans être
enregistrée dans Git, puis le fichier est rétabli :

```
Santé, solidarités et territoires;Santé, familles et autonomie
```

```
$ PYTHONPATH=. uv run python reproduire.py
questions rangées : 1

$ psql -d parlia -c "SELECT nom, perimetre FROM ministere WHERE nom = 'Santé, solidarités et territoires'" -c "SELECT count(*) FROM ministere WHERE perimetre IS NULL"
                nom                |          perimetre
-----------------------------------+------------------------------
 Santé, solidarités et territoires | Santé, familles et autonomie
(1 row)

 count
-------
     0
(1 row)
```

Plus d'avertissement : le nom est connu. À 10 h 17 min 48 s :

```
$ curl -s localhost:8731/metrics | grep '^parlia_ministeres'
parlia_ministeres_sans_perimetre 0.0

$ curl -s localhost:9095/api/v1/alerts
{"status":"success","data":{"alerts":[]}}

$ curl -s 'localhost:9095/api/v1/rules?type=alert' | python3 -c "import sys, json; d = json.load(sys.stdin); [print(r['name'], r['state'], r.get('health')) for g in d['data']['groups'] for r in g['rules']]"
ServiceArrete inactive ok
ErreursServeur inactive ok
ConfianceDuModeleBasse inactive ok
MinistereSansPortefeuille inactive ok
```

Le conteneur Prometheus, l'API et la base jetable ont été supprimés après l'essai.
