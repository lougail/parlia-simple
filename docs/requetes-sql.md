# Les requêtes SQL de ParlIA

Toutes les requêtes du projet sont écrites à la main, en SQL, et passées à
PostgreSQL par psycopg. Les valeurs venues de l'extérieur (une référence, un
email, un titre) ne sont jamais collées dans le texte de la requête : elles
passent en paramètre (`%s` ou `%(nom)s`). PostgreSQL les reçoit à part, ce qui
empêche une injection SQL.

Cette page dit, pour chaque requête, ce qu'elle sélectionne, ce qu'elle filtre,
ce qu'elle joint, et comment elle reste rapide. Les plans d'exécution cités
sont dans `docs/executions/2026-12-08-base-senat-et-modele.md`.

## 1. La collecte

### Lire la base complète du Sénat — `bloc1_donnees/requete_base_senat.sql`

Lue par `collecte_base_senat.py`, dans la base `senat_source` (le dump du
Sénat restauré, qu'on lit sans jamais le modifier).

```sql
SELECT reference, titre, txtque AS texte, natquecod AS nature,
       datejodepot::date AS date_publication,
       mindepotlib AS ministere_depot, minreplib1 AS ministere_reponse,
       refquerappelee AS reference_rappelee
FROM questions.tam_questions
WHERE natquecod = 'QE'
  AND datejodepot >= '2017-01-01'
  AND reference IS NOT NULL
ORDER BY datejodepot, reference;
```

- **Sélection** : 8 colonnes sur 58. Le texte complet (`txtque`) est la raison
  d'être de cette source. Chaque colonne prend le nom qu'elle a dans la table
  `question` de ParlIA (`AS`), pour que le script range les lignes sans les
  renommer. `::date` enlève l'heure, toujours à minuit dans le dump.
  `refquerappelee` n'est remplie que pour une question de rappel : le
  nettoyage écarte ces questions, puis la colonne
  (`docs/collecte-et-nettoyage.md`, « Les questions de rappel »).
- **Ce qui n'est pas sélectionné** : l'auteur (matricule, nom, prénom,
  circonscription…) et son groupe politique. Le projet n'en a pas besoin : il
  ne collecte pas ces colonnes (RGPD, minimisation). Un test
  (`tests/test_collecte_base_senat.py`) vérifie qu'aucune n'entre dans le
  `SELECT`. Le texte, lui, commence par le nom de son auteur (« M. X attire
  l'attention… ») : c'est une donnée publique, celle d'un élu dans sa fonction,
  publiée sous Licence Ouverte. Elle est gardée en base telle que le Sénat l'a
  publiée, mais l'API de données ne rend pas le texte, et le modèle ne lit pas
  la formule qui la contient (`bloc2_modele/preparer_texte.py`).
- **Filtres** : les questions écrites (`QE`), celles que l'outil aide à
  adresser ; depuis 2017, car avant, les ministères ont trop changé pour entrer
  dans les 24 périmètres d'aujourd'hui ; avec une référence, car c'est la
  clé de la table `question`.
- **Pas de jointure** : tout est dans `tam_questions`. Le rattachement d'un
  ministère à son périmètre se fait ensuite, dans la base de ParlIA.
- **Tri** : par date puis référence, un ordre stable d'une collecte à l'autre.
- **Optimisation** :
  - la base du Sénat a un index sur `datejodepot` (`ixi_datejodepot`).
    PostgreSQL s'en sert : il lit les questions depuis 2017 dans l'ordre de
    l'index, et n'a plus qu'à trier par référence à l'intérieur d'une même
    date (« Incremental Sort »). **Mesuré, l'index ne fait pas gagner de
    temps** : trois essais avec, 70 à 197 ms ; trois sans, 70 à 117 ms (le
    premier essai de chaque série est le plus lent, le cache se remplit). La
    requête rend 53 505 lignes sur 294 837, presque une sur cinq : sans
    l'index, PostgreSQL lit toute la table en parallèle, aussi vite. Le temps
    de la collecte (26 secondes le 9 décembre 2026) est dans l'écriture des
    questions une par une, pas dans cette requête
    (`docs/executions/2026-12-09-base-du-jour.md`, section 7) ;
  - le script lit le résultat avec un **curseur nommé**, par lots de 5 000 :
    le résultat reste dans PostgreSQL, et la mémoire du script ne garde qu'un
    lot à la fois.

### Ranger un ministère — `id_du_ministere()` dans `bloc1_donnees/collecte.py`

```sql
INSERT INTO ministere (nom, perimetre) VALUES (%s, %s)
ON CONFLICT (nom) DO UPDATE SET perimetre = EXCLUDED.perimetre
RETURNING id
```

- Une seule requête fait trois choses : ajouter le ministère s'il est nouveau,
  mettre à jour son périmètre s'il existe déjà (après une mise à jour de
  `perimetres.csv`), et rendre son identifiant.
- `ON CONFLICT (nom)` s'appuie sur la contrainte `UNIQUE` de `nom` : un même
  nom n'est jamais rangé deux fois.

### Ranger une question — `charger()` dans `bloc1_donnees/collecte.py`

```sql
INSERT INTO question (reference, titre, nature, date_publication,
                      ministere_depot_id, ministere_reponse_id, url, texte)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (reference) DO UPDATE
SET ministere_reponse_id = COALESCE(EXCLUDED.ministere_reponse_id,
                                    question.ministere_reponse_id),
    texte = COALESCE(EXCLUDED.texte, question.texte),
    url = COALESCE(EXCLUDED.url, question.url)
```

- La même requête sert aux deux sources (le fichier CSV et la base du Sénat).
- `ON CONFLICT (reference)` : une question déjà en base n'est pas copiée une
  deuxième fois. On relance la collecte sans risque.
- `COALESCE(nouveau, ancien)` rend la nouvelle valeur si elle existe, sinon
  l'ancienne. La règle : une valeur vide n'efface jamais une valeur déjà là.
  Le fichier CSV n'a pas de texte : il n'efface pas celui venu de la base du
  Sénat. Le dump, qui n'a ni l'adresse de la page ni une réponse arrivée après
  lui, ne les efface pas. Quatre tests d'intégration le vérifient
  (`test_le_fichier_csv_n_efface_pas_le_texte`,
  `test_la_base_du_senat_n_efface_pas_une_reponse_deja_la`,
  `test_l_adresse_du_fichier_csv_est_rangee_apres_la_base_du_senat`,
  `test_la_base_du_senat_n_efface_pas_l_adresse_deja_la`).
- Seules ces trois colonnes sont mises à jour : le titre, la nature, la date et
  le ministère de dépôt gardent la valeur de la première collecte.
- Le ministère de réponse est la seule des trois que les deux sources
  remplissent. Quand les deux ont une valeur, celle de la dernière collecte
  reste. C'est pourquoi on lance la base du Sénat d'abord, puis le fichier
  CSV, plus récent.

## 2. L'API de données — `bloc1_donnees/api_donnees.py`

### Les questions les plus récentes — `REQUETE_QUESTIONS`

```sql
SELECT q.reference, q.titre, q.date_publication, m.nom AS ministere_reponse, m.perimetre
FROM question AS q
LEFT JOIN ministere AS m ON m.id = q.ministere_reponse_id
WHERE %(perimetre)s::text IS NULL OR m.perimetre = %(perimetre)s
ORDER BY q.date_publication DESC NULLS LAST, q.reference
LIMIT %(limite)s OFFSET %(decalage)s
```

- **Jointure** : `LEFT JOIN`, et pas `JOIN`, pour garder les questions qui
  n'ont pas encore de réponse (leur ministère de réponse est vide).
- **Filtre facultatif** : sans périmètre demandé, la première condition est
  vraie et toutes les questions passent ; avec un périmètre, seules les
  siennes. Une seule requête pour les deux cas.
- **Tri, limite et décalage** : les plus récentes d'abord, les dates vides à
  la fin ; 20 par défaut, 100 au plus (contrôlé par FastAPI avant la
  requête). Des centaines de questions partagent la même date : la
  référence départage, sinon deux pages pourraient rendre la même question.
  `OFFSET` saute les `decalage` premières lignes, pour lire la suite ; au-delà
  de la fin, la liste est vide.
- **Optimisation** : l'index `question_date_idx` (dans `schema.sql`) est
  rangé exactement dans l'ordre du tri (`date_publication DESC NULLS LAST`).
  PostgreSQL lit les premières lignes de l'index et s'arrête, sans trier
  toute la table ; la référence ne départage que les questions d'une même
  date. Mesuré le 9 décembre 2026 sur 48 653 questions, 100 questions
  demandées, trois essais : 0,3 ms avec l'index, 20 à 27 ms sans
  (`docs/executions/2026-12-09-base-du-jour.md`, section 7).

### Une question par sa référence — `REQUETE_UNE_QUESTION`

```sql
SELECT q.reference, q.titre, q.nature, q.date_publication, q.url,
       depot.nom AS ministere_depot, reponse.nom AS ministere_reponse, reponse.perimetre
FROM question AS q
LEFT JOIN ministere AS depot ON depot.id = q.ministere_depot_id
LEFT JOIN ministere AS reponse ON reponse.id = q.ministere_reponse_id
WHERE q.reference = %(reference)s
```

- **Deux jointures sur la même table** : une question a deux liens vers
  `ministere` (le dépôt et la réponse). Chaque jointure a son alias (`depot`,
  `reponse`) pour qu'on sache quel nom est lequel.
- **Optimisation** : `reference` est la clé primaire, donc indexée. La
  recherche lit une ligne de l'index, quelle que soit la taille de la table.

## 3. L'entraînement — `REQUETE_EXEMPLES` dans `bloc2_modele/entrainer.py`

```sql
SELECT q.titre, q.texte, m.perimetre
FROM question AS q
JOIN ministere AS m ON m.id = q.ministere_reponse_id
WHERE q.nature = 'QE' AND m.perimetre IS NOT NULL
ORDER BY q.reference
```

- **Jointure** : `JOIN` (interne), cette fois : une question sans réponse n'a
  rien à apprendre au modèle, la jointure l'écarte.
- **Filtres** : les questions écrites seulement (`QE`) : les questions orales,
  venues du fichier CSV, ont un autre circuit. Un ministère sans périmètre
  (absent de `perimetres.csv`) n'a pas d'étiquette stable ; ses questions sont
  écartées.
- **Un tri, pas de limite** : l'entraînement lit tous les exemples, une fois,
  triés par référence. Le découpage en 80 % / 20 % est fait ensuite, en
  Python, par un tirage au hasard réglé (`random_state=42`). Ce tirage choisit
  des positions dans la liste : sans `ORDER BY`, PostgreSQL rend les lignes
  dans l'ordre où elles sont sur le disque, qui change quand une collecte met
  des lignes à jour, et le même réglage tirait d'autres questions (le 9
  décembre, 0,741 puis 0,734 au premier rang sur les mêmes données, après
  20 000 lignes réécrites). Le tri rend le découpage stable ;
  la preuve, deux entraînements avant et après un changement d'ordre sur le
  disque : `docs/executions/2026-12-09-base-du-jour.md`. Un test sur une vraie
  base le vérifie (`tests/test_base.py`).

## 4. L'application — `bloc3_application/`

### Trouver un compte — `trouver_un_compte()` dans `comptes.py`

```sql
SELECT id, mot_de_passe_hache FROM utilisateur WHERE email = %s
```

L'email est mis en minuscules avant la requête. La contrainte `UNIQUE` de
`email` crée un index : la recherche est immédiate.

### Garder une prédiction — `enregistrer_la_prediction()` dans `app.py`

```sql
INSERT INTO prediction (utilisateur_id, titre, perimetre_propose, score)
SELECT id, %s, %s, %s FROM utilisateur WHERE email = %s
```

`INSERT … SELECT` trouve l'identifiant de la personne et range la prédiction
dans la même requête. Seul le titre est gardé, jamais le texte de la question.

### L'historique — `lire_l_historique()` dans `app.py`

```sql
SELECT p.titre, p.perimetre_propose, p.score, p.cree_le
FROM prediction AS p
JOIN utilisateur AS u ON u.id = p.utilisateur_id
WHERE u.email = %s
ORDER BY p.cree_le DESC
LIMIT 10
```

La jointure retrouve la personne par son email ; le tri et la limite donnent
ses dix dernières questions.

## Les index, en résumé

| Index | Table | Défini par | Sert à |
|---|---|---|---|
| `ixi_datejodepot` | `questions.tam_questions` (Sénat) | le dump du Sénat | lire les questions depuis 2017 dans l'ordre des dates ; mesuré, aucun gain de temps (une ligne sur cinq est lue) |
| `question_pkey` | `question` | la clé primaire | `/questions/{reference}`, et `ON CONFLICT (reference)` |
| `question_date_idx` | `question` | `schema.sql` | `/questions`, les plus récentes d'abord |
| `ministere_nom_key` | `ministere` | `UNIQUE` sur `nom` | `ON CONFLICT (nom)` à la collecte |
| `utilisateur_email_key` | `utilisateur` | `UNIQUE` sur `email` | la connexion et l'historique |
