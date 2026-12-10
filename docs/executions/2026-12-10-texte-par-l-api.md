# Essai du 10 décembre 2026 · Le texte d'une question par l'API de données

`GET /questions/{reference}` rend maintenant le texte de la question, tel que
le Sénat le publie. La liste `GET /questions` ne change pas : elle ne rend pas
le texte.

Le document qui explique ces appels : `docs/api.md`.

## 1. La base d'essai

Une base jetable postgres:18-alpine, sur le port 5545, avec les deux fichiers
de schéma (`bloc1_donnees/schema.sql`, `bloc3_application/schema_application.sql`).
Les ministères et les questions y sont copiés depuis la base du projet, lue
seulement :

```
$ docker compose exec -T db pg_dump -U parlia -d parlia --data-only -t ministere -t question | docker exec -i essai-api-texte psql -q -U parlia -d parlia
$ docker exec essai-api-texte psql -U parlia -d parlia -Atc "SELECT count(*), count(texte), count(*) FILTER (WHERE texte IS NULL) FROM question; SELECT count(*) FROM ministere"
48653|47555|1098
195
```

48 653 questions : 47 555 ont un texte, venu de la base du Sénat ; 1 098 n'en
ont pas, elles viennent du fichier CSV seul.

L'API est lancée depuis la branche, sur le port 8100 :

```
$ uv run uvicorn bloc1_donnees.api_donnees:app --port 8100
```

Dans les sorties ci-dessous, le jeton reçu est remplacé par `<jeton>`. Le
texte est coupé à 220 caractères, avec sa longueur entre crochets. Le nom de
la sénatrice qui ouvre le texte est remplacé par « Mme X » dans cette page :
l'API, elle, le rend tel quel.

## 2. Une question qui a un texte

```
$ curl -s http://localhost:8100/questions/SEQ261210978 -H "Authorization: Bearer <jeton>"
{
    "reference": "SEQ261210978",
    "titre": "Application de l'article 7 de la loi n° 2026-492 du 12 juin 2026",
    "texte": "Mme X interroge Mme la ministre de la santé, des familles, de l'autonomie et des personnes handicapées sur les conditions de mise en oeuvre de certaines dispositions de la loi n° 2026-492 du 12 juin 2026 v… [1441 caractères en tout]",
    "nature": "QE",
    "date_publication": "2026-12-03",
    "url": "http://www.senat.fr/questions/base/2026/qSEQ261210978.html",
    "ministere_depot": "Santé, familles, autonomie et personnes handicapées",
    "ministere_reponse": null,
    "perimetre": null
}
```

La réponse a neuf champs. Le texte est celui du Sénat, formule d'ouverture
comprise.

## 3. Une question sans texte

Une question orale, que seul le fichier CSV apporte :

```
$ curl -s http://localhost:8100/questions/SEQ26121402S -H "Authorization: Bearer <jeton>"
{
    "reference": "SEQ26121402S",
    "titre": "Expérimentation et encadrement des postes avancés d'ophtalmologie dans les territoires sous-dotés",
    "texte": null,
    "nature": "QOSD",
    "date_publication": "2026-12-03",
    "url": "http://www.senat.fr/questions/base/2026/qSEQ26121402S.html",
    "ministere_depot": "Santé, familles, autonomie et personnes handicapées",
    "ministere_reponse": null,
    "perimetre": null
}
```

Le champ `texte` est là, et vaut `null`.

## 4. La liste ne rend pas le texte

```
$ curl -s "http://localhost:8100/questions?limite=2" -H "Authorization: Bearer <jeton>"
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
```

Cinq champs par question, comme avant.

## 5. Les refus

Une référence inconnue, avec un jeton :

```
$ curl -s -w "\ncode %{http_code}\n" http://localhost:8100/questions/SEQ0 -H "Authorization: Bearer <jeton>"
{"detail":"Question introuvable"}
code 404
```

La même question qu'en section 2, sans jeton :

```
$ curl -s -w "\ncode %{http_code}\n" http://localhost:8100/questions/SEQ261210978
{"detail":"Not authenticated"}
code 401
```

## 6. Le poids des réponses

```
$ curl -s -o /dev/null -w "une question avec texte : %{size_download} octets, %{time_total} s\n" http://localhost:8100/questions/SEQ261210978 -H "Authorization: Bearer <jeton>"
$ curl -s -o /dev/null -w "liste de 100 questions : %{size_download} octets, %{time_total} s\n" "http://localhost:8100/questions?limite=100" -H "Authorization: Bearer <jeton>"
une question avec texte : 1836 octets, 0.015690 s
liste de 100 questions : 20760 octets, 0.018890 s
```

```
$ docker exec essai-api-texte psql -U parlia -d parlia -Atc "SELECT round(avg(length(texte))), max(length(texte)) FROM question WHERE texte IS NOT NULL"
1687|5958
```

Un texte fait 1 687 caractères en moyenne, 5 958 au plus. Avec le texte, la
liste de 100 questions pèserait environ 189 000 octets (20 760 + 100 × 1 687),
soit environ neuf fois plus : il ne vient donc qu'avec une question demandée
seule.

## 7. Les contrôles et les tests

```
$ uv run ruff check . && uv run ruff format --check .
All checks passed!
92 files already formatted
$ uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc2_service_ia bloc3_application
$ uv run pytest --cov --cov-fail-under=80 -q
TOTAL                                        1320     27    98%
Required test coverage of 80% reached. Total coverage: 97.95%
459 passed, 2 warnings in 27.97s
```

bandit ne signale rien. Sans `DATABASE_URL` :

```
$ uv run pytest -q
426 passed, 33 skipped, 2 warnings in 17.69s
```

Trois tests s'ajoutent dans `tests/test_api_donnees.py` (17 au lieu de 14),
et deux tests de `tests/test_base.py` vérifient le texte rendu sur une vraie
base.
