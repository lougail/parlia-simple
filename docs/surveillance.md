# La surveillance de ParlIA

Ce document dit ce qu'on surveille, avec quel seuil, avec quels outils, et
comment les installer, les régler et s'en servir. Il couvre aussi les journaux
des trois services.

## Ce qu'on surveille

Chaque service publie ses mesures sur sa page `/metrics`. Prometheus les lit
toutes les 15 secondes et vérifie quatre règles (`monitoring/alertes.yml`).
Une alerte passe à « firing » quand sa condition reste vraie pendant la durée
indiquée.

| Mesure | Publiée par | Ce qu'elle dit | Alerte | Seuil et durée | Pourquoi ce seuil |
|---|---|---|---|---|---|
| `up` | Prometheus lui-même | 1 si le service répond, 0 sinon | `ServiceArrete` (critique) | `== 0` pendant 1 minute | Un service arrêté ne rend plus rien : une minute laisse passer un redémarrage normal. |
| `http_requests_total{status="5xx"}` | les trois services | le nombre de réponses en erreur serveur | `ErreursServeur` (haute) | plus de 0 par seconde sur 5 minutes, pendant 2 minutes | Une erreur 5xx veut dire que le code a planté : aucune n'est normale. |
| `parlia_confiance` (histogramme) | l'API du modèle | le score du premier ministère proposé | `ConfianceDuModeleBasse` (moyenne) | score moyen sur 1 heure `< 0,20` pendant 10 minutes | Mesuré sur le jeu de test : 0,438 avec le texte, 0,306 avec le titre seul. L'application accepte un titre seul, donc le seuil reste en dessous (`docs/executions/2026-12-08-base-senat-et-modele.md`). |
| `parlia_ministeres_sans_perimetre` | l'API de données | le nombre de ministères de la base absents de `perimetres.csv` | `MinistereSansPortefeuille` (moyenne) | `> 0` pendant 1 minute | Un seul ministère sans portefeuille suffit à perdre ses questions à l'entraînement : c'est l'incident du remaniement (`docs/incidents/2026-12-remaniement.md`). |

Deux autres mesures servent au tableau de bord, sans alerte :

- `http_request_duration_seconds` : le temps de réponse de chaque route ;
- `parlia_predictions_total` : le nombre de prédictions, par ministère proposé
  en premier. Si un ministère disparaît des propositions, on le voit ici.

`http_requests_total` et `http_request_duration_seconds` viennent de la
bibliothèque `prometheus-fastapi-instrumentator`, une ligne par service.
`parlia_confiance`, `parlia_predictions_total` et `parlia_ministeres_sans_perimetre`
sont écrites dans le code (`bloc2_modele/api_modele.py`, `bloc1_donnees/api_donnees.py`).

`parlia_ministeres_sans_perimetre` est lue dans la base à chaque passage de
Prometheus (`Gauge.set_function`). Si la base ne répond pas, elle vaut NaN
(« inconnue ») et `/metrics` répond quand même : l'alerte `ServiceArrete` ne
sonne pas à tort, et le journal de l'API de données le dit.

## Pourquoi Prometheus et Grafana

- **Prometheus** garde les mesures dans le temps et vérifie les règles
  d'alerte. Il va lui-même lire `/metrics` : les services n'ont rien à envoyer.
  FastAPI a une bibliothèque toute faite pour publier les mesures HTTP.
- **Grafana** affiche ces mesures en courbes, sans code, et lit Prometheus
  directement.
- Les deux sont libres, gratuits, tournent dans Docker sur l'ordinateur, et
  n'envoient aucune donnée au-dehors.

## Installer

Les deux outils sont dans `docker-compose.yml`, avec les autres services :

```
docker compose up -d --build
```

| Outil | Adresse | Image |
|---|---|---|
| Prometheus | http://localhost:9090 | `prom/prometheus:v3.16.0` |
| Grafana | http://localhost:3000 (compte `admin`, mot de passe `GRAFANA_MOT_DE_PASSE` du `.env`) | `grafana/grafana:13.3.2` |

Les ports ne sont ouverts qu'à cet ordinateur (`127.0.0.1`).

## Régler

| Fichier | Ce qu'il règle |
|---|---|
| `monitoring/prometheus.yml` | lire `/metrics` toutes les 15 secondes sur `api-donnees:8000`, `api-modele:8001` et `application:8002` ; charger les règles |
| `monitoring/alertes.yml` | les quatre règles d'alerte, chacune avec son seuil commenté |
| `monitoring/grafana/sources.yml` | Prometheus comme source de données de Grafana |
| `monitoring/grafana/tableaux.yml` | charger les tableaux du dossier `/var/lib/grafana/tableaux` au démarrage |
| `monitoring/grafana/parlia.json` | le tableau « ParlIA · surveillance », sept panneaux |

Pour changer un seuil : modifier `alertes.yml`, puis `docker compose restart prometheus`.

## S'en servir

- Voir les alertes : http://localhost:9090/alerts. Chaque règle y est
  « inactive », « pending » (condition vraie, durée pas encore atteinte) ou
  « firing ».
- Lire une mesure : onglet « Query » de Prometheus, par exemple
  `parlia_ministeres_sans_perimetre`.
- Les mêmes réponses, en texte, par l'API de Prometheus :
  `curl -s localhost:9090/api/v1/alerts`.
- Voir les courbes : Grafana, dossier « ParlIA », tableau « ParlIA · surveillance ».
  Il montre les services en marche, les requêtes par seconde, le temps de
  réponse, les erreurs 5xx, le score moyen du modèle, les prédictions par
  ministère et les ministères sans portefeuille.

Essai du 8 décembre 2026 : l'alerte `MinistereSansPortefeuille` a été
déclenchée dans un Prometheus jetable, la capture est dans
`docs/executions/2026-12-08-incident-remaniement.md`.

## Les journaux

Les trois services et les scripts écrivent leur journal avec le module
`logging` de Python, jamais avec `print`. `commun/journal.py` donne à tous le
même format : l'heure, le niveau, le nom du service, le message.

```
2026-12-08 10:15:02,777 WARNING collecte 1 ministère(s) sans portefeuille, à ajouter dans perimetres.csv : Santé, solidarités et territoires
```

| Service | Nom dans le journal | Ce qu'il écrit |
|---|---|---|
| API de données | `api_donnees` | le démarrage ; une base injoignable (la route reçoit 503) |
| API du modèle | `api_modele` | le modèle chargé ou absent ; chaque prédiction (ministère et score) ; une prédiction impossible |
| Application | `application` | le démarrage ; une base injoignable (503) ; une API du modèle en erreur |
| Sécurité, dans les trois | `securite` | une demande de jeton refusée |
| Collecte | `collecte`, `collecte_base_senat` | chaque étape ; les ministères sans portefeuille ; une panne du réseau ou de la base |

Ce que le journal n'écrit jamais : le titre ou le texte d'une question, une
adresse e-mail, un nom d'utilisateur, un mot de passe ou un jeton. Des tests
le vérifient (`tests/test_journaux.py`).

Lire le journal d'un service lancé par Docker :

```
docker compose logs -f api-donnees
```

Lancé à la main avec `uvicorn`, le journal s'affiche dans le terminal.

## Les limites

- Les alertes s'affichent dans Prometheus, sans envoi de message : il
  faudrait Alertmanager et une adresse où écrire, ce qui sort du projet.
- Les journaux restent dans Docker, sans outil pour les chercher sur plusieurs
  jours.
