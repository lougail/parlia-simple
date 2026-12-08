# Essai complet du 7 décembre 2026

Sur une base jetable, avec les vraies données du Sénat. Les secrets de l'essai
étaient tirés au hasard et ne figurent pas ici. Les ports de l'essai (8010, 8011,
8012, 8511, 9091, 3001) remplacent ceux du README, déjà pris sur le poste.

## Collecte et entraînement

```
$ uv run --env-file .env python -m bloc1_donnees.collecte
2026-12-07 16:58:55,536 INFO Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-07 16:58:59,104 INFO 5230 questions après nettoyage
2026-12-07 16:59:01,540 INFO 5230 questions rangées dans la base
$ uv run --env-file .env python -m bloc2_modele.entrainer
2026-12-07 16:59:04,210 INFO 2864 exemples, 24 périmètres
2026-12-07 17:17:05,691 INFO Scores : {'exemples_appris': 2291, 'exemples_test': 573, 'perimetres': 24, 'exactitude': 0.466, 'exactitude_top_3': 0.653, 'f1_macro': 0.412, 'confiance_moyenne': 0.135}
```

Le dernier entraînement ajoute `confiance_moyenne`, qui règle l'alerte
`ConfianceDuModeleBasse` (`monitoring/alertes.yml`).

## Les sept services, de bout en bout

Commande : un script qui appelle chaque service avec `curl`.

```

== API de données : sans jeton ==
code 401

== API de données : un faux jeton ==
code 401

== API de données : mauvais mot de passe sur /token ==
code 401

== API de données : avec un jeton, les 2 questions les plus récentes ==
[
    {
        "reference": "SEQ261210978",
        "titre": "Application de l'article 7 de la loi n° 2026-492 du 12 juin 2026",
        "date_publication": "2026-12-03",
        "ministere_reponse": null,
        "perimetre": null
    },
    {
        "reference": "SEQ261210979",
        "titre": "Actualisation des certificats d'immatriculation en cas de changement de nom d'une commune",
        "date_publication": "2026-12-03",
        "ministere_reponse": null,
        "perimetre": null
    }
]

== API de données : une référence inconnue ==
code 404

== API du modèle : santé ==
{"statut":"ok","modele_charge":true}

== API du modèle : sans jeton ==
code 401

== API du modèle : trois titres réels ==
Fermeture des bureaux de poste en zone rurale
  {"propositions":[{"perimetre":"Numérique et intelligence artificielle","score":0.181},{"perimetre":"Éducation nationale","score":0.085},{"perimetre":"Territoires et décentralisation","score":0.068}]}
Effectifs de la gendarmerie dans les communes rurales
  {"propositions":[{"perimetre":"Intérieur","score":0.102},{"perimetre":"Territoires et décentralisation","score":0.087},{"perimetre":"Transition écologique","score":0.068}]}
Prix du gazole non routier pour les agriculteurs
  {"propositions":[{"perimetre":"Industrie et énergie","score":0.098},{"perimetre":"Économie, finances et entreprises","score":0.078},{"perimetre":"Agriculture et alimentation","score":0.05}]}

== Prototype Streamlit : santé ==
code 200

== Application : sans connexion ==
code 303 vers http://127.0.0.1:8012/connexion

== Application : connexion avec un mauvais mot de passe ==
code 401

== Application : connexion, puis une question ==
connexion : code 303
propositions : ['Numérique et intelligence artificielle', 'Éducation nationale', 'Territoires et décentralisation']
historique : 1 ligne(s)

== Prometheus : les cibles ==
  api-donnees up
  api-modele up
  application up

== Prometheus : les règles d'alerte ==
  ServiceArrete inactive ok
  ErreursServeur inactive ok
  ConfianceDuModeleBasse inactive ok

== Prometheus : mesures du modèle ==
  prédictions comptées : aucune encore

== Grafana : santé, source et tableau de bord ==
  base : ok
  source : Prometheus http://prometheus:9090
  tableau : ParlIA
  tableau : ParlIA · surveillance
```
