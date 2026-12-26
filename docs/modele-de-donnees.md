# Le modèle de données de ParlIA

Cette page décrit les données de ParlIA avec la méthode Merise. Elle les
présente à trois niveaux :

1. le **modèle conceptuel** (MCD) : les entités, leurs associations et leurs
   cardinalités, sans penser à la base ;
2. le **modèle logique** (MLD) : les mêmes données en tables, avec leurs clés ;
3. le **modèle physique** (MPD) : les tables telles que PostgreSQL les crée,
   dans `bloc1_donnees/schema.sql` et `bloc3_application/schema_application.sql`.
   Ces deux fichiers sont écrits en SQL, le langage des bases de données.

Il y a six entités, toutes dans la même base PostgreSQL :

- les trois premières servent les questions et les réponses des ministres (bloc 1) ;
- la quatrième sert les propositions du service d'IA du marché (bloc 2,
  `docs/service-ia.md`) ;
- les deux dernières servent l'application (bloc 3).

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Merise | Une méthode française pour décrire des données, du plus abstrait à la base réelle |
| Entité | Une chose dont on garde des informations : un ministère, une question, un compte |
| Propriété | Une information gardée sur une entité, par exemple le titre d'une question |
| Identifiant | La propriété qui distingue une occurrence de toutes les autres |
| Association | Un lien entre deux entités, par exemple « une question est déposée auprès d'un ministère » |
| Cardinalité | Combien de fois, au moins et au plus, une occurrence participe à une association |
| Clé primaire | La colonne qui désigne une ligne de façon unique dans une table |
| Clé étrangère | Une colonne qui renvoie à la clé primaire d'une autre table |
| Contrainte | Une règle que PostgreSQL fait respecter : obligatoire, unique, valeurs permises |
| `SERIAL` | Un nombre entier que PostgreSQL donne tout seul, 1, 2, 3… |
| `TEXT`, `DATE`, `INTEGER`, `REAL`, `TIMESTAMPTZ` | Du texte, une date, un nombre entier, un nombre à virgule, une date avec heure et fuseau |
| `ON DELETE CASCADE` | Effacer une ligne efface aussi les lignes qui renvoient à elle |
| `CHECK` | Une condition que chaque valeur de la colonne doit remplir |
| Index | Une table des matières rangée dans un ordre choisi. Elle évite à PostgreSQL de lire toute la table |

## Le modèle conceptuel (MCD)

### Les entités

| Entité | Ce qu'elle représente | Identifiant | Propriétés |
|---|---|---|---|
| MINISTERE | Un ministère, sous le nom publié par le Sénat | id | nom, perimetre (le périmètre stable, par exemple « Intérieur ») |
| QUESTION | Une question parlementaire publiée par le Sénat | reference (par exemple SEQ26111083G) | titre, nature, date_publication, url, texte |
| REPONSE | La réponse publiée par le ministre à une question écrite | reference (celle de la question) | date_publication, texte |
| PROPOSITION_SERVICE_IA | Le périmètre que le service d'IA propose pour une question écrite sans réponse, et la décision de la personne qui la relit | id | perimetre, modele, version_consigne, propose_le, statut (« à valider », « validée » ou « refusée »), decide_le |
| UTILISATEUR | Un compte de l'application | id | email, mot_de_passe_hache, role (« utilisateur » ou « administrateur ») |
| PREDICTION | Une question posée dans l'application, le premier ministère proposé et celui que la personne retient | id | titre, perimetre_propose, score, perimetre_choisi, cree_le |

### Les associations et leurs cardinalités

**Comment lire une cardinalité.** Elle s'écrit « minimum,maximum » :

- « 0,1 » veut dire « zéro ou une fois » ;
- « 1,1 » veut dire « exactement une fois » ;
- « 0,n » veut dire « zéro ou plusieurs fois ».

| Association | Entités | Cardinalité côté gauche | Cardinalité côté droit | En une phrase |
|---|---|---|---|---|
| DÉPOSER | QUESTION — MINISTERE | QUESTION : 0,1 | MINISTERE : 0,n | Une question est déposée auprès d'au plus un ministère ; un ministère reçoit zéro ou plusieurs questions |
| RÉPONDRE | QUESTION — MINISTERE | QUESTION : 0,1 | MINISTERE : 0,n | Une question reçoit sa réponse d'au plus un ministère, parfois un autre que celui du dépôt ; un ministère répond à zéro ou plusieurs questions |
| RECEVOIR | REPONSE — QUESTION | REPONSE : 1,1 | QUESTION : 0,1 | Une réponse répond à exactement une question ; une question a zéro ou une réponse |
| CONCERNER | PROPOSITION_SERVICE_IA — QUESTION | PROPOSITION_SERVICE_IA : 1,1 | QUESTION : 0,1 | Une proposition concerne exactement une question ; une question a zéro ou une proposition |
| POSER | PREDICTION — UTILISATEUR | PREDICTION : 1,1 | UTILISATEUR : 0,n | Une prédiction appartient à exactement un compte ; un compte a posé zéro ou plusieurs questions |

**Pourquoi « 0,1 » côté QUESTION dans DÉPOSER et RÉPONDRE.** Une question
sans réponse n'a pas encore de ministère qui répond. Dans la base d'essai du
8 décembre, c'est le cas de 2 332 questions sur 5 229
(`docs/executions/2026-12-08-exemples-api.md`). Pour le dépôt, la collecte
range une case vide comme une valeur absente. Le schéma accepte donc un
ministère de dépôt vide, même si, dans cet essai, il est toujours rempli.

**Pourquoi « 0,1 » côté QUESTION dans RECEVOIR.** Le 10 décembre 2026, dans
la base du Sénat, une question écrite depuis 2017 a au plus une réponse : 31 647
en ont une, 14 975 n'en ont pas encore. Un erratum n'est pas une deuxième
réponse : le Sénat le range sur la même ligne, et la collecte le place avant
le texte (`docs/executions/2026-12-10-recherche-des-questions-proches.md`).

**Pourquoi « 1,1 » côté PROPOSITION_SERVICE_IA.** Une proposition n'existe
pas sans la question qu'elle concerne.

**Pourquoi « 0,1 » de l'autre côté.** Seules les questions écrites sans
réponse passées par `bloc2_service_ia/etiqueter.py` ont une proposition. Une
question n'en a jamais deux. Une proposition refusée n'est pas refaite
(`docs/service-ia.md`).

**Pourquoi « 1,1 » côté PREDICTION.** Une prédiction n'existe pas sans le
compte qui l'a demandée. Effacer le compte efface ses prédictions.

### Le schéma

```mermaid
flowchart LR
    QUESTION["<b>QUESTION</b><br><u>reference</u><br>titre<br>nature<br>date_publication<br>url<br>texte"]
    MINISTERE["<b>MINISTERE</b><br><u>id</u><br>nom<br>perimetre"]
    DEPOSER(["DÉPOSER"])
    REPONDRE(["RÉPONDRE"])
    REPONSE["<b>REPONSE</b><br><u>reference</u><br>date_publication<br>texte"]
    RECEVOIR(["RECEVOIR"])
    PROPOSITION["<b>PROPOSITION_SERVICE_IA</b><br><u>id</u><br>perimetre<br>modele<br>version_consigne<br>propose_le<br>statut<br>decide_le"]
    CONCERNER(["CONCERNER"])
    UTILISATEUR["<b>UTILISATEUR</b><br><u>id</u><br>email<br>mot_de_passe_hache<br>role"]
    PREDICTION["<b>PREDICTION</b><br><u>id</u><br>titre<br>perimetre_propose<br>score<br>perimetre_choisi<br>cree_le"]
    POSER(["POSER"])

    QUESTION ---|"0,1"| DEPOSER
    DEPOSER ---|"0,n"| MINISTERE
    QUESTION ---|"0,1"| REPONDRE
    REPONDRE ---|"0,n"| MINISTERE
    REPONSE ---|"1,1"| RECEVOIR
    RECEVOIR ---|"0,1"| QUESTION
    PROPOSITION ---|"1,1"| CONCERNER
    CONCERNER ---|"0,1"| QUESTION
    PREDICTION ---|"1,1"| POSER
    POSER ---|"0,n"| UTILISATEUR
```

Le schéma en texte. Les rectangles sont les entités : leur identifiant est
souligné, puis viennent leurs propriétés. Les formes arrondies sont les
associations.

- QUESTION est reliée deux fois à MINISTERE, par DÉPOSER et par RÉPONDRE,
  avec « 0,1 » côté QUESTION et « 0,n » côté MINISTERE.
- REPONSE est reliée à QUESTION par RECEVOIR, avec « 1,1 » côté REPONSE et
  « 0,1 » côté QUESTION.
- PROPOSITION_SERVICE_IA est reliée à QUESTION par CONCERNER, avec « 1,1 »
  côté PROPOSITION_SERVICE_IA et « 0,1 » côté QUESTION.
- PREDICTION est reliée à UTILISATEUR par POSER, avec « 1,1 » côté
  PREDICTION et « 0,n » côté UTILISATEUR.
- Les deux groupes, celui des questions et celui de l'application, ne sont
  pas reliés entre eux.

### Les choix de modélisation

**Le périmètre est une propriété de MINISTERE, pas une entité.** Un périmètre
est un ministère d'aujourd'hui avec tous ses anciens noms. Il n'a pas d'autre
propriété que son nom. Il vient de `perimetres.csv`, qui range les 195 noms
de ministères connus depuis 2017 dans 24 périmètres. Un périmètre vide veut
dire que le nom manque dans `perimetres.csv` (l'incident du remaniement,
`docs/incidents/2026-12-remaniement.md`).

**PREDICTION n'est reliée ni à QUESTION ni à MINISTERE.** La question posée
dans l'application n'est pas encore publiée : elle n'a pas de référence. Le
périmètre proposé est gardé en texte, tel que le modèle l'a rendu.

**PROPOSITION_SERVICE_IA n'est pas reliée à MINISTERE.** Le service propose
un périmètre, pas un ministère. Le périmètre est donc gardé en texte, comme
dans PREDICTION. La personne qui décide n'est pas gardée non plus :
seulement la décision et sa date.

**La réponse est une table à part, pas une colonne de QUESTION.** Un tiers
des questions n'a pas encore de réponse, et une réponse a sa propre date. La
table `question` reste ainsi celle que lisent l'API de données et le modèle,
et la table `reponse` ne sert qu'à répondre à une question (`repondre.py`),
depuis la commande ou depuis la page « Interroger les réponses ».

**Le vecteur d'une question n'est pas une entité.** La table
`embedding_question` est un rangement technique : elle garde, pour chaque
question qui a une réponse, le vecteur calculé par Mistral
(`bloc2_service_ia/calculer_les_embeddings.py`), avec le nom du modèle. Elle
n'apparaît donc pas dans le MCD. Sa clé primaire est la référence de la
question, qui est aussi une clé étrangère vers `question`.

**L'auteur de la question n'est pas une entité.** Le projet ne le collecte
pas (`docs/rgpd.md`).

## Le modèle logique (MLD)

**Les règles de passage du MCD au MLD.**

- Chaque entité devient une table. Son identifiant devient la clé primaire.
- Une association qui a « 0,1 » ou « 1,1 » d'un côté devient une clé
  étrangère dans la table de ce côté. DÉPOSER et RÉPONDRE deviennent donc
  deux clés étrangères dans QUESTION. POSER devient une clé étrangère dans
  PREDICTION.
- RECEVOIR a « 1,1 » côté REPONSE et « 0,1 » côté QUESTION. La clé étrangère
  va dans REPONSE. Comme une question a au plus une réponse, la référence de
  la question sert aussi de clé primaire à la réponse.
- « 1,1 » rend la clé étrangère obligatoire. « 0,1 » la laisse vide si
  besoin.
- CONCERNER a « 1,1 » d'un côté et « 0,1 » de l'autre. La clé étrangère va
  du côté « 1,1 », dans PROPOSITION_SERVICE_IA, où elle est obligatoire. Elle
  y est aussi unique : c'est ce qui traduit le « 0,1 » côté QUESTION, une
  proposition au plus par question.

**La notation.** La clé primaire est soulignée. Une clé étrangère commence
par `#`.

- **MINISTERE** (<u>id</u>, nom, perimetre)
- **QUESTION** (<u>reference</u>, titre, nature, date_publication, #ministere_depot_id, #ministere_reponse_id, url, texte)
  - `ministere_depot_id` renvoie à MINISTERE.id (DÉPOSER), facultative
  - `ministere_reponse_id` renvoie à MINISTERE.id (RÉPONDRE), facultative
- **REPONSE** (<u>#reference</u>, date_publication, texte)
  - `reference` renvoie à QUESTION.reference (RECEVOIR), obligatoire, et clé primaire
- **EMBEDDING_QUESTION** (<u>#reference</u>, modele, vecteur), une table technique, hors du MCD
  - `reference` renvoie à QUESTION.reference, obligatoire, et clé primaire
- **PROPOSITION_SERVICE_IA** (<u>id</u>, #reference, perimetre, modele, version_consigne, propose_le, statut, decide_le)
  - `reference` renvoie à QUESTION.reference (CONCERNER), obligatoire et unique
- **UTILISATEUR** (<u>id</u>, email, mot_de_passe_hache, role)
- **PREDICTION** (<u>id</u>, #utilisateur_id, titre, perimetre_propose, score, perimetre_choisi, cree_le)
  - `utilisateur_id` renvoie à UTILISATEUR.id (POSER), obligatoire

## Le modèle physique (MPD)

Ce que PostgreSQL crée, vérifié contre les deux fichiers SQL le 8 décembre
2026, et le 10 décembre pour la colonne `role` et la table `embedding_question`.

### `bloc1_donnees/schema.sql`

| Table | Colonne | Type | Contrainte |
|---|---|---|---|
| ministere | id | SERIAL | clé primaire |
| ministere | nom | TEXT | obligatoire, unique |
| ministere | perimetre | TEXT | facultatif |
| question | reference | TEXT | clé primaire |
| question | titre | TEXT | obligatoire |
| question | nature | TEXT | facultatif ; QE, QOSD, QG… |
| question | date_publication | DATE | facultatif ; index `question_date_idx` |
| question | ministere_depot_id | INTEGER | clé étrangère vers `ministere (id)`, facultative |
| question | ministere_reponse_id | INTEGER | clé étrangère vers `ministere (id)`, facultative |
| question | url | TEXT | facultatif |
| question | texte | TEXT | facultatif ; vide pour les questions venues du seul fichier CSV |
| reponse | reference | TEXT | clé primaire ; clé étrangère vers `question (reference)` |
| reponse | date_publication | DATE | facultatif ; la date de la réponse au Journal officiel |
| reponse | texte | TEXT | obligatoire ; précédé de l'erratum s'il y en a un |
| embedding_question | reference | TEXT | clé primaire ; clé étrangère vers `question (reference)` |
| embedding_question | modele | TEXT | obligatoire ; par exemple `mistral-embed-2312` |
| embedding_question | vecteur | BYTEA | obligatoire ; 1 024 nombres de 4 octets (float32), de longueur 1 |
| proposition_service_ia | id | SERIAL | clé primaire |
| proposition_service_ia | reference | TEXT | obligatoire, unique ; clé étrangère vers `question (reference)` |
| proposition_service_ia | perimetre | TEXT | obligatoire ; un des 24 périmètres de `perimetres.csv` |
| proposition_service_ia | modele | TEXT | obligatoire ; par exemple `mistral-small-2603` |
| proposition_service_ia | version_consigne | TEXT | obligatoire ; par exemple `consigne-v1` |
| proposition_service_ia | propose_le | TIMESTAMPTZ | obligatoire ; `now()` par défaut |
| proposition_service_ia | statut | TEXT | obligatoire ; `'à valider'` par défaut ; `CHECK` : « à valider », « validée » ou « refusée » |
| proposition_service_ia | decide_le | TIMESTAMPTZ | facultatif ; vide tant que personne n'a décidé |

**Les index.** `question_date_idx` (`date_publication DESC NULLS LAST`)
accélère la liste des questions les plus récentes (`docs/requetes-sql.md`).

**Une question avec une proposition, une réponse ou un vecteur ne s'efface
pas seule.** Les clés étrangères de `proposition_service_ia`, de `reponse` et
d'`embedding_question` n'ont pas de `ON DELETE CASCADE`. PostgreSQL refuse
donc d'effacer une question qui a l'un d'eux, tant qu'il n'est pas effacé
d'abord (`docs/rgpd.md`, procédure 5 ; essai dans
`docs/executions/2026-12-08-corrections-bloc1.md`).

**La liste des 24 périmètres n'est pas une contrainte de la base.** C'est le
code qui ne range qu'un périmètre de la liste
(`bloc2_service_ia/client_mistral.py`, `classer()`).

### `bloc3_application/schema_application.sql`

| Table | Colonne | Type | Contrainte |
|---|---|---|---|
| utilisateur | id | SERIAL | clé primaire |
| utilisateur | email | TEXT | obligatoire, unique |
| utilisateur | mot_de_passe_hache | TEXT | obligatoire ; l'empreinte bcrypt |
| utilisateur | role | TEXT | obligatoire ; `'utilisateur'` par défaut ; `CHECK` : « utilisateur » ou « administrateur » |
| prediction | id | SERIAL | clé primaire |
| prediction | utilisateur_id | INTEGER | obligatoire ; clé étrangère vers `utilisateur (id)`, `ON DELETE CASCADE` |
| prediction | titre | TEXT | obligatoire |
| prediction | perimetre_propose | TEXT | obligatoire |
| prediction | score | REAL | obligatoire |
| prediction | perimetre_choisi | TEXT | facultatif ; vide tant que la personne n'a pas choisi ; un des 24 périmètres, ou « Aucun des trois » |
| prediction | cree_le | TIMESTAMPTZ | obligatoire ; `now()` par défaut |

**Le rôle s'ajoute sans rien effacer.** La colonne `role` est arrivée après
la table. Elle s'ajoute par `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`. Sur
une base qui a déjà des comptes, chacun reçoit `'utilisateur'`, et rien n'est
effacé. Le fichier se rejoue sans erreur (essai dans
`docs/executions/2026-12-10-roles-et-administration.md`, section 1).

**Le choix est une colonne, pas une table.** Une question a un seul choix, ou
aucun. La colonne `perimetre_choisi` s'ajoute comme le rôle, sans rien effacer.

**Le rôle est une colonne, pas une table.** Il n'y a que deux rôles, et un
compte en a un seul. Une table des rôles n'apporterait rien de plus que la
contrainte `CHECK`.

**`ON DELETE CASCADE` traduit la cardinalité « 1,1 ».** Une prédiction ne
reste pas sans son compte. C'est ce qui permet d'effacer un compte et son
historique en une commande (`docs/rgpd.md`, procédure 2).

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
