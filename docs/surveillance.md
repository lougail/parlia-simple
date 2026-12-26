# La surveillance de ParlIA

Cette page dit ce qu'on surveille, avec quel seuil et avec quels outils. Elle
dit comment installer ces outils, les régler et s'en servir. Elle couvre aussi
les journaux des trois services.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Mesure | Un nombre qu'un service publie sur lui-même, par exemple le nombre de requêtes reçues |
| `/metrics` | La page où chaque service publie ses mesures, en texte |
| Prometheus | L'outil qui lit les mesures, les garde dans le temps et vérifie les règles d'alerte |
| Grafana | L'outil qui affiche les mesures en courbes, dans un tableau de bord |
| Alerte | Une règle qui sonne quand une mesure dépasse son seuil pendant une durée donnée |
| « pending », « firing » | Les états d'une alerte : condition vraie mais durée pas encore atteinte, puis alerte qui sonne |
| Erreur 5xx | Une réponse HTTP qui dit que le serveur n'a pas pu répondre, par sa faute |
| Histogramme | Une mesure qui range les valeurs par tranches, et garde leur somme et leur nombre |
| Périmètre | Un ministère d'aujourd'hui, avec tous ses anciens noms. Le modèle en connaît 24 |
| Journal | Les messages qu'un programme écrit pendant qu'il tourne, pour dire ce qu'il fait |
| Jeton | Une preuve d'identité temporaire, donnée après un mot de passe juste |

## Ce qu'on surveille

Chaque service publie ses mesures sur sa page `/metrics`. Prometheus les lit
toutes les 15 secondes et vérifie cinq règles (`monitoring/alertes.yml`).
Une alerte passe à « firing » quand sa condition reste vraie pendant la durée
indiquée.

| Mesure | Publiée par | Ce qu'elle dit | Alerte | Seuil et durée | Pourquoi ce seuil |
|---|---|---|---|---|---|
| `up` | Prometheus lui-même | 1 si le service répond, 0 sinon | `ServiceArrete` (critique) | `== 0` pendant 1 minute | Un service arrêté ne rend plus rien. Une minute laisse passer un redémarrage normal. |
| `http_requests_total{status="5xx"}` | les trois services | le nombre de réponses en erreur serveur | `ErreursServeur` (haute) | plus de 0 par seconde sur 5 minutes, pendant 2 minutes | Une erreur 5xx veut dire qu'un service ne peut pas répondre (plantage, base, modèle ou service d'IA indisponible). Aucune n'est normale. |
| `parlia_reponses_dans_les_trois`, `parlia_reponses_comparees` | l'API du modèle | sur les réponses du Sénat arrivées depuis l'entraînement, combien de fois le bon ministère était dans les trois proposés | `ModeleSeTrompe` (haute) | moins de 90 fois sur 100, avec 100 réponses au moins, pendant 1 minute | À l'entraînement, c'est 95 sur 100. Si le modèle reste aussi bon, le hasard seul ne descend sous 90 que quelques fois sur 100 au plus. Avec moins de 100 réponses, quelques erreurs suffiraient. |
| `parlia_confiance` (histogramme) | l'API du modèle | le score du premier ministère proposé | `ConfianceDuModeleBasse` (moyenne) | score moyen sur 7 jours `< 0,20`, avec 20 questions au moins, pendant 10 minutes | Mesuré sur le jeu de test : 0,438 avec le texte, 0,306 avec le titre seul. L'application accepte un titre seul, donc le seuil reste en dessous (`docs/executions/2026-12-08-base-senat-et-modele.md`). |
| `parlia_ministeres_sans_perimetre` | l'API de données | le nombre de ministères de la base sans périmètre (`perimetre` vide). Leur nom manquait dans `perimetres.csv` à la dernière collecte | `MinistereSansPerimetre` (moyenne) | `> 0` pendant 1 minute | Un seul ministère sans périmètre suffit à perdre ses questions à l'entraînement. C'est l'incident du remaniement (`docs/incidents/2026-12-remaniement.md`). |

Quatre autres mesures servent au tableau de bord, sans alerte :

- `http_request_duration_seconds` : le temps de réponse de chaque route ;
- `parlia_predictions_total` : le nombre de prédictions, par ministère proposé
  en premier. Si un ministère disparaît des propositions, on le voit ici ;
- `parlia_comparaison_date_seconds` : la date de la dernière comparaison. Si elle
  a plus de 8 jours, la collecte ou la comparaison du vendredi n'a pas marché ;
- `parlia_choix_total` : ce que les personnes retiennent, le premier ministère
  proposé, le deuxième ou le troisième, ou aucun des trois. Elle dit si l'outil
  aide vraiment. Elle ne dit pas qui a choisi. Ce
  choix est un avis : le ministère qui répondra peut être un autre. Le
  tableau montre les sept derniers jours ; pour les douze derniers mois, la
  requête est dans `docs/requetes-sql.md`.

**Le modèle a-t-il raison ?** On ne le sait pas au moment de la question : le
ministère qui répond n'est connu que plus tard. Chaque vendredi, après la
collecte, `bloc2_modele/comparer_aux_reponses.py` reprend les questions qui ont
reçu leur réponse depuis l'entraînement. Il demande au modèle ses trois
propositions, et compte combien de fois le bon ministère y est. Il écrit le
résultat dans `modele/comparaison.json`, et l'API du modèle le publie.

C'est la mesure principale : elle ne dépend pas du nombre de personnes qui
utilisent l'application, car le Sénat publie des réponses toute l'année. La
confiance reste un second signe : elle dit que le modèle hésite, pas qu'il se
trompe. Elle porte sur 7 jours et 20 questions au moins, car une seule question
difficile suffisait avant à faire sonner l'alerte.

**Quand une des deux alertes sonne**, on refait le modèle à la main, après avoir
lu le résultat : `docs/chaine-du-modele.md`, « Quand refaire le modèle complet ».
`ModeleSeTrompe` s'éteint dès que la comparaison est relancée.
`ConfianceDuModeleBasse` peut durer encore, au plus 7 jours : les anciennes
questions comptent dans sa moyenne.

**D'où viennent les mesures.** `http_requests_total` et
`http_request_duration_seconds` viennent de la bibliothèque
`prometheus-fastapi-instrumentator`, avec une ligne par service.
Toutes celles qui commencent par `parlia_` sont écrites dans le code
(`bloc2_modele/api_modele.py`, `bloc3_application/app.py`,
`bloc1_donnees/api_donnees.py`).

**Quand la base ne répond pas.** `parlia_ministeres_sans_perimetre` est lue
dans la base à chaque passage de Prometheus (`Gauge.set_function`). Si la base
ne répond pas, elle vaut NaN (« inconnue »), et `/metrics` répond quand même.
La connexion abandonne en effet après 3 secondes (`commun/base_de_donnees.py`),
avant que Prometheus ne renonce (10 secondes). L'alerte `ServiceArrete` ne
sonne donc pas à tort pour l'API de données, et son journal dit que la base
est injoignable. De même, sans fichier de comparaison, les mesures de
`ModeleSeTrompe` valent NaN, et l'alerte ne sonne pas.

## Pourquoi Prometheus et Grafana

- **Prometheus** garde les mesures dans le temps et vérifie les règles
  d'alerte. Il va lui-même lire `/metrics` : les services n'ont rien à
  envoyer. FastAPI a une bibliothèque toute faite pour publier les mesures
  HTTP.
- **Grafana** affiche ces mesures en courbes, sans code, et lit Prometheus
  directement.
- Les deux sont libres et gratuits. Ils tournent dans Docker sur
  l'ordinateur, donc les mesures restent sur la machine.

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
| `monitoring/alertes.yml` | les cinq règles d'alerte, chacune avec son seuil commenté |
| `monitoring/grafana/sources.yml` | Prometheus comme source de données de Grafana |
| `monitoring/grafana/tableaux.yml` | charger les tableaux du dossier `/var/lib/grafana/tableaux` au démarrage |
| `monitoring/grafana/parlia.json` | le tableau « ParlIA · surveillance », onze panneaux rangés en quatre questions |

Pour changer un seuil : modifier `alertes.yml`, puis `docker compose restart prometheus`.

## S'en servir

- **Voir les alertes** : http://localhost:9090/alerts. Chaque règle y est
  « inactive », « pending » ou « firing ».
- **Lire une mesure** : onglet « Query » de Prometheus, par exemple
  `parlia_ministeres_sans_perimetre`.
- **Les mêmes réponses, en texte**, par l'API de Prometheus :
  `curl -s localhost:9090/api/v1/alerts`.
- **Voir les courbes** : Grafana, dossier « ParlIA », tableau « ParlIA ·
  surveillance ». Il se lit de haut en bas, comme quatre questions :

  | Question | Ce qu'on regarde |
  |---|---|
  | 1. Est-ce que tout marche ? | les alertes qui sonnent (0 attendu), les trois services, les erreurs, le temps de réponse et les requêtes |
  | 2. Est-ce que le modèle a raison ? | ses propositions face aux vraies réponses du Sénat, et son score moyen |
  | 3. Est-ce que l'outil sert ? | le ministère que les personnes retiennent, et les ministères proposés en premier |
  | 4. Est-ce que les données sont à jour ? | l'âge de la dernière comparaison du vendredi, et les ministères sans périmètre |

  Le vert veut dire que tout va bien, le rouge qu'il faut regarder, le bleu est
  un simple nombre. Le « i » à côté de chaque titre explique le panneau et son
  seuil.

Essai du 8 décembre 2026 : l'alerte `MinistereSansPerimetre` a été
déclenchée dans un Prometheus jetable. La capture est dans
`docs/executions/2026-12-08-incident-remaniement.md`.

Essai du 26 décembre 2026 : l'alerte `ModeleSeTrompe` s'est déclenchée en un peu
plus d'une minute avec un mauvais modèle, puis s'est éteinte avec le bon
(`docs/executions/2026-12-26-surveillance-du-modele.md`).

Essai du 23 décembre 2026 : l'alerte `ErreursServeur` s'est déclenchée après
deux minutes d'erreurs, l'API du modèle arrêtée. La sortie est dans
`docs/executions/2026-12-23-pannes-visibles.md`. Une première erreur isolée ne
la déclenche pas : elle sonne quand les erreurs se répètent.

**Au clavier.** Dans Grafana, la touche Tab atteint chaque panneau et son menu.
« Inspect », puis « Data », affiche ses valeurs en tableau. Essai du 24 décembre
2026 : `docs/executions/2026-12-24-accessibilite.md`.

## Les journaux

**Ce qui écrit un journal.** Les trois services et les scripts (collectes,
entraînement, comparaison aux réponses, contrôles de la chaîne du modèle). Ils l'écrivent avec le module
`logging` de Python, pas avec `print`. Une seule exception : la commande qui
crée un compte confirme la création au terminal avec `print`
(`bloc3_application/comptes.py`). `commun/journal.py` leur donne à
tous le même format : l'heure, le niveau, le nom du service ou du script, le
message.

```
2026-12-08 10:15:02,777 WARNING collecte 1 ministère(s) sans périmètre, à ajouter dans perimetres.csv : Santé, solidarités et territoires
```

| Service | Nom dans le journal | Ce qu'il écrit |
|---|---|---|
| API de données | `api_donnees` | le démarrage ; une base injoignable (la route reçoit 503) ; une valeur refusée par la base (400) ; une base injoignable quand Prometheus lit `/metrics` (nombre de ministères sans périmètre inconnu) |
| API du modèle | `api_modele` | le modèle chargé ou absent ; chaque prédiction (ministère et score) ; une prédiction impossible |
| Application | `application` | le démarrage ; une base injoignable (503) ; une valeur refusée par la base (400) ; une API du modèle en erreur (503) ; un service d'IA en erreur, sans clé ou sans vecteurs ; une question refusée après 20 dans l'heure ; une connexion refusée (mot de passe faux, ou email bloqué) ; une inscription réussie ou refusée ; un accès refusé à la page d'administration |
| Service d'IA, dans l'application et dans les commandes | `service_ia`, `repondre` | chaque appel à Mistral (statut, durée, jetons, coût) ; la référence et la similarité de chaque source trouvée |
| Sécurité, dans les deux API | `securite` | une demande de jeton refusée (mot de passe faux, ou nom bloqué) |
| Blocage, dans les trois services | `blocage` | le début d'un blocage de 15 minutes, au cinquième échec d'affilée |
| Collecte | `collecte`, `collecte_base_senat`, `mettre_a_jour_base_senat` | chaque étape ; les ministères sans périmètre ; une panne du réseau ou de la base |

**Ce que le journal n'écrit jamais.** Le titre ou le texte d'une question, une
réponse du service d'IA, une
adresse e-mail, un nom d'utilisateur, un mot de passe ou un jeton. Quand la
base ne répond pas, il écrit le type de l'erreur, pas son message. Le message
de psycopg peut en effet contenir un morceau de l'adresse de la base, donc du
mot de passe. Des tests le vérifient (`tests/test_journaux.py`,
`tests/test_reponses.py`).

Lire le journal d'un service lancé par Docker :

```
docker compose logs -f api-donnees
```

Lancé à la main avec `uvicorn`, le journal s'affiche dans le terminal.

## Les limites

- Les alertes s'affichent dans Prometheus, sans envoi de message. Il faudrait
  Alertmanager et une adresse où écrire, ce qui sort du projet.
- `docker compose down` efface les mesures gardées par Prometheus : les moyennes
  sur 7 jours repartent alors de zéro.
- Les journaux restent dans Docker, sans outil pour les chercher sur plusieurs
  jours.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de
titres sans saut de niveau. Il n'a pas de figure : les commandes et les
sorties sont en texte. Les tableaux ont une ligne d'en-tête et aucune
cellule fusionnée. Aucune information n'est portée par la couleur seule.
Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en
français et titre renseigné. Recommandations suivies : Atalan, guides
AcceDe pour les documents bureautiques et PDF accessibles ; association
Valentin Haüy, recommandations pour la rédaction de documents accessibles.
