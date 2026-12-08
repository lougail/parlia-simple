# Essai du 8 décembre 2026 · Un appel réel à chaque API

Pile jetable, la même que pour la revue OWASP (`2026-12-08-owasp.md`) : une
base postgres:18-alpine sur le port 5442, remplie par `python -m
bloc1_donnees.collecte` (le fichier CSV du Sénat, 5 230 questions), un modèle
entraîné sur cette base, et les trois services lancés avec `uvicorn` sur les
ports 8100 (API de données), 8101 (API du modèle) et 8102 (application). Avec
`docker compose`, les ports sont 8000, 8001 et 8002.

Le jeton reçu est remplacé par `<jeton>` ; le nom et le mot de passe du
service restent dans l'environnement (`$API_UTILISATEUR`, `$API_MOT_DE_PASSE`).

Le document qui explique ces appels : `docs/api.md`.

## L'API de données

Demander un jeton :

```
$ curl -s -X POST http://localhost:8100/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
{"access_token":"<jeton>","token_type":"bearer"}
```

Les deux questions les plus récentes du portefeuille « Intérieur » :

```
$ curl -s "http://localhost:8100/questions?limite=2&perimetre=Int%C3%A9rieur" -H "Authorization: Bearer <jeton>"
[
    {
        "reference": "SEQ26111083G",
        "titre": "Agression du maire de Mirebeau et violences à l'encontre des élus",
        "date_publication": "2026-11-26",
        "ministere_reponse": "Intérieur",
        "perimetre": "Intérieur"
    },
    {
        "reference": "SEQ26111087G",
        "titre": "Annulation du bouclier de sécurité régional par le tribunal administratif de Montreuil",
        "date_publication": "2026-11-26",
        "ministere_reponse": "Intérieur",
        "perimetre": "Intérieur"
    }
]
```

Une question, par sa référence :

```
$ curl -s http://localhost:8100/questions/SEQ26111083G -H "Authorization: Bearer <jeton>"
{
    "reference": "SEQ26111083G",
    "titre": "Agression du maire de Mirebeau et violences à l'encontre des élus",
    "nature": "QG",
    "date_publication": "2026-11-26",
    "url": "http://www.senat.fr/questions/base/2026/qSEQ26111083G.html",
    "ministere_depot": "Intérieur",
    "ministere_reponse": "Intérieur",
    "perimetre": "Intérieur"
}
```

La mesure lue par Prometheus pour l'alerte `MinistereSansPortefeuille` :

```
$ curl -s http://localhost:8100/metrics | grep "^parlia_ministeres"
parlia_ministeres_sans_perimetre 0.0
```

## L'API du modèle

Le jeton se demande de la même façon, à `http://localhost:8101/token`.

```
$ curl -s -X POST http://localhost:8101/predire -H "Authorization: Bearer <jeton>" -H "Content-Type: application/json" -d '{"titre":"Fermeture de classes dans les écoles rurales"}'
{"propositions":[{"perimetre":"Éducation nationale","score":0.125},{"perimetre":"Intérieur","score":0.063},{"perimetre":"Industrie et énergie","score":0.059}]}
```

```
$ curl -s http://localhost:8101/sante
{"statut":"ok","modele_charge":true}
```

Un titre trop court est refusé avant d'arriver au modèle :

```
$ curl -s -X POST http://localhost:8101/predire -H "Authorization: Bearer <jeton>" -H "Content-Type: application/json" -d '{"titre":"abc"}'
{"detail":[{"type":"string_too_short","loc":["body","titre"],"msg":"String should have at least 5 characters","input":"abc","ctx":{"min_length":5}}]}
```

Les scores sont bas : ce modèle d'essai n'a appris que sur le fichier CSV
(un an, le titre seul, 1 979 exemples). Le modèle du projet apprend sur la
base complète du Sénat, avec le texte (`2026-12-08-base-senat-et-modele.md`).

## L'application

La connexion pose le cookie de session, puis renvoie vers l'accueil :

```
$ curl -s -i -X POST http://localhost:8102/connexion -d "email=essai@exemple.fr" --data-urlencode "mot_de_passe=$MOT_DE_PASSE" | grep -iE "^(HTTP|location|set-cookie)"
HTTP/1.1 303 See Other
location: /
set-cookie: session=<jeton>; HttpOnly; Max-Age=1800; Path=/; SameSite=lax
```

## Les ministères vides dans la base d'essai

Cité par `docs/modele-de-donnees.md` (les cardinalités « 0,1 »). La base compte ici
une question de moins que la collecte, effacée pendant l'essai du tri
(`2026-12-08-tri-rgpd.md`).

```
$ psql -c "SELECT count(*) FILTER (WHERE ministere_depot_id IS NULL) AS sans_depot, count(*) FILTER (WHERE ministere_reponse_id IS NULL) AS sans_reponse, count(*) AS questions FROM question"
 sans_depot | sans_reponse | questions 
------------+--------------+-----------
          0 |         2332 |      5229
(1 row)

```
