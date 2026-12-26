# Les requêtes SQL de ParlIA

Cette page explique les requêtes SQL principales du projet : ce que chacune
lit, ce qu'elle garde, les tables qu'elle relie, et ce qui la rend rapide.
Les requêtes des comptes, du tri des données, du contrôle des données, de la
comparaison aux réponses et du service d'IA suivent les mêmes règles. Elles se
lisent dans
`bloc3_application/comptes.py`, `bloc3_application/tri_des_donnees.py`,
`bloc2_modele/verifier_les_donnees.py`,
`bloc2_modele/comparer_aux_reponses.py` et `bloc2_service_ia/`.

Toutes les requêtes sont écrites à la main et envoyées à PostgreSQL par la
bibliothèque psycopg.

**Une règle de sécurité vaut pour toutes.** Une valeur qui vient de
l'extérieur (une référence, un email, un titre) n'est jamais collée dans le
texte de la requête. La requête contient un emplacement, `%s` ou `%(nom)s`, et
la valeur est envoyée à part. PostgreSQL ne peut donc pas la prendre pour du
SQL. C'est ce qui empêche une injection SQL.

## Les mots du SQL utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| `SELECT … FROM … WHERE` | Lire ces colonnes, dans cette table, pour les lignes qui remplissent cette condition |
| `AS` | Donner un autre nom à une colonne ou à une table, le temps de la requête |
| `::date` | Changer une date avec heure en date seule |
| `JOIN` | Relier deux tables. Une ligne sans correspondance dans l'autre table est écartée |
| `LEFT JOIN` | Relier deux tables en gardant toutes les lignes de la première, même sans correspondance |
| `ORDER BY` | Trier le résultat |
| `LIMIT` et `OFFSET` | Ne rendre que tant de lignes, après en avoir sauté tant |
| `ON CONFLICT` | Dire quoi faire quand la ligne à ajouter existe déjà |
| `EXCLUDED` | Dans un `ON CONFLICT`, la ligne qu'on voulait ajouter |
| `COALESCE(a, b)` | Rendre `a` s'il est rempli, sinon `b` |
| `RETURNING` | Rendre une colonne de la ligne qu'on vient d'écrire |
| Index | Une table des matières rangée dans un ordre choisi. Elle évite à PostgreSQL de lire toute la table |

## 1. La collecte

### Lire la base complète du Sénat

Fichier : `bloc1_donnees/requete_base_senat.sql`, lu par
`collecte_base_senat.py`.

La requête tourne dans `senat_source`, la copie de la base publiée par le
Sénat. Le script la lit sans jamais la modifier.

```sql
SELECT reference, titre, txtque AS texte, natquecod AS nature,
       datejodepot::date AS date_publication,
       mindepotlib AS ministere_depot, minreplib1 AS ministere_reponse,
       refquerappelee AS reference_rappelee,
       COALESCE('Erratum : ' || NULLIF(btrim(txterrrep), '') || E'\n\n', '') || btrim(txtrep)
           AS texte_reponse,
       datejorep::date AS date_reponse
FROM questions.tam_questions
LEFT JOIN questions.tam_reponses ON tam_reponses.idque = tam_questions.id
WHERE natquecod = 'QE'
  AND datejodepot >= '2017-01-01'
  AND reference IS NOT NULL
ORDER BY datejodepot, reference;
```

**Ce qu'elle lit.** 8 colonnes sur les 58 de la table des questions du
Sénat, et 3 de la table des réponses :

- la référence et le titre de la question ;
- son texte complet (`txtque`). C'est pour lui que cette source existe : le
  fichier CSV ne donne que le titre ;
- sa nature et sa date de publication ;
- le ministère du dépôt et celui qui a répondu ;
- la référence de la question rappelée (`refquerappelee`). Elle n'est remplie
  que pour une question de rappel, et sert au nettoyage à écarter ces
  questions (`docs/collecte-et-nettoyage.md`, « Les questions de rappel ») ;
- le texte de la réponse du ministre et sa date. Quand le Sénat a publié un
  erratum, il est placé avant le texte : il corrige la réponse sans la
  remplacer. La commande `bloc2_service_ia.repondre` s'en sert.

Chaque colonne prend, avec `AS`, le nom qu'elle a dans la table `question` de
ParlIA. Le script n'a donc rien à renommer. `::date` enlève l'heure, qui vaut
toujours minuit dans la base du Sénat.

**Ce qu'elle ne lit pas.** L'auteur de la question (matricule, nom, prénom,
circonscription) et son groupe politique. Le projet n'en a pas besoin, donc il
ne les collecte pas : c'est la règle de minimisation du RGPD. Un test vérifie
qu'aucune de ces colonnes n'entre dans le `SELECT`
(`tests/test_collecte_base_senat.py`).

Une limite reste : le texte d'une question commence par le nom de son auteur
(« M. X attire l'attention… »). C'est une donnée publique, celle d'un élu dans
sa fonction, publiée sous Licence Ouverte. Le texte est gardé tel que le Sénat
l'a publié, et l'API de données le rend tel quel avec une question demandée
seule. Le modèle, lui, ne lit pas cette formule d'ouverture
(`bloc2_modele/preparer_texte.py`).

**Ce qu'elle garde.** Trois conditions :

- `natquecod = 'QE'` : les questions écrites, celles que l'outil aide à
  adresser ;
- `datejodepot >= '2017-01-01'` : les questions depuis 2017. Avant, les
  ministères ont trop changé pour entrer dans les 24 périmètres d'aujourd'hui ;
- `reference IS NOT NULL` : les questions qui ont une référence, parce que
  c'est la clé de la table `question`.

**Une jointure.** `LEFT JOIN` relie chaque question à sa réponse, et garde
les questions qui n'en ont pas encore. Le 10 décembre 2026, une question
écrite depuis 2017 a au plus une ligne dans `tam_reponses` : la jointure ne
double aucune question. Le lien entre un ministère et son périmètre se fait
plus tard, dans la base de ParlIA.

**Le tri.** Par date, puis par référence. L'ordre est le même à chaque
collecte.

**Ce qui la rend rapide, et ce qui ne change rien.**

- La base du Sénat a déjà un index sur la date de dépôt (`ixi_datejodepot`),
  et PostgreSQL s'en sert. Mais, mesuré, **cet index ne fait pas gagner de
  temps** : 70 à 197 ms avec lui, 70 à 117 ms sans lui, sur trois essais
  chacun. La raison : la requête garde 53 505 lignes sur 294 837, presque une
  sur cinq. Quand on veut une si grande part d'une table, la lire en entier va
  aussi vite que passer par l'index.
- Le temps de la collecte (26 secondes le 9 décembre 2026) ne vient pas de
  cette requête. Il vient de l'écriture des questions, une par une, dans la
  base de ParlIA (`docs/executions/2026-12-09-base-du-jour.md`, section 7).
- Le script ne charge pas les 53 505 lignes d'un coup. Il les demande par lots
  de 5 000 : le résultat reste dans PostgreSQL, et la mémoire du script ne
  contient qu'un lot à la fois. Cela s'appelle un curseur côté serveur
  (`cursor(name=…)` dans le script).

### Ranger un ministère

Fonction `id_du_ministere()`, dans `bloc1_donnees/collecte.py`.

```sql
INSERT INTO ministere (nom, perimetre) VALUES (%s, %s)
ON CONFLICT (nom) DO UPDATE SET perimetre = EXCLUDED.perimetre
RETURNING id
```

Cette requête fait trois choses d'un coup :

- elle ajoute le ministère s'il est nouveau ;
- s'il existe déjà, elle met son périmètre à jour. C'est utile après une
  correction de `perimetres.csv` ;
- elle rend son identifiant (`RETURNING id`), dont le script a besoin pour
  ranger la question.

`ON CONFLICT (nom)` marche parce que la colonne `nom` est déclarée `UNIQUE` :
un même nom ne peut pas être rangé deux fois.

### Ranger une question

Fonction `charger()`, dans `bloc1_donnees/collecte.py`.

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

La même requête sert aux deux sources, le fichier CSV et la base du Sénat.

**Pas de doublon.** Avec `ON CONFLICT (reference)`, une question déjà rangée
n'est pas copiée une deuxième fois. On peut relancer la collecte sans risque.

**Une valeur vide n'efface jamais une valeur déjà là.** C'est le rôle de
`COALESCE(nouvelle, ancienne)` : la nouvelle valeur est prise si elle est
remplie, sinon l'ancienne reste. Deux exemples :

- le fichier CSV n'a pas le texte. Il n'efface donc pas le texte venu de la
  base du Sénat ;
- la base du Sénat n'a pas l'adresse de la page. Elle n'efface donc pas
  l'adresse venue du fichier CSV.

Quatre tests sur une vraie base le vérifient
(`test_le_fichier_csv_n_efface_pas_le_texte`,
`test_la_base_du_senat_n_efface_pas_une_reponse_deja_la`,
`test_l_adresse_du_fichier_csv_est_rangee_apres_la_base_du_senat`,
`test_la_base_du_senat_n_efface_pas_l_adresse_deja_la`).

**Seules trois colonnes changent.** Le ministère de réponse, le texte et
l'adresse. Le titre, la nature, la date et le ministère de dépôt gardent la
valeur de la première collecte.

**L'ordre des deux collectes compte.** Le ministère de réponse est la seule
colonne que les deux sources remplissent. Quand les deux ont une valeur, c'est
celle de la dernière collecte qui reste. On lance donc la base du Sénat
d'abord, puis le fichier CSV, qui est plus récent.

### Ranger une réponse

Fonction `ranger_la_reponse()`, dans `bloc1_donnees/collecte.py`, appelée par
`charger()` quand la ligne a un texte de réponse.

```sql
INSERT INTO reponse (reference, date_publication, texte)
VALUES (%s, %s, %s)
ON CONFLICT (reference) DO UPDATE
SET date_publication = COALESCE(EXCLUDED.date_publication, reponse.date_publication),
    texte = EXCLUDED.texte
```

La référence de la question est la clé de la réponse. Relancer la collecte
remplace donc la réponse, sans la copier deux fois. Une date vide n'efface pas
celle qui est déjà rangée (`COALESCE`). Le fichier CSV n'a pas de
réponse : il n'y touche pas.

## 2. L'API de données

Fichier : `bloc1_donnees/api_donnees.py`.

### Les questions les plus récentes

Constante `REQUETE_QUESTIONS`, pour la route `GET /questions`.

```sql
SELECT q.reference, q.titre, q.date_publication, m.nom AS ministere_reponse, m.perimetre
FROM question AS q
LEFT JOIN ministere AS m ON m.id = q.ministere_reponse_id
WHERE %(perimetre)s::text IS NULL OR m.perimetre = %(perimetre)s
ORDER BY q.date_publication DESC NULLS LAST, q.reference
LIMIT %(limite)s OFFSET %(decalage)s
```

**La jointure.** Elle relie chaque question au ministère qui lui a répondu.
C'est un `LEFT JOIN`, et pas un `JOIN`, pour garder les questions qui n'ont
pas encore de réponse.

**Le filtre facultatif.** La même requête sert avec ou sans périmètre :

- sans périmètre demandé, la première condition est vraie et toutes les
  questions passent ;
- avec un périmètre, seules les siennes passent.

**Le tri.** Les plus récentes d'abord. `NULLS LAST` met les questions sans
date à la fin. Des centaines de questions ont la même date : la référence les
départage, sinon deux pages pourraient rendre la même question.

**La page.** `LIMIT` donne le nombre de questions rendues : 20 par défaut, 100
au plus, contrôlé par FastAPI avant la requête. `OFFSET` saute les premières
lignes pour lire la page suivante. Au-delà de la fin, la liste est vide.

**Ce qui la rend rapide.** L'index `question_date_idx`, créé dans
`schema.sql`, est rangé dans le même ordre que le tri. PostgreSQL lit le début
de l'index et s'arrête, sans trier toute la table. Mesuré le 9 décembre 2026
sur 48 653 questions, pour 100 questions demandées et sur trois essais :
0,3 ms avec l'index, 20 à 27 ms sans
(`docs/executions/2026-12-09-base-du-jour.md`, section 7).

### Une question par sa référence

Constante `REQUETE_UNE_QUESTION`, pour la route `GET /questions/{reference}`.

```sql
SELECT q.reference, q.titre, q.texte, q.nature, q.date_publication, q.url,
       depot.nom AS ministere_depot, reponse.nom AS ministere_reponse, reponse.perimetre
FROM question AS q
LEFT JOIN ministere AS depot ON depot.id = q.ministere_depot_id
LEFT JOIN ministere AS reponse ON reponse.id = q.ministere_reponse_id
WHERE q.reference = %(reference)s
```

**Le texte.** C'est la seule requête de l'API qui lit la colonne `texte`. La
liste, elle, ne la lit pas : cent textes alourdiraient chaque page.

**Deux jointures vers la même table.** Une question a deux liens vers la table
`ministere` : celui du dépôt et celui de la réponse. Chaque jointure reçoit un
nom avec `AS` (`depot`, `reponse`), pour savoir quel ministère est lequel.

**Ce qui la rend rapide.** `reference` est la clé primaire de la table, et une
clé primaire a toujours un index. PostgreSQL trouve la question directement,
quelle que soit la taille de la table.

## 3. L'entraînement du modèle

Constante `REQUETE_EXEMPLES`, dans `bloc2_modele/entrainer.py`.

```sql
SELECT q.titre, q.texte, m.perimetre
FROM question AS q
JOIN ministere AS m ON m.id = q.ministere_reponse_id
WHERE q.nature = 'QE' AND m.perimetre IS NOT NULL
ORDER BY q.reference
```

**La jointure.** Cette fois c'est un `JOIN`. Une question sans réponse n'a
rien à apprendre au modèle, et la jointure l'écarte.

**Les filtres.**

- `q.nature = 'QE'` : les questions écrites seulement. Les questions orales,
  venues du fichier CSV, suivent un autre circuit ;
- `m.perimetre IS NOT NULL` : un ministère absent de `perimetres.csv` n'a pas
  de périmètre. Ses questions sont écartées.

**Pourquoi un tri.** L'entraînement met de côté 20 % des exemples pour le
test, par un tirage au hasard réglé pour être toujours le même
(`random_state=42`). Ce tirage choisit des positions dans la liste, pas des
questions. Il ne donne donc les mêmes questions que si la liste arrive dans le
même ordre.

Sans `ORDER BY`, PostgreSQL rend les lignes dans l'ordre où elles sont sur le
disque, et cet ordre change quand une collecte met des lignes à jour. Le
9 décembre, sur les mêmes données, le score au premier rang est passé de 0,741
à 0,734 après une collecte qui avait réécrit 20 000 lignes. Avec le tri, le
découpage ne bouge plus (`docs/executions/2026-12-09-base-du-jour.md`), et un
test sur une vraie base le vérifie (`tests/test_base.py`).

## 4. Le service d'IA : chercher les questions proches par le sens

Fichiers : `bloc2_service_ia/calculer_les_embeddings.py` et
`bloc2_service_ia/repondre.py`.

### Trouver les questions sans vecteur

```sql
SELECT question.reference, question.titre, question.texte
FROM question
JOIN reponse ON reponse.reference = question.reference
LEFT JOIN embedding_question
       ON embedding_question.reference = question.reference
      AND embedding_question.modele = %(modele)s
WHERE embedding_question.reference IS NULL
ORDER BY question.reference
LIMIT %(nombre)s
```

`JOIN reponse` garde les questions qui ont une réponse. `LEFT JOIN` avec
`IS NULL` garde celles qui n'ont pas encore de vecteur pour le modèle
d'aujourd'hui : c'est ce qui permet de relancer le calcul sans tout refaire.
Sans `--nombre`, la valeur est vide, et `LIMIT NULL` veut dire « sans limite ».

### Ranger un vecteur

```sql
INSERT INTO embedding_question (reference, modele, vecteur)
VALUES (%s, %s, %s)
ON CONFLICT (reference) DO UPDATE
SET modele = EXCLUDED.modele, vecteur = EXCLUDED.vecteur
```

Le vecteur arrive en octets : 1 024 nombres de 4 octets. Une question qui
avait le vecteur d'un ancien modèle prend le nouveau.

### Lire les vecteurs, puis les sources

```sql
SELECT reference, vecteur FROM embedding_question WHERE modele = %s ORDER BY reference
```

Tous les vecteurs du modèle d'aujourd'hui partent dans un tableau numpy. Le
classement se fait en Python, par un produit matrice-vecteur : PostgreSQL ne
calcule pas ici de similarité. Les cinq questions gardées sont ensuite lues
avec leur réponse :

```sql
SELECT question.reference, question.titre, question.date_publication, question.url,
       question.texte, reponse.date_publication, reponse.texte
FROM question
JOIN reponse ON reponse.reference = question.reference
WHERE question.reference = ANY(%s)
```

`ANY(%s)` reçoit la liste des cinq références en une seule valeur.

## 5. L'application

Dossier : `bloc3_application/`.

### Trouver un compte

Fonction `trouver_un_compte()`, dans `comptes.py`.

```sql
SELECT id, mot_de_passe_hache FROM utilisateur WHERE email = %s
```

L'email est mis en minuscules avant la requête. La colonne `email` est
déclarée `UNIQUE`, ce qui crée un index : la recherche est immédiate.

### Garder une prédiction

Fonction `enregistrer_la_prediction()`, dans `app.py`.

```sql
INSERT INTO prediction (utilisateur_id, titre, perimetre_propose, score)
SELECT id, %s, %s, %s FROM utilisateur WHERE email = %s
RETURNING id
```

`INSERT … SELECT` fait deux choses dans la même requête : trouver
l'identifiant de la personne par son email, et ranger la prédiction. Seul le
titre est gardé, jamais le texte de la question. `RETURNING id` rend le numéro
de la ligne : la page s'en sert pour enregistrer le choix.

### Garder le ministère retenu

Fonction `enregistrer_le_choix()`, dans `app.py`.

```sql
UPDATE prediction SET perimetre_choisi = %s
WHERE id = %s AND utilisateur_id = %s AND perimetre_choisi IS NULL
RETURNING perimetre_propose
```

Le `WHERE` protège deux choses. `utilisateur_id` empêche de répondre à la place
d'un autre compte. `perimetre_choisi IS NULL` n'accepte qu'un seul choix par
question. Si rien ne correspond, aucune ligne ne change et la page le dit.

Pour savoir si l'outil aide, on compte les choix gardés :

```sql
SELECT count(*) FILTER (WHERE perimetre_choisi = perimetre_propose) AS le_premier,
       count(*) FILTER (WHERE perimetre_choisi = 'Aucun des trois') AS aucun,
       count(perimetre_choisi) AS tous_les_choix
FROM prediction
```

### L'historique

Fonction `lire_l_historique()`, dans `app.py`.

```sql
SELECT p.titre, p.perimetre_propose, p.score, p.perimetre_choisi, p.cree_le
FROM prediction AS p
JOIN utilisateur AS u ON u.id = p.utilisateur_id
WHERE u.email = %s
ORDER BY p.cree_le DESC
LIMIT 10
```

La jointure retrouve la personne par son email. Le tri et la limite donnent
ses dix dernières questions.

## Les index, en résumé

| Index | Table | D'où il vient | À quoi il sert |
|---|---|---|---|
| `ixi_datejodepot` | `questions.tam_questions` (Sénat) | La base du Sénat | Lire les questions depuis 2017 dans l'ordre des dates. Mesuré : aucun gain de temps |
| `question_pkey` | `question` | La clé primaire | `GET /questions/{reference}`, et `ON CONFLICT (reference)` |
| `question_date_idx` | `question` | `schema.sql` | `GET /questions`, les plus récentes d'abord |
| `embedding_question_pkey` | `embedding_question` | La clé primaire | `ON CONFLICT (reference)` au calcul des vecteurs, et le `LEFT JOIN` qui trouve les questions sans vecteur |
| `reponse_pkey` | `reponse` | La clé primaire | `ON CONFLICT (reference)` à la collecte, et la jointure avec `question` |
| `ministere_nom_key` | `ministere` | `UNIQUE` sur `nom` | `ON CONFLICT (nom)` à la collecte |
| `prediction_pkey` | `prediction` | La clé primaire | Trouver la question dont on garde le choix |
| `utilisateur_email_key` | `utilisateur` | `UNIQUE` sur `email` | La connexion et l'historique |

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de
titres sans saut de niveau. Il n'a pas de figure : les commandes et les
sorties sont en texte. Les tableaux ont une ligne d'en-tête et aucune
cellule fusionnée. Aucune information n'est portée par la couleur seule.
Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en
français et titre renseigné. Recommandations suivies : Atalan, guides
AcceDe pour les documents bureautiques et PDF accessibles ; association
Valentin Haüy, recommandations pour la rédaction de documents accessibles.
