# Essai du 8 décembre 2026 · Le poids des pages de l'application

L'application tourne avec `uvicorn` sur le port 8102, sur une base jetable
(port 5442) et l'API du modèle (port 8101). Un compte d'essai,
`essai@exemple.fr`, est connecté ; son historique compte trois questions avant la
mesure, et quatre après la question posée par `POST /`.

Le document qui interprète ces mesures : `docs/ecoconception.md`.

## Avec curl : le poids de chaque page et ce qu'elle appelle

La mesure, pour chaque page :

1. `curl -s -o page.html -w "%{http_code} %{size_download}" <adresse>` donne le
   code HTTP et le nombre d'octets reçus (avec `-b` pour le cookie de session) ;
2. un petit script Python (`html.parser`, de la bibliothèque standard) lit
   `page.html`, compte les éléments HTML et les balises `<script>`, et relève
   les fichiers que la page demande (`<link>`, `<script src>`, `<img>`, `<iframe>`).

| Page | Code HTTP | Octets du HTML | Éléments HTML | Balises script | Fichiers liés |
|---|---|---|---|---|---|
| GET /connexion | 200 | 823 | 18 | 0 | `/static/style.css` |
| GET / (connecté) | 200 | 2089 | 45 | 0 | `/static/style.css` |
| POST / (trois propositions affichées) | 200 | 2826 | 62 | 0 | `/static/style.css` |

```
GET /static/style.css : HTTP 200, 2097 octets
GET /static/style.css, deuxième visite (If-None-Match) : HTTP 304, 0 octets
En-têtes de compression (content-encoding) sur / avec Accept-Encoding: gzip : 0
```

## Dans un navigateur : la page de connexion

Page ouverte dans un navigateur Chromium, puis lecture de
`performance.getEntriesByType('navigation')` et `('resource')` :

```
{
  "elementsDOM": 18,
  "page": {
    "decodedBodySize": 823,
    "domContentLoaded_ms": 77,
    "load_ms": 97,
    "transferSize": 1123,
    "url": "http://localhost:8102/connexion"
  },
  "ressources": [
    {
      "decodedBodySize": 2097,
      "transferSize": 2397,
      "url": "http://localhost:8102/static/style.css"
    }
  ]
}
```

Le journal de l'application, pour cette visite :

```
INFO:     127.0.0.1:51190 - "GET /connexion HTTP/1.1" 200 OK
INFO:     127.0.0.1:51190 - "GET /static/style.css HTTP/1.1" 200 OK
INFO:     127.0.0.1:51190 - "GET /favicon.ico HTTP/1.1" 404 Not Found
```

Le navigateur demande aussi `/favicon.ico`, l'icône de l'onglet, que
l'application n'a pas : une troisième requête, qui répond 404.

## L'image Docker et ses dépendances

L'image des quatre services Python, construite depuis le `Dockerfile`, puis
effacée :

```
$ docker build -q -t parlia-simple-essai-docs .
$ docker images parlia-simple-essai-docs --format '{{.Repository}}:{{.Tag}} {{.Size}}'
parlia-simple-essai-docs:latest 750MB
$ docker image inspect python:3.13-slim --format '{{.Size}}'
143524821
$ docker run --rm parlia-simple-essai-docs sh -c 'du -sm /app/.venv/lib/python3.13/site-packages/* | sort -n | tail -8; du -sm /app/.venv'
25	/app/.venv/lib/python3.13/site-packages/numpy.libs
27	/app/.venv/lib/python3.13/site-packages/numpy
31	/app/.venv/lib/python3.13/site-packages/scipy.libs
34	/app/.venv/lib/python3.13/site-packages/streamlit
40	/app/.venv/lib/python3.13/site-packages/sklearn
47	/app/.venv/lib/python3.13/site-packages/pandas
89	/app/.venv/lib/python3.13/site-packages/scipy
151	/app/.venv/lib/python3.13/site-packages/pyarrow
556	/app/.venv
$ uv tree --no-dev --invert --package pyarrow
pyarrow v26.0.1
└── streamlit v1.68.0
    └── parlia-simple v1.0.0
```

Le modèle d'essai, entraîné sur le fichier CSV (1 979 exemples) :

```
$ stat -f "%z %N" modele/modele.joblib modele/scores.json
902124 modele/modele.joblib
175 modele/scores.json
```

## Le temps d'une prédiction

Cinq appels de suite à `POST /predire` (API du modèle, port 8101, modèle
d'essai), titre et texte, mesurés par `curl`, réseau local compris :

```
$ for i in 1 2 3 4 5; do curl -s -o /dev/null -w "%{http_code} %{time_total}\n" -X POST http://localhost:8101/predire -H "Authorization: Bearer <jeton>" -H "Content-Type: application/json" -d '{"titre":"Fermeture de classes dans les écoles rurales","texte":"sur le projet de fermeture de plusieurs classes dans les écoles des communes rurales du département."}'; done
200 0.004994
200 0.002583
200 0.001936
200 0.001914
200 0.001921
```
