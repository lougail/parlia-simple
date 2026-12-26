# Tous les tests du projet, le 26 décembre 2026

Ce passage a été lancé après le retrait des commandes d'étiquetage, qui ne
servaient plus.

## 1. Avec une vraie base

La base est un conteneur PostgreSQL 18 jetable, sur le port 5440. Les 41 tests
marqués `integration` s'en servent.

```
$ docker run -d --rm --name parlia-test-db -e POSTGRES_USER=parlia \
    -e POSTGRES_PASSWORD=essai -e POSTGRES_DB=parlia \
    -p 127.0.0.1:5440:5432 postgres:18-alpine
$ DATABASE_URL=postgresql://parlia:essai@localhost:5440/parlia \
    uv run pytest -q --cov --cov-report=term
[...]
Name                                          Stmts   Miss  Cover
-----------------------------------------------------------------
bloc1_donnees/__init__.py                         0      0   100%
bloc1_donnees/api_donnees.py                     59      0   100%
bloc1_donnees/collecte.py                        78      5    94%
bloc1_donnees/collecte_base_senat.py             42      1    98%
bloc1_donnees/mettre_a_jour_base_senat.py       124      1    99%
bloc2_modele/__init__.py                          0      0   100%
bloc2_modele/api_modele.py                       86      1    99%
bloc2_modele/comparer_aux_reponses.py            54      1    98%
bloc2_modele/entrainer.py                        62      1    98%
bloc2_modele/preparer_texte.py                   18      0   100%
bloc2_modele/valider_le_modele.py                36      1    97%
bloc2_modele/verifier_les_donnees.py             45      1    98%
bloc2_service_ia/__init__.py                      0      0   100%
bloc2_service_ia/calculer_les_embeddings.py      56      1    98%
bloc2_service_ia/client_mistral.py              161      2    99%
bloc2_service_ia/configuration.py                37      0   100%
bloc2_service_ia/repondre.py                    119      1    99%
bloc2_service_ia/verifier_l_acces.py             40      1    98%
bloc3_application/__init__.py                     0      0   100%
bloc3_application/app.py                        293      0   100%
bloc3_application/comptes.py                     88      1    99%
bloc3_application/tri_des_donnees.py             28      1    96%
commun/__init__.py                                0      0   100%
commun/base_de_donnees.py                         4      0   100%
commun/blocage.py                                43      0   100%
commun/client_api_modele.py                      14      0   100%
commun/journal.py                                 4      0   100%
commun/limite_de_questions.py                    16      0   100%
commun/securite.py                               44      0   100%
-----------------------------------------------------------------
TOTAL                                          1551     19    99%
[...]
606 passed, 2 warnings in 31.02s
```

## 2. Sans base

Les tests d'intégration sont écartés.

```
$ uv run pytest -q
565 passed, 41 skipped, 2 warnings in 21.45s
```

## Accessibilité du document

Les sorties sont en texte, et les titres se suivent sans saut de niveau.
