# Sorties du 14 décembre 2026 · La chaîne GitHub : les tests, un refus, la publication

Ce que cette page montre : les 537 tests réussissent sur GitHub, avec 98 % de
couverture ; les tests tournent sur Python 3.13 depuis qu'un fichier
`.python-version` fixe la version ; la chaîne a déjà refusé une pull request,
le 9 décembre, et n'a alors ni construit ni publié l'image ; l'image est
publiée sur `ghcr.io` après chaque fusion dans `main`. La chaîne est décrite
dans `docs/ci-cd.md`, les tests dans `docs/plan-de-tests.md`.

Les sorties viennent des journaux de GitHub Actions, téléchargés avec
`gh run view <numéro> --log`. Je n'ai gardé que les lignes utiles, sans
l'horodatage. Le 14 décembre, le dépôt était privé. Il est public depuis le
15 décembre 2026 : ces lancements se voient dans son onglet « Actions ».

## 1. Les 537 tests sur `main`

Le lancement 49275746158, sur le commit `eb62459` de `main`, le 14 décembre.
La commande du job « Style, sécurité et tests » :

```bash
uv run pytest --cov --cov-fail-under=80
```

Sa sortie :

```text
============================= test session starts ==============================
platform linux -- Python 3.14.4, pytest-9.2.0, pluggy-1.7.0
rootdir: /home/runner/work/parlia-simple/parlia-simple
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0, cov-7.1.0, platformdirs-4.14.9
collected 537 items

tests/test_administration.py ........................................... [  8%]
.....                                                                    [  8%]
tests/test_api_donnees.py .................                              [ 12%]
tests/test_application.py ............................................   [ 20%]
tests/test_base.py .................                                     [ 23%]
tests/test_base_de_donnees.py ..                                         [ 23%]
tests/test_blocage.py ........................                           [ 28%]
tests/test_chaine_du_modele.py ...................                       [ 31%]
tests/test_client_api_modele.py .....                                    [ 32%]
tests/test_collecte.py .............                                     [ 35%]
tests/test_collecte_base_senat.py ..............                         [ 37%]
tests/test_comptes_base.py ...............                               [ 40%]
tests/test_embeddings.py .........................                       [ 45%]
tests/test_inscription.py ..............................                 [ 50%]
tests/test_journaux.py .........                                         [ 52%]
tests/test_mettre_a_jour_base_senat.py ................................. [ 58%]
.                                                                        [ 58%]
tests/test_modele.py ..................                                  [ 62%]
tests/test_openapi.py ...                                                [ 62%]
tests/test_preparer_texte.py ...................                         [ 66%]
tests/test_remaniement.py ........                                       [ 67%]
tests/test_repondre.py .................................                 [ 73%]
tests/test_repondre_base.py .....                                        [ 74%]
tests/test_securite.py .......................                           [ 79%]
tests/test_service_ia.py ............................................... [ 87%]
..........                                                               [ 89%]
tests/test_service_ia_acces.py ................                          [ 92%]
tests/test_service_ia_base.py ...                                        [ 93%]
tests/test_service_ia_etiquetage.py ..........                           [ 95%]
tests/test_service_ia_mesure.py .............                            [ 97%]
tests/test_tri_des_donnees.py .............                              [100%]

=============================== warnings summary ===============================
.venv/lib/python3.14/site-packages/fastapi/testclient.py:1
  /home/runner/work/parlia-simple/parlia-simple/.venv/lib/python3.14/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

tests/test_modele.py::test_entrainer_et_evaluer_rend_des_scores_entre_0_et_1
  /home/runner/work/parlia-simple/parlia-simple/.venv/lib/python3.14/site-packages/sklearn/metrics/_ranking.py:2221: UndefinedMetricWarning: 'k' (3) greater than or equal to 'n_classes' (3) will result in a perfect score and is therefore meaningless.
    warnings.warn(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
================================ tests coverage ================================
_______________ coverage: platform linux, python 3.14.4-final-0 ________________

Name                                          Stmts   Miss  Cover
-----------------------------------------------------------------
bloc1_donnees/__init__.py                         0      0   100%
bloc1_donnees/api_donnees.py                     54      0   100%
bloc1_donnees/collecte.py                        78      5    94%
bloc1_donnees/collecte_base_senat.py             42      1    98%
bloc1_donnees/mettre_a_jour_base_senat.py       124      1    99%
bloc2_modele/__init__.py                          0      0   100%
bloc2_modele/api_modele.py                       44      1    98%
bloc2_modele/entrainer.py                        50      7    86%
bloc2_modele/preparer_texte.py                   18      0   100%
bloc2_modele/valider_le_modele.py                36      1    97%
bloc2_modele/verifier_les_donnees.py             45      1    98%
bloc2_service_ia/__init__.py                      0      0   100%
bloc2_service_ia/calculer_les_embeddings.py      56      1    98%
bloc2_service_ia/client_mistral.py              181      2    99%
bloc2_service_ia/configuration.py                42      0   100%
bloc2_service_ia/etiqueter.py                    45      1    98%
bloc2_service_ia/mesurer.py                     121      2    98%
bloc2_service_ia/repondre.py                    101      1    99%
bloc2_service_ia/valider.py                      34      1    97%
bloc2_service_ia/verifier_l_acces.py             40      1    98%
bloc3_application/__init__.py                     0      0   100%
bloc3_application/app.py                        201      0   100%
bloc3_application/comptes.py                     88      1    99%
bloc3_application/tri_des_donnees.py             28      1    96%
commun/__init__.py                                0      0   100%
commun/base_de_donnees.py                         4      0   100%
commun/blocage.py                                43      0   100%
commun/client_api_modele.py                      14      0   100%
commun/journal.py                                 4      0   100%
commun/securite.py                               44      0   100%
-----------------------------------------------------------------
TOTAL                                          1537     28    98%
Required test coverage of 80% reached. Total coverage: 98.18%
======================= 537 passed, 2 warnings in 38.80s =======================
```

Ce lancement a tourné sur le Python de la machine de GitHub :

```text
Using CPython 3.14.4 interpreter at: /usr/bin/python3
Installed 110 packages in 469ms
```

## 2. Les mêmes tests sur Python 3.13

Rien ne fixait la version de Python : les tests tournaient en 3.14, alors que
l'image Docker part de `python:3.13-slim`. Un fichier `.python-version`, qui
contient `3.13`, corrige cet écart. Le lancement 49276589812, sur la pull
request qui l'ajoute :

```text
Downloading cpython-3.13.18-linux-x86_64-gnu (download) (30.2MiB)
 Downloaded cpython-3.13.18-linux-x86_64-gnu (download)
Using CPython 3.13.18
Installed 110 packages in 1.16s
platform linux -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0
TOTAL                                          1557     28    98%
Required test coverage of 80% reached. Total coverage: 98.20%
======================= 537 passed, 2 warnings in 32.99s =======================
```

Les 537 tests réussissent aussi. Le nombre de lignes comptées par l'outil de
couverture n'est pas le même d'une version de Python à l'autre : 1 537 avec
Python 3.14, 1 557 avec Python 3.13. Dans les deux cas, 28 lignes ne sont pas
couvertes.

## 3. Sans base de données

Sur mon poste, sans `DATABASE_URL`, les tests qui demandent une vraie base
sont écartés :

```bash
uv run pytest -q -m "not integration"
```

```text
497 passed, 40 deselected, 2 warnings in 18.57s
```

Les 40 tests d'intégration, par fichier
(`uv run pytest --collect-only -q -m integration`) :

| Fichier | Tests |
|---|---:|
| `tests/test_base.py` | 17 |
| `tests/test_comptes_base.py` | 15 |
| `tests/test_repondre_base.py` | 5 |
| `tests/test_service_ia_base.py` | 3 |

## 4. Les tests, fichier par fichier

`uv run pytest --collect-only -q`, compté par fichier : 28 fichiers, 537 tests.

| Fichier | Tests |
|---|---:|
| `tests/test_administration.py` | 48 |
| `tests/test_api_donnees.py` | 17 |
| `tests/test_application.py` | 44 |
| `tests/test_base.py` | 17 |
| `tests/test_base_de_donnees.py` | 2 |
| `tests/test_blocage.py` | 24 |
| `tests/test_chaine_du_modele.py` | 19 |
| `tests/test_client_api_modele.py` | 5 |
| `tests/test_collecte.py` | 13 |
| `tests/test_collecte_base_senat.py` | 14 |
| `tests/test_comptes_base.py` | 15 |
| `tests/test_embeddings.py` | 25 |
| `tests/test_inscription.py` | 30 |
| `tests/test_journaux.py` | 9 |
| `tests/test_mettre_a_jour_base_senat.py` | 34 |
| `tests/test_modele.py` | 18 |
| `tests/test_openapi.py` | 3 |
| `tests/test_preparer_texte.py` | 19 |
| `tests/test_remaniement.py` | 8 |
| `tests/test_repondre.py` | 33 |
| `tests/test_repondre_base.py` | 5 |
| `tests/test_securite.py` | 23 |
| `tests/test_service_ia.py` | 57 |
| `tests/test_service_ia_acces.py` | 16 |
| `tests/test_service_ia_base.py` | 3 |
| `tests/test_service_ia_etiquetage.py` | 10 |
| `tests/test_service_ia_mesure.py` | 13 |
| `tests/test_tri_des_donnees.py` | 13 |

## 5. Un lancement refusé par la chaîne

Le 9 décembre, sur la pull request 12, le lancement 48277731435 a échoué. Un
fichier n'était pas mis en forme comme `ruff format` le demande. L'état des
trois jobs (`gh run view 48277731435`) :

```text
Style, sécurité et tests : failure
Construire l'image Docker : skipped
Publier l'image sur ghcr.io : skipped
```

La sortie de l'étape qui a échoué (`gh run view 48277731435 --log-failed`),
sans le détail des lignes à remettre en forme :

```text
All checks passed!
unformatted: File would be reformatted
    --> docs/executions/2026-12-09-installation-complete.md:1016:1
1 file would be reformatted, 79 files already formatted
##[error]Process completed with exit code 1.
```

La commande de cette étape est `uv run ruff check . && uv run ruff format --check .`.
Le job des tests s'est arrêté là. Les deux jobs suivants n'ont pas été
lancés : l'image n'a été ni construite ni publiée. J'ai remis le fichier en
forme, le lancement suivant (48277914434, une minute plus tard) est passé au
vert, et la pull request a été fusionnée le même jour.

## 6. La publication de l'image

Après la fusion dans `main`, le job « Publier l'image sur ghcr.io » du
lancement 49275746158 se connecte au registre avec le jeton du job, construit
l'image avec deux étiquettes, puis l'envoie :

```text
Login Succeeded
#13 0.305 Using CPython 3.13.18 interpreter at: /usr/local/bin/python3
#19 exporting manifest list sha256:925a0ce54712ba758265b079811ccbb6b006050658f3ed97d90779101d44788b done
#19 naming to ghcr.io/lougail/parlia-simple:latest done
#19 naming to ghcr.io/lougail/parlia-simple:eb62459892f24273f989c9838e2398066b7f1680 done
The push refers to repository [ghcr.io/lougail/parlia-simple]
eb62459892f24273f989c9838e2398066b7f1680: digest: sha256:925a0ce54712ba758265b079811ccbb6b006050658f3ed97d90779101d44788b size: 856
latest: digest: sha256:925a0ce54712ba758265b079811ccbb6b006050658f3ed97d90779101d44788b size: 856
```

Les versions étiquetées du paquet, le 14 décembre
(`gh api --paginate users/lougail/packages/container/parlia-simple/versions`) :
20 images, publiées du 8 au 14 décembre, chacune après un envoi sur `main`.
Chacune porte le commit qui l'a produite (ses sept premiers caractères sont
dans le tableau), et la dernière porte aussi `latest`. Le paquet est privé, comme le dépôt l'était ce jour-là.

| Étiquettes | Publiée le |
|---|---|
| eb62459, latest | 2026-12-14 |
| a6a0385 | 2026-12-14 |
| 1282b57 | 2026-12-14 |
| a7336f5 | 2026-12-11 |
| 0186bbf | 2026-12-11 |
| 3090bad | 2026-12-11 |
| 05b7fa1 | 2026-12-10 |
| 61388f7 | 2026-12-10 |
| b89780c | 2026-12-10 |
| bc34c22 | 2026-12-10 |
| 4ea05c8 | 2026-12-10 |
| b718988 | 2026-12-09 |
| 21a03b0 | 2026-12-09 |
| d41eb4d | 2026-12-09 |
| b1969f4 | 2026-12-09 |
| dd71b20 | 2026-12-09 |
| c91af00 | 2026-12-08 |
| 3755bc8 | 2026-12-08 |
| 429609b | 2026-12-08 |
| 30a9331 | 2026-12-08 |

## Ce qui n'est pas montré ici

- L'image publiée n'a pas encore été tirée du registre pour être lancée : la
  préproduction du 11 décembre a construit son image sur place
  (`docs/executions/2026-12-11-preproduction-azure.md`).
- Aucune règle de GitHub n'interdit de fusionner une pull request rouge. Le
  14 décembre, le dépôt était privé, sur un compte gratuit, et GitHub n'y
  proposait pas la protection de branche (`gh api repos/lougail/parlia-simple/branches/main/protection`
  répondait « Upgrade to GitHub Pro or make this repository public »). Il est
  public depuis le 15 décembre : la règle reste à activer. C'est moi qui
  attends le vert avant de fusionner.
