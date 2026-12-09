# Le service d'IA du marché : Mistral Small 4

Ce document dit pourquoi ParlIA appelle un service d'intelligence artificielle (IA)
du marché, comment il est configuré, qui y a accès et comment, comment l'installer,
le tester et le surveiller, de quoi il dépend, quelles données lui sont envoyées
et ce qu'il coûte. Le code est dans `bloc2_service_ia/`.

Les pages de la documentation de Mistral citées ici ont été lues le 8 décembre 2026.
Les décisions citées (D17, D19, D25, D32, D36, D46, D50) sont celles du projet,
consignées dans le dossier de pilotage de la certification, à côté de ce dépôt.

## Ce que fait le service, et pourquoi

Le modèle maison (`bloc2_modele/`) apprend sur les questions qui ont déjà reçu
une réponse. Le service d'IA sert aux autres : il propose un des 24 périmètres
pour une question écrite encore sans réponse, et une personne valide ou refuse
chaque proposition. Rien n'est rangé comme étiquette sans cette validation.

Le service retenu est **Mistral Small 4**, appelé par le **point d'accès européen**
de Mistral. Le choix vient du comparatif sur papier de six services, dans le
rapport de l'épreuve E2 (décision D36), puis de la décision D50 : un seul service
branché, mesuré sur une centaine de questions dont la réponse est connue. Ses
raisons :

- un éditeur français, et un traitement dans l'Union européenne garanti par le
  point d'accès `api.eu.mistral.ai` ;
- un contrat qui laisse au client la propriété des réponses (Commercial Terms of
  Service de Mistral, article 3, lu le 30 novembre 2026) : les étiquettes
  validées pourront servir plus tard à entraîner le modèle maison (D25) ;
- une réponse imposée par un schéma, qui ferme la liste aux 24 périmètres ;
- un prix bas : de l'ordre de 3 centimes de dollar pour la mesure, d'après une
  estimation (section « Le coût »).

Les propositions validées **ne servent pas encore** à entraîner le modèle
maison : la mesure « modèle entraîné avec ou sans ces étiquettes » a été écartée
faute de temps (D50).

## La configuration

Tous les réglages sont dans `bloc2_service_ia/configuration.py`, à un seul endroit.

| Réglage | Valeur | Pourquoi |
|---|---|---|
| Adresse | `https://api.eu.mistral.ai/v1/chat/completions` | Le point d'accès européen : l'inférence a lieu dans l'Union européenne et l'AELE (Association européenne de libre-échange). L'adresse générale `api.mistral.ai` ne s'engage sur aucun lieu. |
| Modèle | `mistral-small-2603` | Mistral Small 4, version 26.03, sous son nom figé. `mistral-small-latest` pourrait changer de version sans prévenir. |
| Température | 0 | Le modèle prend toujours le mot le plus probable : la même question reçoit la même réponse. |
| Réflexion | `reasoning_effort: "none"` | Mistral Small 4 peut écrire un raisonnement avant de répondre, à nos frais. Pour choisir dans une liste, on le coupe. |
| Format de la réponse | schéma JSON (JavaScript Object Notation, un format de texte structuré) strict : `{"perimetre": <un des 24>}` | Un programme lit la réponse sans deviner, et la liste est fermée. |
| Jetons en sortie | 50 au plus | La réponse en compte une dizaine. |
| Délai | 30 secondes | Au-delà, la question est comptée en erreur. |
| Consigne | `bloc2_service_ia/consigne-v1.txt` | Voir plus bas. |

Les sources : la fiche du modèle
([Mistral Small 4 sur docs.mistral.ai](https://docs.mistral.ai/models/mistral-small-4-0-26-03)),
l'inférence régionale
([Regional inference sur docs.mistral.ai](https://docs.mistral.ai/inference/regional-inference)),
le format imposé
([Custom Structured Outputs sur docs.mistral.ai](https://docs.mistral.ai/inference/conversations/structured-output/custom))
et la réflexion
([Reasoning sur docs.mistral.ai](https://docs.mistral.ai/inference/conversations/reasoning)).

**La consigne** (le « prompt ») est un fichier texte versionné. Elle décrit
chaque périmètre en une ligne, d'après les décrets d'attributions des
ministres lus sur Légifrance le 30 novembre 2026 (décision D32), sans nommer
aucun ministre. Elle ajoute une règle pour l'outre-mer (décision D46) : une
question sur un département d'outre-mer va dans le périmètre de son sujet.
Si un mot change, on écrit `consigne-v2.txt`, on change le nom dans
`configuration.py`, et on refait la mesure. Chaque proposition garde le nom de
la consigne qui l'a produite.

**Une réponse est rangée dans l'un de trois cas** :

- « étiquette » : un des 24 périmètres, écrit exactement comme dans `perimetres.csv` ;
- « hors liste » : un JSON lisible, mais un autre nom ;
- « refus » : pas de JSON, ou pas le bon champ.

Seule une étiquette est gardée comme proposition. Les deux autres cas sont comptés.
Le schéma rend ces cas rares, mais le code vérifie quand même chaque réponse.

**Les erreurs** (`bloc2_service_ia/client_mistral.py`) :

| Erreur | Ce qu'elle veut dire | Ce que fait le programme |
|---|---|---|
| 401 | clé absente, fausse ou expirée | arrête tout, avec un message |
| 402 | crédit épuisé, ou compte sans paiement à l'usage | arrête tout |
| 403 | la clé n'a pas le droit d'utiliser ce modèle ou ce point d'accès | arrête tout |
| 404 | adresse ou nom de modèle faux | arrête tout |
| autre 4xx | requête mal formée | arrête tout |
| 429 | trop de requêtes | attend 10 secondes et réessaie une fois ; sinon, la question est comptée en erreur |
| 5xx, délai dépassé, réseau coupé | panne chez Mistral ou sur le réseau | la question est comptée en erreur, on passe à la suivante |

Arrêter tout sur une erreur 4xx évite d'envoyer cent requêtes qui échoueraient
toutes de la même façon.

## La gestion des accès

L'accès au service passe par une clé d'API (interface de programmation), créée
par Louis dans la console de Mistral. Elle n'est jamais dans le code, ni dans
Git, ni dans un journal.

1. **Créer la clé.** Dans Mistral Studio, menu du profil, « API Keys »
   ([la page des clés dans la console de Mistral](https://console.mistral.ai/api-keys)),
   puis « Create new key ».
2. **Lui donner une date d'expiration** : le 31 janvier 2027, après le jury. Une
   date ne se change plus après la création.
3. **Lui donner la portée la plus petite.** Une clé n'agit que dans l'espace de
   travail (« Workspace ») où elle est créée. Pour les connecteurs, garder le
   choix par défaut, « Shared connectors only » : ParlIA n'en utilise aucun.
4. **Plafonner sa dépense** (conseillé) : dans le panneau d'administration,
   Billing, Limits, une limite de dépense peut s'appliquer à une seule clé.
5. **La copier une fois**, dans le fichier `.env` à la racine du projet, que Git
   ignore : `MISTRAL_API_KEY=` suivi de la clé. La console ne la montre qu'une fois.
6. **La faire tourner** : en cas de fuite, ou à son expiration, créer une
   nouvelle clé, la mettre dans `.env`, puis supprimer l'ancienne dans la
   console. La liste des clés montre la date de dernière utilisation de chacune.

Les commandes lisent la clé avec `uv run --env-file .env`. Sans clé, elles
s'arrêtent avant tout appel, avec un message. La console Mistral garde aussi un
journal d'audit de l'usage des clés (Admin, Audit logs).

Source : [API keys sur docs.mistral.ai](https://docs.mistral.ai/admin/identity-access/api-keys).

Un compte en mode gratuit peut créer une clé, mais chaque appel répond 402 tant
que le paiement à l'usage n'est pas activé avec un crédit prépayé
([Usage and rate limits sur docs.mistral.ai](https://docs.mistral.ai/admin/billing-usage/usage-limits)).

## L'installation

Le service n'ajoute ni conteneur ni dépendance : il utilise `requests`, déjà là
pour la collecte, et la base PostgreSQL du bloc 1.

1. Créer la clé, comme dans la section précédente, et l'ajouter au fichier `.env`.
2. Dans la console de Mistral, panneau d'administration, Privacy : couper
   « Data usage for improving our services », pour que les questions envoyées
   ne servent pas à entraîner les modèles de Mistral.
3. Vérifier l'accès : la commande demande au point d'accès européen la liste de
   ses modèles, avec la clé, sans envoyer de question (donc sans coût). Elle
   répond « Accès vérifié » si la clé est acceptée et si `mistral-small-2603`
   est servi en Europe ; les modèles servis varient d'une région à l'autre
   (page « Regional inference »).

```bash
uv run --env-file .env python -m bloc2_service_ia.verifier_l_acces
```

4. Créer la table des propositions, en rejouant le schéma (sans rien effacer) :

```bash
docker compose exec -T db psql -U parlia -d parlia < bloc1_donnees/schema.sql
```

La table `proposition_service_ia` garde, pour chaque proposition : la référence
de la question, le périmètre proposé, le modèle et la version de la consigne,
la date de la proposition, son statut (« à valider », « validée » ou « refusée »)
et la date de la décision.

Une base créée avant le 9 décembre 2026 garde l'ancienne colonne. Le schéma crée
les tables avec `IF NOT EXISTS` : le rejouer ne renomme rien. Sur une telle
base, la colonne `portefeuille` de `proposition_service_ia` s'appelle encore
ainsi, et les commandes du service échouent tant qu'elle n'est pas renommée.
La commande à lancer une seule fois :

```bash
docker compose exec -T db psql -U parlia -d parlia -c "ALTER TABLE proposition_service_ia RENAME COLUMN portefeuille TO perimetre;"
```

## L'usage : proposer, puis valider

Proposer un périmètre pour les 10 questions écrites sans réponse les plus
récentes, qui n'ont pas encore de proposition :

```bash
uv run --env-file .env python -m bloc2_service_ia.etiqueter --nombre 10
```

Valider ou refuser chaque proposition au clavier : `v` pour valider, `r` pour
refuser, Entrée pour passer, `q` pour quitter.

```bash
uv run --env-file .env python -m bloc2_service_ia.valider
```

Une question pour laquelle le service a refusé de répondre, ou répondu hors
liste, n'a pas de proposition : elle sera reproposée au passage suivant, la plus
récente d'abord. À température 0, le service répondra sans doute la même chose :
si ces questions s'accumulent, elles occupent les premières places de chaque
passage. Le bilan du passage les compte ; il faut alors les étiqueter à la main.
Une proposition refusée par une personne, elle, n'est jamais reproposée : une
question n'a qu'une proposition.

## Le test

**Les tests automatiques** simulent l'API : aucun appel ne part chez Mistral,
et la clé est une valeur d'essai.

```bash
uv run pytest tests/test_service_ia.py tests/test_service_ia_acces.py tests/test_service_ia_mesure.py tests/test_service_ia_etiquetage.py
```

Ils couvrent la configuration (24 périmètres, consigne, schéma, adresse
européenne), le texte envoyé (sans formule ni nom de l'auteur), la lecture des
réponses (étiquette, hors liste, refus), les erreurs 401, 402, 403, 404, 429,
5xx et réseau, le journal sans texte ni clé, la vérification de l'accès, et la mesure de bout en bout contre
une API simulée. `tests/test_service_ia_base.py` essaie l'étiquetage et la
validation sur une vraie base.

**La mesure réelle**, lancée par Louis avec sa clé :

```bash
uv run --env-file .env python -m bloc2_service_ia.mesurer
```

Elle tire au hasard 4 questions par périmètre parmi les questions écrites
qui ont reçu une réponse (96 questions au plus, graine 20261208 : le même tirage
tant que la base ne change pas), entraîne le modèle maison sur toutes les autres questions, puis
envoie chaque question tirée au service. Ni le service ni le modèle maison n'ont
vu ces questions avant. Elle écrit, pour les deux : l'exactitude, le F1 macro et
le pire périmètre. Le F1 d'un périmètre combine deux parts : parmi les
questions proposées dans ce périmètre, celles qui y sont vraiment (la
précision), et parmi celles qui y sont vraiment, celles qui ont été trouvées (le
rappel). Le F1 macro est la moyenne des F1 des périmètres, où un petit
périmètre compte autant qu'un grand. Pour le service, la mesure écrit en plus : les refus, les
réponses hors liste, les erreurs, la durée, les jetons, le coût estimé et les
confusions les plus fréquentes (entre quels périmètres il se trompe, D25).

Elle range dans `resultats/`, que Git ignore, la réponse brute du service pour
chaque question (`mesure-<date>.jsonl`, D32) et le résumé chiffré
(`mesure-<date>.md`), à recopier dans `docs/executions/`.

Les limites de cette mesure : 4 questions par périmètre donnent un F1 par
périmètre très instable ; un seul passage (D19 en demandait trois) ; les
questions de la base qui n'ont que leur titre (les plus récentes) sont envoyées
avec leur titre seul ; et le modèle maison n'apprend pas un périmètre qui a
moins de 10 exemples (`entrainer.py`) : son F1 y vaut 0, alors que le service
connaît les 24 périmètres par la consigne.

## Le monitorage

Le service n'est pas un serveur qui tourne en continu : ce sont des commandes
lancées à la main. Un compteur Prometheus n'aurait rien à lire entre deux
passages. Le suivi tient en trois niveaux.

1. **Chaque appel** écrit une ligne dans le journal du terminal, et une ligne
   dans `resultats/appels-service-ia.csv` : la date, la commande, l'adresse, le
   modèle, la consigne, le statut, la durée, les jetons en entrée et en sortie,
   le coût estimé et l'identifiant de la réponse chez Mistral. Jamais le texte
   de la question, jamais la clé. Mistral conseille de garder, pour chaque
   appel au point d'accès européen, l'adresse, le modèle, l'heure et
   l'identifiant de la réponse : c'est ce fichier. Un appel en échec (5xx,
   réseau, 4xx) y laisse aussi sa ligne, au statut « erreur ». La durée est celle
   de l'appel, sans l'attente qui suit un 429.
2. **Chaque passage** se termine par un bilan : appels réussis et en erreur,
   étiquettes, refus, hors liste, jetons, durée et coût.
3. **La console de Mistral** donne la consommation vue par Mistral, à comparer
   au fichier des appels : panneau d'administration, API, Usage
   ([la page de consommation de la console de Mistral](https://admin.mistral.ai/organization/usage)).
   Elle montre le coût total et le coût par jour sur la période de facturation,
   détaillés par modèle, par jetons en entrée et en sortie, et par espace de
   travail. La page API, Rate limits montre les limites de requêtes par seconde
   et de jetons par minute du modèle, et la page Billing, Limits les plafonds de
   dépense.

La capture de la page Usage, après la mesure réelle, va dans
`docs/captures/console-mistral-usage.png`. Son alternative textuelle : « La page
Usage de la console de Mistral : le coût du jour et les jetons consommés par
mistral-small-2603. »

Pour une alerte, la console permet un plafond de dépense par clé : au-delà, les
appels sont refusés.

Source : [Usage and rate limits sur docs.mistral.ai](https://docs.mistral.ai/admin/billing-usage/usage-limits).

## Les dépendances et les interconnexions

| Élément | Ce qu'il apporte au service |
|---|---|
| L'API de Mistral, `api.eu.mistral.ai` | le modèle Mistral Small 4 |
| `bloc1_donnees/perimetres.csv` | la liste fermée des 24 périmètres, la même que celle du modèle maison |
| `bloc2_modele/preparer_texte.py` | le retrait de la formule d'ouverture, le même qu'à l'entraînement |
| `bloc2_modele/entrainer.py` | la recette du modèle maison, réutilisée par la mesure pour la comparaison |
| La base PostgreSQL : tables `question` et `ministere` | les questions à étiqueter, et la bonne réponse pour la mesure |
| La table `proposition_service_ia` (`bloc1_donnees/schema.sql`) | les propositions et les décisions |
| `requests`, `pandas`, `scikit-learn`, `psycopg` | l'appel au service (protocole HTTP, celui du web), le tirage, les scores, la base ; déjà utilisées par le projet |
| Le fichier `.env` | la clé `MISTRAL_API_KEY` et l'adresse de la base |

## Les données envoyées

| Envoyé à Mistral | Jamais envoyé |
|---|---|
| le titre de la question | le nom de l'auteur (D17), quand il est reconnu dans la formule d'ouverture |
| son texte, sans la formule d'ouverture | la formule d'ouverture, qui nomme l'auteur et le ministre choisi au dépôt, quand elle est reconnue |
| la consigne et la liste des 24 périmètres | la référence de la question, sa date, le ministère qui a répondu |

Les questions écrites sont publiques : le Sénat les publie sous Licence Ouverte.
La formule d'ouverture est retirée de 99,2 % des textes, et reste entière dans
0,78 % (`preparer_texte.py`, mesuré le 9 décembre 2026) ; sinon, le texte part entier, avec la formule. Le nom de l'auteur est lu dans la
formule : s'il est reconnu, il est retiré partout, même quand le texte le redit
plus loin (« Dès lors, M. X… »). D'autres personnes citées dans le texte restent.

- **Où** : dans l'Union européenne et l'AELE, par le point d'accès européen.
  Les données du compte (clés, facturation, statistiques d'usage) peuvent être
  traitées ailleurs (page « Regional inference »).
- **Combien de temps** : la politique de confidentialité de Mistral, en vigueur
  depuis le 3 septembre 2026, garde les entrées et les sorties de l'API le temps
  de produire la réponse, puis 30 jours glissants pour contrôler les abus, sauf
  si la conservation nulle (ZDR, « zero data retention ») est activée. Elle se
  demande au support de Mistral, avec un motif
  ([Privacy Policy de Mistral](https://legal.mistral.ai/terms/privacy-policy) ;
  [Zero data retention sur docs.mistral.ai](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention)).
- **Entraînement de Mistral** : en paiement à l'usage, le client peut refuser
  que ses données servent à entraîner les modèles de Mistral ; d'où l'étape 2
  de l'installation.

Côté ParlIA, les réponses brutes et le fichier des appels restent dans
`resultats/`, sur le poste, hors de Git.

## Le coût

Le prix public de Mistral Small 4 est de 0,15 $ par million de jetons en entrée
et 0,60 $ en sortie (fiche du modèle). Le point d'accès européen coûte 10 % de
plus : 0,165 $ et 0,66 $. Les commandes calculent le coût de chaque appel avec
les jetons comptés par Mistral (champ `usage` de la réponse).

Une estimation, à confirmer par la mesure réelle : la consigne fait environ
4 100 caractères, soit de l'ordre de 1 000 à 1 200 jetons, auxquels s'ajoutent
le schéma et la question ; disons 1 500 à 2 000 jetons en entrée et une dizaine
en sortie, autour de 0,0003 $ la question, et environ 0,03 $ pour la mesure de
96 questions. Le chiffre réel est dans le résumé de la mesure, à comparer avec
la page Usage de la console.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Il n'a pas de figure ; la capture à venir a son alternative textuelle, écrite plus haut. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont explicités à leur première occurrence. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
