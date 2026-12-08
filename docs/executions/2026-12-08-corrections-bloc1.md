# Essai du 8 décembre 2026 · Les corrections du bloc 1

Cinq sorties, chacune précédée de sa commande. Elles prouvent des phrases de
`docs/collecte-et-nettoyage.md`, de `docs/modele-de-donnees.md` et de
`docs/rgpd.md`.

Les commandes sont lancées à la racine d'un clone neuf du dépôt, après
`uv sync --frozen`. Les sections 4 et 5 utilisent une base jetable :
postgres:18-alpine sur le port 5547, avec les tables de `schema.sql` et de
`schema_application.sql`, sans aucune vraie donnée. `psql` y est lancé dans
le conteneur (`docker exec <conteneur> psql -U parlia -d parlia`), et
`DATABASE_URL` désigne cette base. Dans la section 5, `<clone>` remplace le
chemin du clone sur le poste.

## 1. La collecte quand l'API de data.gouv.fr ne répond pas

L'adresse de l'API est remplacée par une adresse où rien n'écoute (le port 9
du poste). La collecte s'arrête à l'étape 1, écrit l'erreur dans le journal et
rend le code de sortie 1. Elle n'a pas besoin de la base : elle n'y arrive pas.

```
$ uv run python -c "from bloc1_donnees import collecte; collecte.URL_API_DATAGOUV = 'http://127.0.0.1:9/'; collecte.main()"; echo "code de sortie : $?"
2026-12-08 15:59:41,858 ERROR collecte Le réseau ne répond pas : HTTPConnectionPool(host='127.0.0.1', port=9): Max retries exceeded with url: / (Caused by NewConnectionError("HTTPConnection(host='127.0.0.1', port=9): Failed to establish a new connection: [Errno 61] Connection refused"))
code de sortie : 1
```

Le test qui le vérifie sans réseau : `tests/test_collecte.py`,
`test_main_quand_le_reseau_tombe`.

## 2. Les colonnes du fichier CSV du Sénat

Le fichier est celui que la collecte lit, trouvé par l'API de data.gouv.fr
(`https://data.senat.fr/data/questions/questions-depuis-un-an.csv`). Il est lu
en mémoire, sans être écrit sur le disque. Seuls les noms des colonnes sont
affichés.

```
$ uv run python -c "from bloc1_donnees import collecte; tableau = collecte.telecharger(collecte.trouver_url_du_fichier()); print(len(tableau.columns), 'colonnes'); print(' ; '.join(tableau.columns))"
21 colonnes
Sort ; Nature ; Numéro ; Référence ; Titre ; Nom ; Prénom ; Civilité ; Circonscription ; Groupe ; Type Appartenance ; Date de publication JO ; Ministère de dépôt ; Date de transmission ; Ministère de transmission ; Ministère de réponse ; Date de réponse JO ; Référence de la question rappelée ; Thème(s) ; Thème QC ; URL Question
```

Le fichier a 21 colonnes. La collecte en garde 7 (`COLONNES`, dans
`bloc1_donnees/collecte.py`) : Référence, Titre, Nature, Date de publication
JO, Ministère de dépôt, Ministère de réponse et URL Question.

## 3. Les colonnes de la table `questions.tam_questions` du Sénat

Le dump du Sénat (`questions.sql`, état du 10 septembre 2026, le même que dans
`docs/executions/2026-12-08-base-senat-et-modele.md` : 982 830 140 octets,
soit 937 Mo en comptant 1 024 par 1 024) n'est pas restauré : la commande lit dans le fichier la
définition de la table, de `CREATE TABLE tam_questions (` jusqu'à `);`, et
compte ses lignes, sans la première, la dernière et la ligne `CONSTRAINT`. Il
reste une ligne par colonne. La commande est lancée dans le dossier du dump,
qui n'est pas dans le dépôt.

```
$ wc -c < questions.sql
 982830140

$ LC_ALL=C sed -n '/^CREATE TABLE tam_questions (/,/^);/p' questions.sql | grep -c -v -e '^CREATE TABLE' -e 'CONSTRAINT' -e '^);'
58
```

La table a 58 colonnes. La requête de `bloc1_donnees/requete_base_senat.sql`
en lit 7.

## 4. Retirer une question qui a une proposition du service d'IA

La table `proposition_service_ia` renvoie à `question` par une clé étrangère
sans `ON DELETE CASCADE`. PostgreSQL refuse donc d'effacer la question tant
que sa proposition existe. Dans l'ordre, la proposition puis la question :
les deux partent.

```
$ psql -c "INSERT INTO question (reference, titre, nature) VALUES ('SEQESSAI1', 'Essai de retrait', 'QE')"
INSERT 0 1

$ psql -c "INSERT INTO proposition_service_ia (reference, portefeuille, modele, version_consigne) VALUES ('SEQESSAI1', 'Culture', 'mistral-small-2603', 'consigne-v1')"
INSERT 0 1

$ psql -c "DELETE FROM question WHERE reference = 'SEQESSAI1'"
ERROR:  update or delete on table "question" violates foreign key constraint "proposition_service_ia_reference_fkey" on table "proposition_service_ia"
DETAIL:  Key (reference)=(SEQESSAI1) is still referenced from table "proposition_service_ia".

$ psql -c "DELETE FROM proposition_service_ia WHERE reference = 'SEQESSAI1'" -c "DELETE FROM question WHERE reference = 'SEQESSAI1'"
DELETE 1
DELETE 1

$ psql -c "SELECT count(*) FROM question WHERE reference = 'SEQESSAI1'"
 count 
-------
     0
(1 row)
```

## 5. Les tests de la collecte sur une vraie base

Deux tests sont nouveaux : l'adresse de la page est rangée quand le fichier
CSV passe après la base du Sénat, et elle n'est pas effacée dans l'ordre
inverse. Le premier test compte maintenant les lignes de la table `question`
après deux chargements du même tableau.

```
$ uv run pytest tests/test_base.py -v
============================= test session starts ==============================
platform darwin -- Python 3.13.12, pytest-9.2.0, pluggy-1.7.0 -- <clone>/.venv/bin/python
rootdir: <clone>
configfile: pyproject.toml
plugins: cov-7.1.0, platformdirs-4.14.9, anyio-4.16.0
collecting ... collected 11 items

tests/test_base.py::test_charger_puis_relire PASSED                      [  9%]
tests/test_base.py::test_le_perimetre_se_remplit_quand_on_relance_la_collecte PASSED [ 18%]
tests/test_base.py::test_collecter_la_base_du_senat PASSED               [ 27%]
tests/test_base.py::test_le_fichier_csv_n_efface_pas_le_texte PASSED     [ 36%]
tests/test_base.py::test_la_base_du_senat_n_efface_pas_une_reponse_deja_la PASSED [ 45%]
tests/test_base.py::test_l_adresse_du_fichier_csv_est_rangee_apres_la_base_du_senat PASSED [ 54%]
tests/test_base.py::test_la_base_du_senat_n_efface_pas_l_adresse_deja_la PASSED [ 63%]
tests/test_base.py::test_lire_les_mesures_du_controle_des_donnees PASSED [ 72%]
tests/test_base.py::test_compte_puis_historique PASSED                   [ 81%]
tests/test_base.py::test_le_tri_du_mois_efface_seulement_l_historique_ancien PASSED [ 90%]
tests/test_base.py::test_effacer_un_compte_efface_aussi_son_historique PASSED [100%]

============================== 11 passed in 4.08s ==============================
```

Sans la correction de `charger()`, le premier des deux nouveaux tests échoue :
l'adresse reste vide. Cet essai a été fait avant d'enregistrer la correction,
avec `charger()` dans son état d'avant, sans la ligne
`url = COALESCE(EXCLUDED.url, question.url)`. Pour le rejouer : retirer cette
ligne, lancer les tests, puis la remettre avec
`git checkout -- bloc1_donnees/collecte.py`. Un extrait de la sortie :

```
$ uv run pytest -q tests/test_base.py
>       assert adresse_en_base() == ADRESSE_DE_TEST
E       AssertionError: assert None == 'https://www.senat.fr/questions/base/2099/qSEQTEST3.html'
FAILED tests/test_base.py::test_l_adresse_du_fichier_csv_est_rangee_apres_la_base_du_senat
1 failed, 10 passed in 4.10s
```
