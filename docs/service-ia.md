# Le service d'IA du marché : Mistral Small 4

Cette page explique le service d'intelligence artificielle (IA) du marché que
ParlIA appelle. Elle dit pourquoi il a été choisi et comment il est réglé. Elle
dit qui y a accès, comment l'installer, le tester et le surveiller. Elle dit
enfin de quoi il dépend, quelles données lui sont envoyées et ce qu'il coûte.

Le code est dans `bloc2_service_ia/`. Les pages de la documentation de Mistral
citées ici ont été lues le 8 décembre 2026.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Service d'IA du marché | Un modèle d'IA vendu par une entreprise, ici Mistral, et appelé à distance |
| Modèle maison | Le modèle de classement entraîné par ParlIA, dans `bloc2_modele/` |
| Périmètre | Un ministère d'aujourd'hui avec tous ses anciens noms. Il y en a 24 |
| API | Une interface de programmation : la porte par laquelle un programme en appelle un autre |
| Point d'accès | L'adresse web précise où un programme envoie sa demande à l'API |
| Clé d'API | Un code secret qui prouve que l'appel vient d'un compte autorisé |
| Consigne, ou prompt | Le texte d'instructions envoyé au service avec chaque question |
| RAG | « Retrieval-augmented generation » : chercher d'abord des textes, puis demander au modèle de répondre à partir d'eux |
| Jeton, ou token | Un morceau de mot. Le service compte en jetons ce qu'il lit et ce qu'il écrit, et le prix se calcule en jetons |
| Embedding, ou vecteur | Une liste de nombres qui représente le sens d'un texte. Deux textes de sens proche ont des vecteurs proches |
| Inférence | Le calcul par lequel le modèle produit sa réponse |
| Température | Le réglage du hasard dans la réponse. À 0, il y en a le moins possible |
| Erreur 4xx, erreur 5xx | Les codes de réponse du web. Un code 4xx dit que la demande est en cause, un code 5xx que le serveur a un problème |
| Exactitude | La part des questions rangées dans le bon périmètre |
| F1 macro | Un score par périmètre, puis leur moyenne. Il est expliqué dans la partie « Le test » |
| Conservation nulle (ZDR) | Une option de Mistral : les questions et les réponses ne sont pas gardées après la réponse. ZDR veut dire « zero data retention » |

## Ce que fait le service, et pourquoi

**Son usage : répondre à une question.** Une personne tape une
question. Le service y répond à partir des réponses déjà publiées par les
ministres, et cite ses sources. C'est un RAG : la fonction `repondre()`
(`bloc2_service_ia/repondre.py`) cherche d'abord les questions proches, puis
demande au service une réponse tirée d'elles. Elle sert à la page « Interroger
les réponses » de l'application, et à une commande de secours, dans un
terminal.

**Le service retenu.** C'est **Mistral Small 4**, appelé par le **point
d'accès européen** de Mistral.

**D'où vient ce choix.** Six services ont d'abord été comparés sur papier.
Un seul a ensuite été branché, parce que le temps manquait pour en essayer
six.

**Ce qui est essayé pour de vrai.** `repondre()` a répondu à de vraies questions
par la commande, les 10 et 11 décembre
(`docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md`), puis
depuis la page, le 23 décembre
(`docs/executions/2026-12-23-page-des-reponses.md`, partie 11).

**Pourquoi Mistral Small 4.**

- L'éditeur est français, et le point d'accès `api.eu.mistral.ai` garantit un
  traitement dans l'Union européenne.
- Le contrat laisse au client la propriété des réponses (Commercial Terms of
  Service de Mistral, article 3, lu le 30 novembre 2026).
- Le prix est bas : moins d'un dixième de centime de dollar par réponse
  (partie « Le coût »).

## La configuration

Tous les réglages sont au même endroit : `bloc2_service_ia/configuration.py`.

| Réglage | Valeur | Pourquoi |
|---|---|---|
| Adresse | `https://api.eu.mistral.ai/v1/chat/completions` | C'est le point d'accès européen : l'inférence a lieu dans l'Union européenne et l'AELE (Association européenne de libre-échange). L'adresse générale `api.mistral.ai` ne s'engage sur aucun lieu. |
| Modèle | `mistral-small-2603` | Mistral Small 4, version 26.03, sous son nom figé. Le nom `mistral-small-latest` pourrait changer de version sans prévenir. |
| Température | 0 | Le modèle prend toujours le mot le plus probable : c'est le réglage qui laisse le moins de place au hasard. Le texte peut quand même varier. Le 23 décembre, la même question posée deux fois sur la page a reçu deux réponses rédigées autrement, avec les mêmes sources. |
| Réflexion | `reasoning_effort: "none"` | Mistral Small 4 peut écrire un raisonnement avant de répondre, et ce raisonnement se paie. Il est coupé. |
| Délai | 30 secondes | Au-delà, l'appel est abandonné et compté en erreur. |
| Jetons en sortie | 600 au plus | C'est assez pour quelques phrases avec leurs références, et cela borne le prix d'un appel. |
| Consigne | `bloc2_service_ia/consigne-reponse-v1.txt` | Un fichier texte versionné, expliqué plus bas. |

Les réglages de la recherche (cinq sources, le seuil, la longueur des extraits)
sont expliqués dans la partie « Répondre à une question à partir des réponses
publiées ».

Les sources : la fiche du modèle
([Mistral Small 4 sur docs.mistral.ai](https://docs.mistral.ai/models/mistral-small-4-0-26-03)),
l'inférence régionale
([Regional inference sur docs.mistral.ai](https://docs.mistral.ai/inference/regional-inference))
et la réflexion
([Reasoning sur docs.mistral.ai](https://docs.mistral.ai/inference/conversations/reasoning)).

**La consigne.** Elle demande au service de répondre seulement à partir des extraits, et de citer la
référence de chaque question utilisée. Si les extraits ne répondent pas, il doit
le dire.

**Changer la consigne.** Si un mot change, on écrit un nouveau fichier, par
exemple `consigne-reponse-v2.txt`, on change le nom dans `configuration.py`, et on
refait les essais. Le fichier des appels note la consigne de chaque réponse.

**Les erreurs** (`bloc2_service_ia/client_mistral.py`) :

| Erreur | Ce qu'elle veut dire |
|---|---|
| 401 | clé absente, fausse ou expirée |
| 402 | crédit épuisé, ou compte sans paiement à l'usage |
| 403 | la clé n'a pas le droit d'utiliser ce modèle ou ce point d'accès |
| 404 | adresse ou nom de modèle faux |
| autre 4xx | requête mal formée |
| 429 | trop de requêtes : le client attend 10 secondes et réessaie une fois |
| 5xx, délai dépassé, réseau coupé | panne chez Mistral ou sur le réseau |

**Ce qui se passe alors.** La page affiche un message avec le code 503. Les
commandes écrivent l'erreur et s'arrêtent. Le calcul des vecteurs, relancé,
reprend là où il s'était arrêté.

## La gestion des accès

**Ce qui protège l'accès.** L'accès au service passe par une clé d'API, créée
dans la console de Mistral. La clé n'est jamais dans le code, ni dans Git, ni
dans un journal.

1. **Créer la clé.** Dans Mistral Studio, menu du profil, « API Keys »
   ([la page des clés dans la console de Mistral](https://console.mistral.ai/api-keys)),
   puis « Create new key ».
2. **Lui donner une date d'expiration** : le 31 janvier 2027.
   Une date ne se change plus après la création.
3. **Lui donner la portée la plus petite.** Une clé n'agit que dans l'espace
   de travail (« Workspace ») où elle est créée. Pour les connecteurs, garder
   le choix par défaut, « Shared connectors only » : ParlIA n'en utilise aucun.
4. **Plafonner sa dépense** (conseillé). Dans le panneau d'administration,
   Billing, Limits, une limite de dépense peut s'appliquer à une seule clé.
5. **La copier une fois**, dans le fichier `.env` à la racine du projet, que
   Git ignore : `MISTRAL_API_KEY=` suivi de la clé. La console ne la montre
   qu'une fois.
6. **La faire tourner.** En cas de fuite, ou à son expiration, créer une
   nouvelle clé, la mettre dans `.env`, puis supprimer l'ancienne dans la
   console. La liste des clés montre la date de dernière utilisation de
   chacune.

**Comment les commandes lisent la clé.** Avec `uv run --env-file .env`. Sans
clé, elles s'arrêtent avant tout appel, avec un message.

**Le journal d'audit.** La console Mistral garde un journal de l'usage des
clés (Admin, Audit logs).

Source : [API keys sur docs.mistral.ai](https://docs.mistral.ai/admin/identity-access/api-keys).

**Le compte gratuit ne suffit pas.** Un compte en mode gratuit peut créer une
clé. Mais chaque appel répond 402 tant que le paiement à l'usage n'est pas
activé avec un crédit prépayé
([Usage and rate limits sur docs.mistral.ai](https://docs.mistral.ai/admin/billing-usage/usage-limits)).

## L'installation

Le service n'ajoute ni conteneur ni dépendance. Il utilise `requests`, déjà là
pour la collecte, et la base PostgreSQL du bloc 1.

1. Créer la clé, comme dans la partie précédente, et l'ajouter au fichier
   `.env`.
2. Dans la console de Mistral, panneau d'administration, Privacy : couper
   « Data usage for improving our services ». Les questions envoyées ne
   servent alors pas à entraîner les modèles de Mistral.
3. Vérifier l'accès. La commande demande au point d'accès européen la liste
   de ses modèles, avec la clé, sans envoyer de question, donc sans coût. Elle
   répond « Accès vérifié » si la clé est acceptée et si `mistral-small-2603`
   et `mistral-embed-2312` sont servis en Europe. Les modèles servis
   varient d'une région à l'autre (page « Regional inference »).

```bash
uv run --env-file .env python -m bloc2_service_ia.verifier_l_acces
```

4. Créer les tables qui manquent (`reponse` et `embedding_question`), en
   rejouant le schéma (sans rien effacer) :

```bash
docker compose exec -T db psql -U parlia -d parlia < bloc1_donnees/schema.sql
```

5. Calculer les vecteurs, sans lesquels `repondre()` ne cherche rien : les deux
   commandes sont dans la partie suivante, « Les embeddings ».

## Répondre à une question à partir des réponses publiées

Depuis 2017, les ministres ont répondu à plus de 31 000 questions écrites du
Sénat. Une personne qui se demande ce que le Gouvernement a déjà dit sur un
sujet peut poser sa question de deux façons :

- dans l'application, sur la page « Interroger les réponses » (`/reponses`),
  une fois connectée ;
- dans un terminal, avec une commande de secours, sans l'application :

```bash
uv run --env-file .env python -m bloc2_service_ia.repondre "Que fait l'État contre le frelon asiatique ?"
```

Les deux appellent la même fonction, `repondre()`, dans
`bloc2_service_ia/repondre.py` : la recherche, la consigne et les réglages sont
les mêmes.

`repondre()` cherche d'abord dans la base les cinq questions écrites les plus
proches par le sens, parmi celles qui ont reçu une réponse. Si aucune n'est
assez proche, elle répond qu'elle ne sait pas. Sinon, elle envoie à Mistral
la question tapée et un extrait de chaque question trouvée, avec la réponse du
ministre. La consigne (`consigne-reponse-v1.txt`) lui demande de répondre
seulement à partir de ces extraits, et de citer la référence de chaque
question qu'il utilise. La commande et la page affichent sa réponse, puis la liste des
sources, avec leurs dates et l'adresse de leur page sur le site du Sénat.
Chaque phrase peut ainsi se vérifier.

**L'adresse d'une source.** La base ne la connaît que pour les questions du
fichier CSV, celles de l'année en cours. Pour les autres, `adresse_au_senat()`
la déduit de la référence : `SEQ190309589` est une question de 2019, et sa page
est `https://www.senat.fr/questions/base/2019/qSEQ190309589.html`. Une référence
qui n'est pas faite de `SEQ` et de neuf chiffres n'a pas de lien, plutôt qu'une
adresse inventée. J'ai comparé la règle aux 3 639 adresses de questions écrites
que ma base connaît : elle les retrouve toutes
(`docs/executions/2026-12-23-page-des-reponses.md`, partie 10).

**La page.** `bloc3_application/app.py` lit la question du formulaire, vérifie
sa longueur (de 5 à 1 500 caractères) et le nombre de questions du compte
(20 par heure au plus), appelle `repondre()` et affiche le
résultat avec le gabarit `reponses.html`. Elle ne garde rien : ni la question,
ni la réponse, et il n'y a pas d'historique. Elle dit que la question part
chez Mistral AI, et que le texte affiché est écrit par une IA. Quand quelque
chose manque, elle reste affichée avec un message :

| Ce qui se passe | Code | Ce que dit la page |
|---|---|---|
| Question vide, trop courte ou trop longue | 400 | la longueur attendue ; rien ne part chez Mistral |
| Déjà 20 questions posées par ce compte dans l'heure | 429 | le compte a posé 20 questions en une heure, à réessayer plus tard ; rien ne part chez Mistral |
| Aucun vecteur dans la base | 503 | la recherche n'est pas encore prête |
| Clé absente ou refusée, crédit épuisé | 503 | le service d'IA n'est pas accessible |
| Mistral en panne, trop lent, ou réponse vide | 503 | le service d'IA est indisponible, à réessayer |

**La limite de 20 questions par heure.** Chaque question se paie. La limite
évite qu'un compte en envoie des centaines en une heure, même sans le vouloir. Le compteur
est dans `commun/limite_de_questions.py`, dans la mémoire du service : il repart
de zéro au redémarrage. Une question trop courte ou trop longue ne compte pas.
La commande `repondre`, lancée dans un terminal, n'a pas cette limite.

Avec Docker, le service `application` reçoit `MISTRAL_API_KEY` du fichier
`.env`. Sans clé, l'application démarre quand même : seule cette page le dit.

**Pourquoi une recherche par le sens.** La première version cherchait par les
mots, avec la recherche en texte intégral de PostgreSQL. Sur douze questions
d'essai, elle trouvait souvent la bonne question, mais pas pour « Fermeture
des maternités en zone rurale » : elle rendait cinq fermetures de classes en
zone rurale, parce qu'elle ne sait pas qu'un mot rare compte plus qu'un mot
courant (`docs/executions/2026-12-10-recherche-des-questions-proches.md`).
Mistral a alors répondu, à juste titre, que les extraits ne répondaient pas.
La recherche cherche maintenant par le sens, avec des embeddings.

**Les embeddings.** Mistral sait transformer un texte en vecteur, une liste de
1 024 nombres (le modèle `mistral-embed-2312`). Deux textes de sens proche
ont des vecteurs proches, même s'ils n'ont aucun mot en commun. Une commande
calcule une fois le vecteur de chaque question qui a une réponse, à partir de
son titre et du début de son texte, et le range dans la table
`embedding_question` :

```bash
uv run --env-file .env python -m bloc2_service_ia.calculer_les_embeddings --nombre 100
uv run --env-file .env python -m bloc2_service_ia.calculer_les_embeddings
```

La première ligne fait un premier passage court, sur cent questions. La
seconde calcule tout le reste. Elle envoie les questions par lots de seize,
et range chaque lot aussitôt : si elle s'arrête en route, la relancer reprend
là où elle s'était arrêtée. Après une nouvelle collecte, elle ne calcule que
les questions nouvellement répondues. La collecte du vendredi la lance donc en
dernier (`planification/collecte.sh`), car une réponse sans vecteur n'est
jamais proposée comme source. Le coût est faible, environ un demi-centime de dollar
pour cent questions. Une question déjà calculée dont le texte
changerait garde son ancien vecteur : pour la recalculer, il faut effacer sa
ligne d'`embedding_question` et relancer.

**La recherche.** Pour une question tapée, `repondre` demande à Mistral son
vecteur, puis lit tous les vecteurs de la base dans un tableau numpy. Les
vecteurs ont tous une longueur de 1 : la similarité de deux questions est
alors le produit de leurs vecteurs, entre -1 et 1. Un seul produit
matrice-vecteur donne la similarité de la question tapée avec chacune des
questions qui ont une réponse (32 285 sur ma base le 11 décembre), et on garde
les cinq plus grandes. Sur la base de l'essai,
avec de faux vecteurs, la lecture prend de 0,55 à 0,84 seconde, le calcul
moins de 12 millisecondes (`docs/executions/2026-12-10-recherche-par-embeddings.md`).
Cette lecture recommence à chaque question, sur la page comme en commande.
Le journal écrit la similarité de chaque source trouvée, sans le texte de la
question : c'est ce qui sert à régler le seuil.

Les réglages sont dans `configuration.py`, avec leur raison : cinq sources, un
seuil de similarité, des extraits coupés à 1 500 caractères, 600 jetons au
plus pour la réponse, la température à 0. Une réponse coupée par la limite de
jetons est signalée dans le journal. Il n'y a ni conversation ni mémoire : une
question, une réponse.

**Le seuil.** Je l'ai mesuré le 11 décembre sur seize questions tapées, dix
dans le sujet et six hors sujet (une recette, le wifi, le football, la météo).
Hors sujet, la question la plus proche a une similarité de 0,745 à 0,797. Dans
le sujet, les cinquante sources trouvées vont de 0,814 à 0,904. Le seuil est à
0,81, entre les deux : en dessous, `repondre()` répond qu'elle ne sait pas, sans
demander de réponse à Mistral. Il est placé du côté bas, parce qu'une vraie
question refusée à tort perd sa réponse, alors qu'une question hors sujet
gardée à tort coûte seulement un appel, auquel Mistral répond qu'il n'a rien
trouvé. Seize questions, c'est peu : le seuil se remesure si le modèle
d'embeddings change (`docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md`).

Une même réponse de ministre sert parfois à plusieurs questions, jusqu'à 56 :
deux sources peuvent alors porter le même texte.

## Le test

**Les tests automatiques** simulent l'API : aucun appel ne part chez Mistral,
et la clé est une valeur d'essai.

```bash
uv run pytest tests/test_repondre.py tests/test_embeddings.py tests/test_reponses.py tests/test_service_ia.py tests/test_service_ia_acces.py
```

Ils couvrent :

- `repondre()` : la recherche, le seuil, « je ne sais pas », les sources et leur
  adresse (`tests/test_repondre.py`) ;
- la demande des vecteurs et leur calcul par lots (`tests/test_embeddings.py`) ;
- la page « Interroger les réponses » (`tests/test_reponses.py`) ;
- la configuration : adresse européenne, modèle figé, température ;
- le texte envoyé, sans formule ni nom de l'auteur ;
- la lecture des réponses, même vides ou mal formées ;
- les erreurs 401, 402, 403, 404, 429, 5xx et réseau ;
- le journal, sans texte ni clé ;
- la vérification de l'accès.

**Les essais réels de `repondre()`.** Le 11 décembre, j'ai mesuré la recherche
sur seize questions pour régler le seuil, puis demandé des réponses complètes
avec la commande
(`docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md`). Le
23 décembre, depuis la page, dans l'application lancée par Docker : une question
sur les maternités a reçu une réponse et cinq sources, dont quatre dans le
sujet, et une recette de tarte aux pommes a reçu « Je ne sais pas »
(`docs/executions/2026-12-23-page-des-reponses.md`, partie 11).

## Le monitorage

**Pourquoi pas de mesure Prometheus à part.** La page « Interroger les
réponses » tourne dans l'application, que Prometheus surveille déjà : une panne
de Mistral y donne un code 503, que compte l'alerte `ErreursServeur`
(`docs/surveillance.md`). Les commandes, elles, se lancent à la main ou par
la collecte du vendredi : un compteur n'aurait rien à lire entre deux passages.
Le suivi des appels tient en deux niveaux.

1. **Chaque appel** écrit une ligne dans le journal, et une ligne dans
   `resultats/appels-service-ia.csv`. Cette ligne donne la date, la
   commande, l'adresse, le modèle, la consigne, le statut, la durée, les
   jetons en entrée et en sortie, le coût estimé et l'identifiant de la
   réponse chez Mistral. Jamais le texte de la question, jamais la clé.
   Mistral conseille de garder, pour chaque appel au point d'accès européen,
   l'adresse, le modèle, l'heure et l'identifiant de la réponse : c'est ce
   fichier. Un appel en échec (5xx, réseau, 4xx) y laisse aussi sa ligne, au
   statut « erreur ». La durée est celle de l'appel, sans l'attente qui suit
   un 429. Pour la page, avec Docker, ce fichier est dans le conteneur de
   l'application (`/app/resultats/`) et disparaît quand le conteneur est
   recréé.
2. **La console de Mistral** donne la consommation vue par Mistral, à
   comparer au fichier des appels : panneau d'administration, API, Usage
   ([la page de consommation de la console de Mistral](https://admin.mistral.ai/organization/usage)).
   Elle montre le coût total et le coût par jour sur la période de
   facturation. Ils sont détaillés par modèle, par jetons en entrée et en
   sortie, et par espace de travail. La page API, Rate limits montre les
   limites de requêtes par seconde et de jetons par minute du modèle. La page
   Billing, Limits montre les plafonds de dépense.

**Pas de capture ici.** Ce dépôt ne garde aucune capture de la console de
Mistral.

**L'alerte.** La console permet un plafond de dépense par clé. Au-delà, les
appels sont refusés. C'est le seul plafond global : l'application, elle, limite
seulement chaque compte à 20 questions par heure.

Source : [Usage and rate limits sur docs.mistral.ai](https://docs.mistral.ai/admin/billing-usage/usage-limits).

## Les dépendances et les interconnexions

| Élément | Ce qu'il apporte au service |
|---|---|
| L'API de Mistral, `api.eu.mistral.ai` | le modèle Mistral Small 4, et Mistral Embed pour les vecteurs |
| La table `question` et les tables `reponse` et `embedding_question` (`bloc1_donnees/schema.sql`) | pour `repondre()` : les questions, les réponses des ministres, et le vecteur de chaque question répondue |
| L'application, `bloc3_application/app.py` | la page « Interroger les réponses », qui appelle `repondre()` |
| `bloc2_modele/preparer_texte.py` | le retrait de la formule d'ouverture, le même qu'à l'entraînement |
| `numpy` | la lecture des vecteurs et leur produit ; déjà installée avec `pandas` et `scikit-learn`, maintenant déclarée |
| `requests`, `psycopg` | l'appel au service (protocole HTTP, celui du web) et la base ; déjà utilisées par le projet |
| Le fichier `.env` | la clé `MISTRAL_API_KEY` et l'adresse de la base |

## Les données envoyées

**Pour `repondre()`, par la page ou par la commande.** Partent chez Mistral la
question tapée par la personne, une première fois seule pour calculer son
vecteur, puis avec les extraits : pour chacune des cinq sources au plus sa
référence, sa date, son titre, le début de son texte sans la formule
d'ouverture ni le nom de l'auteur quand ils sont reconnus, et le début de la
réponse du ministre avec sa date. La référence part, parce que Mistral doit la
citer. La question tapée peut contenir ce que la
personne y a mis : c'est à elle de ne pas y écrire de donnée personnelle. Si la
base n'a aucun vecteur, rien ne part. Le
journal et le fichier des appels ne gardent ni la question ni la réponse.

**Pour le calcul des vecteurs.** Partent chez Mistral le titre et le début du
texte de chaque question qui a une réponse, coupés à 1 500 caractères, sans
la formule d'ouverture ni le nom de l'auteur quand ils sont reconnus. Jamais
la référence, la date ni la réponse du ministre. Une fois pour toutes, puis
pour les questions nouvelles.

**Pourquoi pas l'auteur.** Ce qui compte est ce que dit la question, pas qui la
pose. L'auteur n'y sert donc à rien.

**Des données publiques, sauf la question tapée.** Les questions écrites et les
réponses des ministres sont publiques : le Sénat les publie sous Licence
Ouverte. La question tapée par une personne, elle, ne l'est pas.

**Le retrait de la formule d'ouverture.** Elle est retirée de 99,2 % des
textes, et reste entière dans 0,78 % (`preparer_texte.py`, mesuré le
9 décembre 2026). Dans ce cas, le texte part avec la formule. Le nom
de l'auteur est lu dans la formule. S'il est reconnu, il est retiré partout,
même quand le texte le redit plus loin (« Dès lors, M. X… »). D'autres
personnes citées dans le texte restent.

- **Où** : dans l'Union européenne et l'AELE, par le point d'accès européen.
  Les données du compte (clés, facturation, statistiques d'usage) peuvent
  être traitées ailleurs (page « Regional inference »).
- **Combien de temps** : la politique de confidentialité de Mistral est en
  vigueur depuis le 3 septembre 2026. Elle garde les entrées et les sorties de
  l'API le temps de produire la réponse, puis 30 jours glissants pour
  contrôler les abus, sauf si la conservation nulle (ZDR) est activée. Celle-ci
  se demande au support de Mistral, avec un motif
  ([Privacy Policy de Mistral](https://legal.mistral.ai/terms/privacy-policy) ;
  [Zero data retention sur docs.mistral.ai](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention)).
- **Entraînement de Mistral** : en paiement à l'usage, le client peut refuser
  que ses données servent à entraîner les modèles de Mistral. C'est le but de
  l'étape 2 de l'installation.

**Côté ParlIA.** Le fichier des appels reste dans `resultats/`, sur le poste ou dans le conteneur de l'application, hors de Git.

## Le coût

**Le prix.** Le prix public de Mistral Small 4 est de 0,15 $ par million de
jetons en entrée et 0,60 $ en sortie (fiche du modèle). Le point d'accès
européen coûte 10 % de plus : 0,165 $ et 0,66 $.

**Le calcul.** Les commandes calculent le coût de chaque appel avec les jetons
comptés par Mistral (champ `usage` de la réponse).

**Pour `repondre()`, par la page ou par la commande.** Sur les quatre réponses
réelles des 10 et 11 décembre, le message envoyé fait de 3 362 à 3 704 jetons,
et la réponse de 25 à 309 jetons. Une réponse coûte de 0,0006 $ à 0,0008 $. Le vecteur de la
question tapée coûte 0,000002 $. Avec 20 questions par heure au plus, un compte
coûte moins de 0,02 $ par heure.

**Pour le calcul des vecteurs.** Mistral Embed coûte 0,10 $ par million de
jetons ([fiche du modèle sur docs.mistral.ai](https://docs.mistral.ai/models/mistral-embed-23-12)),
0,11 $ par le point d'accès européen. Le 11 décembre, j'ai calculé les
vecteurs des 32 285 questions de ma base : 2 019 appels, 12,4 millions de
jetons, 1,37 $ en tout, en 24 minutes
(`docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md`). Ce
calcul se fait une fois ; ensuite, seules les nouvelles questions sont
envoyées.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Il n'a pas de figure. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont explicités à leur première occurrence. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
