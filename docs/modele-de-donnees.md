# Le modèle de données de ParlIA

Ce document décrit les données de ParlIA avec la méthode Merise, en trois
niveaux :

1. le **modèle conceptuel** (MCD) : les entités, leurs associations et leurs
   cardinalités, sans penser à la base ;
2. le **modèle logique** (MLD) : les mêmes données en tables, avec leurs clés ;
3. le **modèle physique** (MPD) : les tables telles que PostgreSQL les crée,
   dans `bloc1_donnees/schema.sql` et `bloc3_application/schema_application.sql`,
   écrits en SQL, le langage des bases de données.

Les deux premières entités servent les questions (bloc 1) ; la troisième, les
propositions du service d'IA du marché (bloc 2, `docs/service-ia.md`) ; les
deux dernières, l'application (bloc 3). Elles vivent dans la même base
PostgreSQL.

## Le modèle conceptuel (MCD)

### Les entités

| Entité | Ce qu'elle représente | Identifiant | Propriétés |
|---|---|---|---|
| MINISTERE | Un ministère, sous le nom publié par le Sénat | id | nom, perimetre (le périmètre stable, par exemple « Intérieur ») |
| QUESTION | Une question parlementaire publiée par le Sénat | reference (par exemple SEQ26111083G) | titre, nature, date_publication, url, texte |
| PROPOSITION_SERVICE_IA | Le périmètre que le service d'IA propose pour une question écrite sans réponse, et la décision de la personne qui la relit | id | perimetre, modele, version_consigne, propose_le, statut (« à valider », « validée » ou « refusée »), decide_le |
| UTILISATEUR | Un compte de l'application | id | email, mot_de_passe_hache |
| PREDICTION | Une question posée dans l'application, et le premier ministère proposé | id | titre, perimetre_propose, score, cree_le |

### Les associations et leurs cardinalités

Une cardinalité dit, pour une occurrence d'une entité, combien de fois au
moins et au plus elle participe à l'association : « 0,1 » veut dire « zéro
ou une fois », « 1,1 » « exactement une fois », « 0,n » « zéro ou plusieurs ».

| Association | Entités | Cardinalité côté gauche | Cardinalité côté droit | En une phrase |
|---|---|---|---|---|
| DÉPOSER | QUESTION — MINISTERE | QUESTION : 0,1 | MINISTERE : 0,n | Une question est déposée auprès d'au plus un ministère ; un ministère reçoit zéro ou plusieurs questions |
| RÉPONDRE | QUESTION — MINISTERE | QUESTION : 0,1 | MINISTERE : 0,n | Une question reçoit sa réponse d'au plus un ministère, parfois un autre que celui du dépôt ; un ministère répond à zéro ou plusieurs questions |
| CONCERNER | PROPOSITION_SERVICE_IA — QUESTION | PROPOSITION_SERVICE_IA : 1,1 | QUESTION : 0,1 | Une proposition concerne exactement une question ; une question a zéro ou une proposition |
| POSER | PREDICTION — UTILISATEUR | PREDICTION : 1,1 | UTILISATEUR : 0,n | Une prédiction appartient à exactement un compte ; un compte a posé zéro ou plusieurs questions |

Pourquoi « 0,1 » côté QUESTION dans DÉPOSER et RÉPONDRE : une question sans réponse n'a pas encore de
ministère qui répond (2 332 questions sur 5 229 dans la base d'essai du 8 décembre,
`docs/executions/2026-12-08-exemples-api.md`). Pour le dépôt, la collecte range une
case vide comme une valeur absente : le schéma accepte donc un ministère de
dépôt vide, même si, dans cet essai, il est toujours rempli.
Pourquoi « 1,1 » côté PROPOSITION_SERVICE_IA : une proposition n'existe pas
sans la question qu'elle concerne. Pourquoi « 0,1 » de l'autre côté : seules
les questions écrites sans réponse passées par `bloc2_service_ia/etiqueter.py`
ont une proposition, et une question n'en a jamais deux. Une proposition
refusée n'est pas refaite (`docs/service-ia.md`).
Pourquoi « 1,1 » côté PREDICTION : une prédiction n'existe pas sans le compte
qui l'a demandée ; effacer le compte efface ses prédictions.

### Le schéma

```mermaid
flowchart LR
    QUESTION["<b>QUESTION</b><br><u>reference</u><br>titre<br>nature<br>date_publication<br>url<br>texte"]
    MINISTERE["<b>MINISTERE</b><br><u>id</u><br>nom<br>perimetre"]
    DEPOSER(["DÉPOSER"])
    REPONDRE(["RÉPONDRE"])
    PROPOSITION["<b>PROPOSITION_SERVICE_IA</b><br><u>id</u><br>perimetre<br>modele<br>version_consigne<br>propose_le<br>statut<br>decide_le"]
    CONCERNER(["CONCERNER"])
    UTILISATEUR["<b>UTILISATEUR</b><br><u>id</u><br>email<br>mot_de_passe_hache"]
    PREDICTION["<b>PREDICTION</b><br><u>id</u><br>titre<br>perimetre_propose<br>score<br>cree_le"]
    POSER(["POSER"])

    QUESTION ---|"0,1"| DEPOSER
    DEPOSER ---|"0,n"| MINISTERE
    QUESTION ---|"0,1"| REPONDRE
    REPONDRE ---|"0,n"| MINISTERE
    PROPOSITION ---|"1,1"| CONCERNER
    CONCERNER ---|"0,1"| QUESTION
    PREDICTION ---|"1,1"| POSER
    POSER ---|"0,n"| UTILISATEUR
```

Le schéma en texte : les rectangles sont les entités, avec leur identifiant
souligné puis leurs propriétés ; les formes arrondies sont les associations.
QUESTION est reliée deux fois à MINISTERE, par DÉPOSER et par RÉPONDRE, avec
« 0,1 » côté QUESTION et « 0,n » côté MINISTERE. PROPOSITION_SERVICE_IA est
reliée à QUESTION par CONCERNER, avec « 1,1 » côté PROPOSITION_SERVICE_IA et
« 0,1 » côté QUESTION. PREDICTION est reliée à UTILISATEUR par POSER, avec
« 1,1 » côté PREDICTION et « 0,n » côté UTILISATEUR. Les deux groupes, celui
des questions et celui de l'application, ne sont pas reliés entre eux.

### Les choix de modélisation

- **Le périmètre est une propriété de MINISTERE, pas une entité.** Un périmètre est un ministère d'aujourd'hui avec tous ses anciens noms. Il
  n'a pas d'autre propriété que son nom, et il vient de `perimetres.csv`, qui
  range les 195 noms de ministères connus depuis 2017 dans 24 périmètres.
  Un périmètre vide veut dire que le nom manque dans `perimetres.csv`
  (l'incident du remaniement, `docs/incidents/2026-12-remaniement.md`).
- **PREDICTION n'est reliée ni à QUESTION ni à MINISTERE.** La question posée
  dans l'application n'est pas encore publiée : elle n'a pas de référence. Le
  périmètre proposé est gardé en texte, tel que le modèle l'a rendu.
- **PROPOSITION_SERVICE_IA n'est pas reliée à MINISTERE.** Le service propose
  un périmètre, pas un ministère : il est gardé en texte, comme dans
  PREDICTION. La personne qui décide n'est pas gardée non plus : seulement la
  décision et sa date.
- **L'auteur de la question n'est pas une entité.** Le projet ne le collecte
  pas (`docs/rgpd.md`).

## Le modèle logique (MLD)

Les règles de passage du MCD au MLD :

- chaque entité devient une table, son identifiant devient la clé primaire ;
- une association avec une cardinalité « 0,1 » ou « 1,1 » d'un côté devient
  une clé étrangère dans la table de ce côté. DÉPOSER et RÉPONDRE deviennent
  donc deux clés étrangères dans QUESTION ; POSER devient une clé étrangère
  dans PREDICTION ;
- « 1,1 » rend la clé étrangère obligatoire ; « 0,1 » la laisse vide si besoin ;
- CONCERNER a « 1,1 » d'un côté et « 0,1 » de l'autre : la clé étrangère va du
  côté « 1,1 », dans PROPOSITION_SERVICE_IA, où elle est obligatoire. Elle y
  est aussi unique : c'est ce qui traduit le « 0,1 » côté QUESTION, une
  proposition au plus par question.

Notation : la clé primaire est soulignée, une clé étrangère commence par `#`.

- **MINISTERE** (<u>id</u>, nom, perimetre)
- **QUESTION** (<u>reference</u>, titre, nature, date_publication, #ministere_depot_id, #ministere_reponse_id, url, texte)
  - `ministere_depot_id` renvoie à MINISTERE.id (DÉPOSER), facultative
  - `ministere_reponse_id` renvoie à MINISTERE.id (RÉPONDRE), facultative
- **PROPOSITION_SERVICE_IA** (<u>id</u>, #reference, perimetre, modele, version_consigne, propose_le, statut, decide_le)
  - `reference` renvoie à QUESTION.reference (CONCERNER), obligatoire et unique
- **UTILISATEUR** (<u>id</u>, email, mot_de_passe_hache)
- **PREDICTION** (<u>id</u>, #utilisateur_id, titre, perimetre_propose, score, cree_le)
  - `utilisateur_id` renvoie à UTILISATEUR.id (POSER), obligatoire

## Le modèle physique (MPD)

Ce que PostgreSQL crée, vérifié contre les deux fichiers SQL le 8 décembre 2026.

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
| proposition_service_ia | id | SERIAL | clé primaire |
| proposition_service_ia | reference | TEXT | obligatoire, unique ; clé étrangère vers `question (reference)` |
| proposition_service_ia | perimetre | TEXT | obligatoire ; un des 24 périmètres de `perimetres.csv` |
| proposition_service_ia | modele | TEXT | obligatoire ; par exemple `mistral-small-2603` |
| proposition_service_ia | version_consigne | TEXT | obligatoire ; par exemple `consigne-v1` |
| proposition_service_ia | propose_le | TIMESTAMPTZ | obligatoire ; `now()` par défaut |
| proposition_service_ia | statut | TEXT | obligatoire ; `'à valider'` par défaut ; `CHECK` : « à valider », « validée » ou « refusée » |
| proposition_service_ia | decide_le | TIMESTAMPTZ | facultatif ; vide tant que personne n'a décidé |

L'index `question_date_idx` (`date_publication DESC NULLS LAST`) accélère la
liste des questions les plus récentes (`docs/requetes-sql.md`).

La clé étrangère de `proposition_service_ia` n'a pas de `ON DELETE CASCADE` :
PostgreSQL refuse d'effacer une question qui a une proposition, tant que la
proposition n'est pas effacée d'abord (`docs/rgpd.md`, procédure 5 ; essai
dans `docs/executions/2026-12-08-corrections-bloc1.md`). La liste des 24
périmètres n'est pas une contrainte de la base : c'est le code qui ne range
qu'un périmètre de la liste (`bloc2_service_ia/client_mistral.py`,
`classer()`).

### `bloc3_application/schema_application.sql`

| Table | Colonne | Type | Contrainte |
|---|---|---|---|
| utilisateur | id | SERIAL | clé primaire |
| utilisateur | email | TEXT | obligatoire, unique |
| utilisateur | mot_de_passe_hache | TEXT | obligatoire ; l'empreinte bcrypt |
| prediction | id | SERIAL | clé primaire |
| prediction | utilisateur_id | INTEGER | obligatoire ; clé étrangère vers `utilisateur (id)`, `ON DELETE CASCADE` |
| prediction | titre | TEXT | obligatoire |
| prediction | perimetre_propose | TEXT | obligatoire |
| prediction | score | REAL | obligatoire |
| prediction | cree_le | TIMESTAMPTZ | obligatoire ; `now()` par défaut |

`ON DELETE CASCADE` traduit la cardinalité « 1,1 » : une prédiction ne reste
pas sans son compte. C'est ce qui permet d'effacer un compte et son
historique en une commande (`docs/rgpd.md`, procédure 2).

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné, comme le décrit le gabarit de documentation accessible du projet. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
