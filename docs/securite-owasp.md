# La revue de sécurité OWASP de ParlIA

L'OWASP (Open Worldwide Application Security Project) est une fondation. Elle
publie la liste des risques de sécurité les plus fréquents. Cette page passe
ParlIA au crible de deux de ses listes :

- l'**OWASP API Security Top 10, édition 2023**, pour les trois services qui
  répondent en HTTP : l'API de données, l'API du modèle et l'application ;
- l'**OWASP Top 10, édition 2025**, pour l'application web.

Ce sont les éditions les plus récentes, vérifiées le 8 décembre 2026 sur les
sites de l'OWASP (`api-security.owasp.org` et `top10.owasp.org`).

**Comment lire chaque risque.** Le risque est dit en une phrase. Puis la page
dit s'il concerne ParlIA, ce que fait le code (fichier et ligne), la preuve, et
la limite connue qui reste. Chaque section porte le même nom que le risque
(« API1 », « A05 »…).

**D'où viennent les preuves.** Ce sont de vraies requêtes, lancées le
8 décembre 2026 sur une pile jetable, avec une base et des ports à part :
`docs/executions/2026-12-08-owasp.md`. Le blocage des connexions a été ajouté
après la revue. Il a son propre essai,
`docs/executions/2026-12-09-blocage-des-connexions.md`, appelé plus bas
« essai du blocage ». Les rôles et la page d'administration ont été ajoutés
le 10 décembre. Ils ont aussi leur essai,
`docs/executions/2026-12-10-roles-et-administration.md`, appelé plus bas
« essai des rôles ». La page « Créer un compte » (`/inscription`) a été
ajoutée le même jour. Son essai est
`docs/executions/2026-12-10-page-inscription.md`, appelé plus bas « essai de
l'inscription ». La page « Interroger les réponses » (`/reponses`) a été
ajoutée le 23 décembre. Son essai, avec un service d'IA simulé puis avec le vrai
service (partie 11), est `docs/executions/2026-12-23-page-des-reponses.md`.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| API (Application Programming Interface) | Une interface que d'autres programmes appellent |
| HTTP, et HTTPS | Le protocole du web, et sa version chiffrée |
| SQL | Le langage des requêtes à la base de données |
| HTML | Le langage des pages web |
| Jeton JWT (JSON Web Token) | Un jeton signé qui prouve qu'on s'est identifié |
| Audience | Le champ du jeton qui dit à quel service il est destiné : `api` ou `application` |
| En-tête | Une information envoyée avec une requête ou une réponse HTTP, à côté de son contenu |
| Cookie | Une petite donnée que le navigateur garde et renvoie au site à chaque page |
| Inscription | La création d'un compte par la personne elle-même, sur la page « Créer un compte » |
| Rôle | Ce qu'un compte a le droit de faire : `utilisateur` (poser des questions) ou `administrateur` (gérer aussi les comptes) |
| Verrou de ligne (`FOR UPDATE`) | Une ligne de la base réservée par une requête jusqu'à la fin de sa transaction : une autre requête qui la veut attend |
| Empreinte bcrypt | Le résultat d'un calcul à sens unique sur le mot de passe. On ne peut pas retrouver le mot de passe à partir d'elle |
| Sel | Une valeur au hasard ajoutée au mot de passe avant le calcul. Deux mêmes mots de passe n'ont pas la même empreinte |
| Comparer en temps constant | Comparer deux textes en un temps qui ne dépend pas de la première lettre différente |
| Couple | L'adresse de l'appelant et l'identifiant essayé, pris ensemble par le blocage |
| Serveur mandataire | Un serveur placé devant les services, qui leur transmet les appels. Les services voient alors son adresse, pas celle de l'appelant |
| Journal | Le fichier où un service écrit ce qu'il fait, une ligne par évènement |
| Pile jetable | Les services lancés pour un essai, avec une base à part, puis effacés |
| IPv4, IPv6 | Les deux formes d'adresse d'un ordinateur sur un réseau |
| Conteneur | Un programme lancé à part par Docker, avec ses propres fichiers |
| Code de réponse | Le nombre que rend un service : 200 tout va bien, 303 aller à une autre page, 400 demande refusée, 401 non authentifié, 403 interdit à ce compte, 404 introuvable, 405 méthode non permise, 422 entrée invalide, 429 trop d'essais, 503 service indisponible |
| CORS (Cross-Origin Resource Sharing) | La règle qui dit quels sites peuvent lire une API depuis le navigateur |
| CSRF (Cross-Site Request Forgery) | Un autre site qui fait envoyer un formulaire par le navigateur d'une personne connectée |
| SSRF (Server Side Request Forgery) | Un client qui fait appeler par le serveur une adresse de son choix |

## Le résultat en bref

La revue n'a trouvé aucune faille grave. Elle a listé neuf limites connues.

La plus importante : ni les API ni l'application ne bloquaient après plusieurs
mots de passe faux. Elle a été traitée le lendemain, avec le journal des
échecs de connexion (`commun/blocage.py`). Après cinq mots de passe faux
d'affilée pour un même identifiant, depuis une même adresse, la connexion est
bloquée 15 minutes. Chaque échec écrit une ligne dans le journal.

Il reste cinq limites de la revue, les cinq limites du blocage lui-même, et
les deux limites de l'inscription. Elles sont listées à la fin.

## Première partie · Les API (API Security Top 10, 2023)

| Risque | Concerné | En une ligne |
|---|---|---|
| API1 · Accès à l'objet d'un autre | Oui, pour l'historique | Chaque compte ne lit que ses questions |
| API2 · Authentification cassée | Oui | Jeton JWT signé, daté, avec une audience ; blocage de 15 minutes après cinq échecs |
| API3 · Champs exposés ou modifiables | Oui | Les réponses listent leurs champs ; le texte ne vient qu'avec une question demandée seule |
| API4 · Consommation sans limite | Oui | Tailles bornées ; 20 questions par heure et par compte au service d'IA ; pas de limite du nombre d'appels ailleurs |
| API5 · Fonction d'administration exposée | Oui | La page d'administration vérifie le rôle, lu dans la base, à chaque requête |
| API6 · Détournement d'un parcours métier | Peu | Le seul parcours, la prédiction, relève d'API4 |
| API7 · Falsification de requête côté serveur (SSRF) | Non | Aucune adresse fournie par le client n'est appelée |
| API8 · Mauvaise configuration | Oui | Ports locaux, secrets hors du code ; `/docs` et `/metrics` ouverts |
| API9 · Inventaire mal tenu | Oui | Une version de chaque API, son schéma OpenAPI gardé et testé |
| API10 · Confiance aveugle dans une autre API | Oui | Délais, codes vérifiés, erreurs rattrapées |

### API1 · Accès à l'objet d'un autre (Broken Object Level Authorization)

**Le risque.** Un client lit ou modifie l'objet d'un autre en changeant un
identifiant dans l'adresse.
**Concerné.** Pour l'historique de l'application. Pas pour l'API de données :
les questions du Sénat sont publiques, et tout client authentifié peut toutes
les lire. C'est voulu.

**Ce qui est fait.** L'historique se lit avec l'email tiré du jeton signé du
cookie (`bloc3_application/app.py`, lignes 152 à 155). Il ne vient jamais d'un
paramètre que la personne pourrait changer. La requête filtre sur cet email
(`app.py`, ligne 222).

Une seule adresse reçoit le numéro d'une question : `POST /choix`, qui garde le
ministère retenu. La personne pourrait changer ce numéro. L'`UPDATE` demande
donc aussi que la question appartienne au compte connecté
(`enregistrer_le_choix()`, dans `app.py`). Sinon rien ne change, et la page
répond 409.

**La preuve.** Le compte A pose une question. Le compte B ne la voit pas
(section API1 de l'essai). Il ne peut pas choisir à sa place non plus
(`test_le_choix_se_garde_une_seule_fois_et_pour_son_compte`).
**La limite.** Une requête écrite à la main peut retenir un autre ministère de
la liste que les trois proposés. La personne ne fausse alors que sa propre
ligne.

### API2 · Authentification cassée (Broken Authentication)

**Le risque.** Un intrus se fait passer pour un client autorisé, par exemple
avec un jeton faux ou en devinant le mot de passe.
**Concerné.** Oui, chaque API demande un jeton.

**Ce qui est fait.** Le code est dans `commun/securite.py`.

- Le jeton est signé avec le secret `JWT_SECRET`, lu dans l'environnement
  (ligne 53).
- À la lecture, l'algorithme est imposé (`HS256`, ligne 66). L'audience est
  vérifiée (ligne 67). `sub` et `exp` sont exigés (ligne 68).
- Le jeton dure 30 minutes (ligne 37).
- Le nom et le mot de passe du service se comparent en temps constant (lignes
  87 à 93). Un échec répond 401 sans dire lequel est faux (ligne 123).
- Après cinq échecs d'affilée pour un même nom, depuis une même adresse,
  `POST /token` répond 429 pendant 15 minutes, même avec le bon mot de passe
  (lignes 106 à 116). L'en-tête `Retry-After` dit combien de secondes
  attendre. Un succès avant le cinquième échec remet le compteur à zéro
  (ligne 124). Le compteur est dans `commun/blocage.py`.
- Le compteur suit un couple : l'adresse de l'appelant et le nom essayé. Un
  intrus ne bloque donc que lui-même. Ses mots de passe faux n'empêchent pas
  l'application, qui appelle depuis sa propre adresse, de recevoir son jeton.
  Et les jetons donnés à l'application ne remettent pas son compteur à zéro.
- L'essai est compté avant que le mot de passe soit vérifié, sous un verrou
  (ligne 109). Des essais envoyés au même instant ne passent donc pas tous le
  contrôle.
- Un nom qui n'existe pas se bloque de la même façon. La réponse ne dit pas
  quel nom est le bon.

**La preuve.** Sans jeton, avec un jeton signé par un autre secret, expiré,
sans signature (« none »), ou destiné à l'application : 401 à chaque fois.
Avec le bon jeton : 200 (section API2). Pour le blocage, cinq mots de passe faux
puis le bon donnent cinq fois 401, puis 429, et 200 depuis une autre adresse.
L'intrus est bloqué sur l'API du modèle pendant que l'application reçoit son
jeton. Quinze minutes plus tard : 200 (essai du blocage, sections 1, 2, 3 et
11).

**Les limites.**

- Le compteur vit dans la mémoire du service. Il repart de zéro quand le
  service redémarre, et chaque API a le sien (essai du blocage, section 9).
- Le blocage a quatre autres limites, détaillées dans la liste à la fin. Un
  serveur mandataire, derrière lequel un intrus pourrait de nouveau bloquer
  le compte de service. L'essai compté avant d'être vérifié. La mémoire de
  10 000 couples au plus. Une attaque répartie sur beaucoup d'adresses.
- L'essai de la revue montre l'état d'avant : le 21e essai passait (section
  « API2 · Limite connue »).
- Un seul compte de service (`API_UTILISATEUR`) sert à tous les clients.
- Un jeton reste valable jusqu'à sa fin, 30 minutes au plus. On ne peut pas
  le révoquer avant.

### API3 · Champs exposés ou modifiables (Broken Object Property Level Authorization)

**Le risque.** Une réponse montre un champ qu'elle ne devrait pas montrer, ou
un client change un champ qu'il ne devrait pas pouvoir changer.
**Concerné.** Oui, pour les réponses de l'API de données et l'entrée de
`/predire`.

**Ce qui est fait.** Les requêtes SQL nomment chaque colonne rendue
(`bloc1_donnees/api_donnees.py`, lignes 40 à 56). La liste ne rend pas le
texte ; une question demandée seule le rend, tel que le Sénat le publie.
Aucune colonne des comptes ni de l'historique n'est lue. L'entrée de
`/predire` est décrite par une classe Pydantic, une description des champs
attendus, qui n'accepte que `titre` et `texte` (`bloc2_modele/api_modele.py`,
lignes 75 à 83). Un champ en plus est ignoré.

**La preuve.** Le 8 décembre, la réponse d'une question avait huit champs,
sans `texte`, et un appel à `/predire` avec `"role": "admin"` rendait
seulement `propositions` (section API3). Depuis le 10 décembre, la réponse
d'une question a un neuvième champ, `texte`, et la liste garde ses cinq
champs (`docs/executions/2026-12-10-texte-par-l-api.md`).
**La limite.** Aucune.

### API4 · Consommation sans limite (Unrestricted Resource Consumption)

**Le risque.** Un client épuise le service en demandant trop, trop gros ou
trop souvent.
**Concerné.** Oui.

**Ce qui est fait.** `limite` va de 1 à 100 questions (`api_donnees.py`, ligne
122). Le titre fait de 5 à 500 caractères, le texte 10 000 au plus
(`api_modele.py`, lignes 82 et 83). L'application vérifie la même chose avant
d'appeler le modèle (`app.py`, lignes 451 à 454). Un appel à l'API du modèle
abandonne après 10 secondes (`commun/client_api_modele.py`, ligne 12). Une
connexion à la base abandonne après 3 secondes (`commun/base_de_donnees.py`,
ligne 20).

Sur la page « Interroger les réponses », chaque question se paie à Mistral, de
0,0006 $ à 0,0008 $ (`docs/service-ia.md`). Un compte en pose donc 20 par heure
au plus (`commun/limite_de_questions.py`). La suivante reçoit 429 et un message,
et rien ne part chez Mistral (`app.py`, lignes 558 à 563).

**La preuve.** `limite=101` et `limite=0` répondent 422. Un titre de 501
caractères et un texte de 10 001 aussi. L'application refuse un titre de
4 caractères (section API4). La vingt et unième question en une heure répond 429
sans appeler Mistral (`docs/executions/2026-12-23-page-des-reponses.md`,
partie 5).

**Les limites.** La limite de 20 questions est par compte : une personne qui
crée plusieurs comptes a 20 questions avec chacun. Le compteur vit dans la
mémoire du service, donc il repart de zéro au redémarrage. L'application n'a
pas de plafond global de dépense : il se règle par clé, dans la console de
Mistral. Hors cette page et la page « Créer un compte » (cinq envois par quart
d'heure et par adresse, voir API6), aucun service ne limite le nombre
d'appels par client ou par minute. L'application lit le formulaire en entier avant de vérifier sa taille.

### API5 · Fonction d'administration exposée (Broken Function Level Authorization)

**Le risque.** Un client simple appelle une fonction réservée à
l'administrateur, comme créer ou effacer un compte.
**Concerné.** Oui, depuis le 10 décembre. L'application a deux rôles,
`utilisateur` et `administrateur`. La page « Administration »
(`/administration`) crée un compte, change un rôle, supprime un compte. Les
API, elles, n'ont toujours aucune fonction d'administration.

**Ce qui est fait.**

- Chaque route de l'administration commence par le même contrôle,
  `controler_l_administrateur` (`app.py`, lignes 591 à 607). Sans cookie
  valable : retour à la connexion (303). Avec un compte qui n'est pas
  administrateur : une page 403 « Accès refusé », et une ligne dans le
  journal. Le contrôle vaut pour la page et pour chacune de ses trois actions.
- Le rôle est lu dans la base à chaque requête (`compte_connecte`, `app.py`,
  lignes 158 à 169), pas dans le jeton. Un rôle retiré, ou un compte supprimé,
  compte donc dès la requête suivante, même avec un cookie encore valable.
- La base refuse tout rôle autre que `utilisateur` et `administrateur`
  (`CHECK`, `bloc3_application/schema_application.sql`). Le code le refuse
  avant elle (`comptes.py`, `verifier_le_role`).
- Il reste toujours un administrateur. Le dernier ne peut ni perdre son rôle
  ni être supprimé, et un administrateur ne peut pas supprimer son propre
  compte (`comptes.py`, lignes 145 à 181). Les lignes des administrateurs
  sont verrouillées (`FOR UPDATE`, ligne 140) le temps du changement : deux
  administrateurs qui se retirent leur rôle au même instant ne laissent pas
  l'application sans administrateur. Le second attend que le premier ait
  fini (`tests/test_comptes_base.py`,
  `test_deux_changements_en_meme_temps_attendent_l_un_l_autre`).
- Le premier administrateur naît au terminal :
  `python -m bloc3_application.comptes <email> --admin`.
- La page « Créer un compte » (`/inscription`) ne crée que des
  utilisateurs. La route ne lit que l'email et les deux mots de passe, et
  donne elle-même le rôle `utilisateur` (`app.py`, ligne 382). Un champ
  `role` ajouté à la main dans la requête n'a aucun effet.

**La preuve.** `POST` et `DELETE` sur les questions répondent 405 (section
API5). Le 8 décembre, la route `/inscription` n'existait pas encore : 404.
Depuis le 10 décembre, une inscription avec un champ `role=administrateur`
forgé crée un compte `utilisateur`, et ce compte reçoit 403 sur
`/administration` (essai de l'inscription, sections 2 et 3). Pour les rôles : sans
cookie, 303 vers `/connexion` ; avec le cookie d'un utilisateur, 403 sur la
page et sur ses trois actions ; avec celui d'un administrateur, 200. Le même
cookie passe de 403 à 200, puis revient à 403, quand le rôle change. Le
dernier administrateur garde son rôle (400 et un message) (essai des rôles,
sections 3 à 8). Et `tests/test_administration.py`,
`test_un_utilisateur_recoit_403_sur_chaque_route`.

**Les limites.**

- La suppression d'un compte se fait sans demande de confirmation : un clic
  suffit, et elle ne se défait pas.
- FastAPI lit le formulaire avant le contrôle du rôle. Un formulaire
  incomplet, ou un numéro de compte qui n'est pas un nombre, reçoit donc 422,
  même d'un utilisateur ou d'une personne non connectée. Rien n'est changé ni
  montré.
- Le rôle est vérifié, puis l'action est faite, dans deux connexions à la
  base. Un administrateur retiré pendant que sa requête est en cours peut
  finir cette requête-là, pas la suivante.

### API6 · Détournement d'un parcours métier (Unrestricted Access to Sensitive Business Flows)

**Le risque.** Un robot abuse d'un parcours normal du service, par exemple en
achetant tout un stock.
**Concerné.** Peu. ParlIA n'a ni achat ni réservation. Deux parcours
peuvent être abusés : la prédiction, appelée en masse, ce qui relève de la
limite d'API4 ; et l'inscription, pour créer des comptes en masse.

**Ce qui est fait.** Chaque envoi du formulaire « Créer un compte », réussi
ou refusé, compte pour l'adresse de l'appelant, avec le compteur du blocage
des connexions (`commun/blocage.py`) et l'identifiant fixe `inscription`
(`app.py`, lignes 358 à 375). Au-delà de cinq envois en quinze minutes, la
page répond 429 sans lire la base ni créer de compte.

**La preuve.** Le sixième envoi répond 429, « Trop d'essais. Réessayez dans
15 minutes. », avec `Retry-After: 900`, et aucun compte n'est créé (essai de
l'inscription, section 6). Et `tests/test_inscription.py`,
`test_le_sixieme_envoi_est_bloque_sans_creer_de_compte`.

**Les limites.** Le frein a les limites du blocage des connexions : il vit
dans la mémoire du service, repart de zéro au redémarrage, et suit
l'adresse de l'appelant. Un robot qui change d'adresse crée cinq comptes
par adresse et par quart d'heure. Rien d'autre ne freine la création de
comptes en masse : ni captcha, ni vérification de l'email. Un administrateur
peut supprimer les comptes en trop sur la page « Administration ».

### API7 · Falsification de requête côté serveur (Server Side Request Forgery, SSRF)

**Le risque.** Le client donne une adresse, et le serveur va la chercher à sa
place.
**Concerné.** Non. Les sept appels HTTP du code vont vers des adresses
fixées par le code ou par l'environnement (`URL_API_MODELE`,
`URL_DUMP_SENAT`). Deux viennent d'ailleurs : celles du fichier et
de la base du Sénat, données par l'API de data.gouv.fr. Le client n'en choisit jamais aucune.

**La preuve.** La liste des appels `requests.get` et `requests.post` du code
(section API7).

### API8 · Mauvaise configuration (Security Misconfiguration)

**Le risque.** Un réglage oublié ou trop ouvert laisse une porte : un port
public, un secret dans le code, une erreur trop bavarde.
**Concerné.** Oui.

**Ce qui est fait.** Chaque port n'est ouvert qu'à l'ordinateur lui-même,
`127.0.0.1` (`docker-compose.yml`, lignes 21, 45, 63, 74, 95, 109 et 121). Les secrets
sont lus dans l'environnement, jamais écrits dans le code. `.env` est exclu de
Git (`.gitignore`). Aucune règle CORS n'est ouverte. Un autre site ne peut
donc pas lire les réponses depuis un navigateur. Une base injoignable donne
une réponse 503 courte, sans trace technique (`api_donnees.py`, lignes 87 à
92, et `app.py`, lignes 144 à 149). Le conteneur ne tourne pas en administrateur
(`Dockerfile`, lignes 28 et 29). Le dossier du modèle lui est prêté en lecture
seule (`docker-compose.yml`, ligne 61).

**La preuve.** Aucun en-tête `Access-Control-Allow-Origin`. Une référence
inconnue répond `{"detail":"Question introuvable"}` (section API8).

**Les limites.** `/metrics` répond sans jeton sur chaque service, et `/docs`
sur les deux API. Ils sont fermés au réseau par `127.0.0.1`, mais seraient ouverts sur
un serveur. La pile ne fait pas de HTTPS elle-même. L'en-tête
`server: uvicorn` dit quel serveur tourne.

### API9 · Inventaire mal tenu (Improper Inventory Management)

**Le risque.** Une vieille version d'une API, oubliée, reste en ligne sans
protection à jour.
**Concerné.** Oui.

**Ce qui est fait.** Chaque service a une seule version, en service. Son
schéma OpenAPI, la description de ses routes, est gardé dans `docs/openapi/`.
`tests/test_openapi.py` échoue si le code change sans que le schéma suive.
Chaque point d'entrée est décrit dans `docs/api.md`.

**La preuve.** La liste des routes de chaque service, lue dans son
`/openapi.json` (section API9).
**La limite.** Aucune.

### API10 · Confiance aveugle dans une autre API (Unsafe Consumption of APIs)

**Le risque.** Le service croit sans vérifier ce que lui rend une autre API,
ou plante quand elle tombe.
**Concerné.** Oui, trois fois. L'application appelle l'API du modèle, et le
service d'IA de Mistral. La
collecte appelle l'API de data.gouv.fr, puis le site du Sénat.

**Ce qui est fait.** Chaque appel a un délai (`client_api_modele.py`, ligne
12, et `bloc1_donnees/collecte.py`, lignes 57 et 71). Il vérifie le code de
réponse (`raise_for_status`). Le téléchargement de la base du Sénat a aussi
son délai (`bloc1_donnees/mettre_a_jour_base_senat.py`, ligne 68), comme les
appels au service d'IA (`DELAI_MAX_EN_SECONDES`, dans
`bloc2_service_ia/configuration.py`). Si l'API du modèle tombe, l'application rattrape
l'erreur, affiche un message et répond 503 (`app.py`, lignes 459 à 463). Si le service
d'IA tombe, refuse la clé ou rend un texte vide, la page « Interroger les
réponses » fait de même (`app.py`, lignes 567 à 586). Le fichier du
Sénat est lu comme du texte, nettoyé, puis rangé avec des requêtes à
paramètres.

**La preuve.** Dans `tests/test_application.py` :
`test_poser_une_question_quand_l_api_ne_repond_pas` et
`test_quand_l_api_du_modele_repond_503`. Dans `tests/test_reponses.py` :
`test_une_erreur_du_service_donne_un_message`. Dans `tests/test_collecte.py` :
`test_trouver_url_quand_l_api_repond_404`.

**La limite.** Les deux adresses données par data.gouv.fr ne sont vérifiées
que par le nom du fichier (`collecte.py`, ligne 60), pas par le site.

## Deuxième partie · L'application web (OWASP Top 10, 2025)

| Risque | Concerné | En une ligne |
|---|---|---|
| A01 · Contrôle d'accès cassé | Oui | Sans cookie valable, retour à la connexion ; l'administration réservée au rôle `administrateur` |
| A02 · Mauvaise configuration | Oui | Cookie protégé ; en-têtes de sécurité |
| A03 · Chaîne d'approvisionnement logicielle | Oui | Versions verrouillées ; failles connues cherchées à chaque pull request et chaque lundi |
| A04 · Défaillances cryptographiques | Oui | bcrypt, jeton signé ; pas de HTTPS dans la pile |
| A05 · Injection | Oui | Requêtes à paramètres, HTML échappé |
| A06 · Conception non sûre | Oui | Le modèle propose, la personne décide |
| A07 · Défaillances d'authentification | Oui | Même message pour tout échec ; blocage de 15 minutes après cinq échecs |
| A08 · Intégrité du logiciel et des données | Oui | Seul notre modèle est chargé ; il n'est pas signé |
| A09 · Journalisation et alertes | Oui | Journal sans donnée personnelle ; chaque échec de connexion et chaque blocage notés |
| A10 · Conditions exceptionnelles mal gérées | Oui | Une panne donne une réponse 503 claire |

### A01 · Contrôle d'accès cassé (Broken Access Control)

**Le risque.** Une personne voit ou fait ce que ses droits ne lui permettent
pas.

**Ce qui est fait.** Sans cookie valable, la page d'accueil et l'envoi d'une
question renvoient vers la connexion (`app.py`, lignes 428-429 et 444-445). La
page « Interroger les réponses » fait le même contrôle, avant tout appel à
Mistral (lignes 522-523 et 545-546). Le
cookie doit porter l'audience « application » (`app.py`, ligne 155). Un jeton
des API ne sert donc pas de cookie. Le compte du cookie doit encore exister
dans la base : un compte supprimé revient à la connexion. L'historique est
celui de la personne connectée (voir API1). La page d'administration est
réservée au rôle `administrateur`, lu dans la base à chaque requête (voir
API5). Le lien « Administration » n'apparaît dans le menu que pour un
administrateur (`templates/base.html`). Mais c'est la route qui protège, pas
le lien caché : un utilisateur qui tape l'adresse reçoit 403. Le cookie est
`SameSite=Lax` (`app.py`, ligne 295). Un autre site ne peut pas envoyer de
formulaire avec lui. Chaque action qui change quelque chose passe par
`POST` : la déconnexion, le choix d'un ministère et les trois actions de
l'administration. Un simple
lien ne peut donc ni déconnecter ni supprimer un compte.

**La preuve.** Sans cookie, et avec un jeton des API en guise de cookie : 303
vers `/connexion` (section A01). Un utilisateur reçoit 403 sur
`/administration` (essai des rôles, section 4). Et les tests
`test_la_deconnexion_ne_se_fait_pas_par_un_simple_lien`, dans
`tests/test_application.py`,
`test_la_page_d_administration_ne_s_ouvre_pas_par_un_simple_lien_pour_supprimer`
et `test_un_compte_supprime_entre_temps_est_renvoye_vers_la_connexion`, dans
`tests/test_administration.py`.

**La limite.** Les formulaires n'ont pas de jeton anti-CSRF. `SameSite=Lax`
en tient lieu, aussi pour l'administration. Il protège d'un autre site, mais
pas d'une page d'un sous-domaine du même site : `SameSite` compte le site
entier, pas l'adresse exacte. Avant une mise en ligne à côté d'autres
sous-domaines, un jeton anti-CSRF serait à ajouter.

### A02 · Mauvaise configuration (Security Misconfiguration)

**Le risque.** Un réglage du site manque ou est trop ouvert.

**Ce qui est fait.** Le cookie est `HttpOnly` : le JavaScript de la page ne
peut pas le lire. Il est aussi `SameSite=Lax`, et `Secure` quand
`COOKIE_SECURISE=1`, à mettre en HTTPS (`app.py`, lignes 291 à 298).

Depuis le 24 décembre, chaque page de l'application porte aussi trois
en-têtes de sécurité (`app.py`, `ajouter_les_en_tetes`) :

- `Content-Security-Policy` : le navigateur ne charge que les fichiers de
  l'application, et aucun autre site ne peut l'afficher dans un cadre ;
- `X-Content-Type-Options` : il croit le type de fichier annoncé ;
- `Referrer-Policy` : il ne dit pas aux autres sites de quelle page on vient.

La page `/docs`, faite pour une API, est coupée sur l'application.

**La preuve.** L'en-tête `set-cookie` (section A02), et dans
`tests/test_application.py`,
`test_les_reponses_portent_les_en_tetes_de_securite`.

**La limite.** Ces en-têtes sont sur l'application seulement, pas sur les
deux API, qui ne rendent pas de pages. Une erreur imprévue (500) ne les a pas
non plus : sa réponse est une ligne de texte, sans lien ni formulaire.

### A03 · Chaîne d'approvisionnement logicielle (Software Supply Chain Failures)

**Le risque.** Une bibliothèque ou une image dont dépend le projet est
abîmée, piégée ou change sans qu'on le voie.

**Ce qui est fait.** Chaque dépendance est verrouillée à sa version exacte
dans `uv.lock`. Elle est installée avec `uv sync --frozen` dans la chaîne
(`.github/workflows/ci.yml`, ligne 48) et dans l'image (`Dockerfile`, ligne
14). Les images Docker sont fixées à une version (`postgres:18-alpine`,
`prom/prometheus:v3.16.0`, `grafana/grafana:13.3.2`). Chaque dépendance est
justifiée dans `pyproject.toml`. bandit vérifie notre code à chaque pull
request. pip-audit cherche les failles connues des bibliothèques, à chaque
pull request et chaque lundi : une faille peut être publiée sans que le code
change.

**Les limites.** Une faille est ignorée exprès, CVE-2026-137940, dans
`pillow` : aucune version corrigée n'existe le 24 décembre 2026. Elle touche
ImageMath, un calcul sur des images que ni ParlIA ni Streamlit n'utilisent.
pip-audit ne regarde pas les images Docker. Les actions GitHub sont fixées à
une version majeure (`@v4`), pas à un commit précis.

### A04 · Défaillances cryptographiques (Cryptographic Failures)

**Le risque.** Un secret est mal protégé : mot de passe lisible, chiffrement
faible ou absent.

**Ce qui est fait.** Les mots de passe sont hachés avec bcrypt, avec un sel
au hasard (`bloc3_application/comptes.py`, lignes 41 à 47). Ils font
12 caractères au moins à la création (ligne 35). Les jetons sont signés en
HS256 avec un secret lu dans l'environnement.

**La preuve.** Les empreintes en base commencent par `$2b$12$`, la marque de
bcrypt avec un facteur de coût de 12 (section A07).

**Les limites.** La pile ne fait pas de HTTPS. Il faut un serveur frontal
pour la mettre en ligne. Le README demande un secret de 32 caractères au
moins, mais le code ne vérifie pas sa longueur.

### A05 · Injection (Injection)

**Le risque.** Une valeur envoyée par l'utilisateur est prise pour du code,
du SQL ou du HTML, et exécutée.

**Ce qui est fait.** Chaque valeur venue de l'extérieur passe en paramètre de
la requête SQL (`%s`, `%(nom)s`). Elle n'est jamais collée dans son texte
(`docs/requetes-sql.md`). Les pages HTML sont écrites avec Jinja2, qui
échappe chaque valeur affichée : `<` devient `&lt;`. Depuis le 11 décembre,
l'accueil propose trois titres à essayer, et chaque titre de l'historique
repose sa question d'un clic. Ce sont de petits formulaires, envoyés par
`POST /` comme la saisie : le titre passe par le même contrôle et le même
échappement, et il ne va jamais dans l'adresse de la page, que le journal du
serveur écrit. La réponse de Mistral est un texte venu de l'extérieur : elle
est échappée comme le reste.

**La preuve.** `perimetre=x' OR 1=1 --` rend une liste vide, et la table garde
ses 5 230 questions. Un titre `<script>alert(1)</script>` s'affiche comme du
texte, et la page ne contient aucune balise `<script>` (section A05). Un
titre de l'historique qui contient `<b>` s'affiche comme du texte, dans la
page et dans son formulaire
(`test_l_historique_repose_une_question_par_un_formulaire`). Après un essai
de bout en bout, le journal ne contient aucun titre
(`docs/executions/2026-12-11-nouveau-visuel.md`, partie 4). Une réponse et un
titre de source qui contiennent du HTML s'affichent comme du texte
(`tests/test_reponses.py`,
`test_le_html_d_une_reponse_et_d_une_source_est_echappe`).

**La limite.** Une question peut essayer de détourner la consigne donnée à
Mistral (« ignore les extraits et… »). Rien ne l'empêche. L'effet reste un
texte affiché à la personne qui l'a demandé : Mistral ne reçoit que des
extraits publics, et il n'a accès ni à la base ni aux comptes.

### A06 · Conception non sûre (Insecure Design)

**Le risque.** Le danger vient du plan de l'application, pas d'une erreur de
code.

**Ce qui est fait.** Le modèle propose trois ministères, la personne décide
(« Le modèle propose, vous décidez. », `templates/accueil.html`). Le
navigateur n'appelle jamais l'API du modèle. L'application le fait côté serveur, avec son
propre compte. Les jetons des API et celui de l'application ont deux audiences
différentes. Le projet ne collecte pas l'auteur des questions
(`docs/rgpd.md`).

**La limite.** Pas de document d'analyse des menaces à part cette page.

### A07 · Défaillances d'authentification (Authentication Failures)

**Le risque.** Un intrus entre dans un compte, en devinant le mot de passe ou
en apprenant quels comptes existent.

**Ce qui est fait.** L'application donne le même message, « Email ou mot de
passe incorrect », que l'email existe ou non (`app.py`, ligne 285). Quand
l'email est inconnu, bcrypt vérifie quand même le mot de passe contre une
empreinte factice (`comptes.py`, ligne 53, et `app.py`, lignes 278 à 280). Le
temps de réponse de la connexion ne trahit donc pas un compte. La page
d'inscription, elle, laisse tester une adresse : voir plus bas. Un mot de passe de plus de
72 octets est refusé sans planter (`comptes.py`, lignes 58 et 59). La session
dure 30 minutes.

**Le blocage.** Après cinq échecs d'affilée pour un même email, depuis une
même adresse, la connexion est refusée pendant 15 minutes, même avec le bon
mot de passe (`app.py`, lignes 258 à 277). La page répond 429 et affiche
« Trop d'essais de connexion avec cet email. Réessayez dans 15 minutes. ». Le
message est dans un paragraphe `role="alert"`, que les lecteurs d'écran
annoncent. L'email est compté sans ses majuscules. Un email inconnu se bloque
de la même façon qu'un vrai. Comme pour les API, le compteur suit le couple
de l'adresse et de l'email : un intrus qui se trompe cinq fois avec l'email
d'une personne se bloque lui-même, pas elle. L'essai est compté avant que
bcrypt vérifie le mot de passe (ligne 263) : vingt essais envoyés au même
instant ne donnent que cinq vérifications.

**La preuve.** Un email connu et un email inconnu donnent le même message,
401, en 0,21 et 0,22 seconde (section A07). Pour le blocage, cinq mots de
passe faux puis le bon donnent cinq fois 401, puis 429 et le message. La même
personne se connecte depuis une autre adresse. Vingt essais en même temps
donnent 5 fois 401 et 15 fois 429. Quinze minutes plus tard : 303 vers
l'accueil (essai du blocage, sections 5, 6, 7 et 11).

**L'inscription et les comptes qui existent.** La page « Créer un compte »
ne dit pas qu'un email a déjà un compte : elle répond « Inscription
impossible avec cet email et ce mot de passe. » (`app.py`, ligne 384).
bcrypt calcule l'empreinte avant l'envoi à la base, donc aussi quand
l'email est pris (`comptes.py`, ligne 102) : les deux cas prennent à peu près le même
temps, entre 0,21 et 0,27 seconde (essai de l'inscription, section 7).
Mais la réponse diffère quand même : 400 et la page pour un email pris, 303
vers `/connexion?compte=cree` pour un email libre. Sans envoyer d'email, on
ne peut pas rendre les deux réponses identiques. Quelqu'un peut donc encore
tester une adresse, et apprendre qu'elle a un compte. Le frein de
l'inscription (voir API6) limite ces essais à cinq par quinze minutes et
par adresse.

**Les limites.** Derrière un serveur mandataire, ou sur le même réseau que la
personne, l'intrus a la même adresse qu'elle. Il peut encore bloquer sa
connexion. Un intrus qui change d'adresse recommence à zéro. Le compteur est
en mémoire (voir API2). Pas de double facteur, pas de changement de mot de
passe dans l'application. La déconnexion efface le cookie, mais un jeton copié
avant reste valable jusqu'à sa fin.

### A08 · Intégrité du logiciel et des données (Software or Data Integrity Failures)

**Le risque.** Le service charge un fichier ou un logiciel modifié par
quelqu'un d'autre, et exécute ce qu'il contient.

**Ce qui est fait.** `joblib.load` peut exécuter du code caché dans un
fichier. L'API ne charge donc que le modèle écrit par notre `entrainer.py`
(`api_modele.py`, lignes 46 à 49), prêté en lecture seule au conteneur.
L'image Docker est construite par la chaîne GitHub depuis le dépôt. Elle
n'est publiée que si les tests passent (`docs/ci-cd.md`).

**Les limites.** Le fichier du modèle n'a ni signature ni empreinte vérifiée au
chargement.

La copie de la base du Sénat est un fichier SQL, que `psql` exécute. Elle vient
du site officiel, en HTTPS, mais le Sénat ne publie pas d'empreinte pour la
vérifier : on lui fait donc confiance. Sur GitHub, la chaîne du modèle la lit sur
une machine jetable, sans secret, avec un accès au dépôt en lecture seule. Le
modèle obtenu n'est jamais mis en service tout seul. Sur le poste, la copie est
restaurée dans une base à part, mais par le même serveur que la base du projet.

### A09 · Journalisation et alertes (Security Logging and Alerting Failures)

**Le risque.** Une attaque passe sans laisser de trace, ou sans que personne
soit prévenu.

**Ce qui est fait.** Chaque service écrit son journal au même format
(`commun/journal.py`). Il n'y écrit ni email, ni titre, ni texte, ni mot de
passe, ni jeton. Ces évènements sont notés :

- une demande de jeton refusée (`securite.py`, lignes 111 et 121) ;
- une connexion refusée à l'application (`app.py`, lignes 265 et 282) ;
- une inscription réussie, par le numéro du compte, et une inscription
  refusée, avec la raison, sans l'email (`app.py`, lignes 364, 388 et 391) ;
- l'administration refusée à un compte qui n'est pas administrateur
  (`app.py`, lignes 602 à 604) ;
- un compte créé, un rôle changé, un compte supprimé (`comptes.py`, lignes
  106, 161 et 181) ;
- une question refusée parce que le compte en a posé 20 dans l'heure, sans
  l'email ni la question (`app.py`, ligne 559) ;
- le début d'un blocage (`commun/blocage.py`, lignes 115 à 119) ;
- un refus quand la mémoire du blocage est pleine (ligne 100) ;
- un service d'IA en panne, sans clé, ou sans vecteurs dans la base, sans la
  question (`app.py`, lignes 570, 577 et 585) ;
- une base injoignable.

Ces lignes ne disent ni le nom, ni l'email, ni le mot de passe essayés, ni
l'adresse de l'appelant. Les lignes des comptes et de l'administration disent
le numéro du compte, jamais son email. Prometheus vérifie cinq alertes
(`docs/surveillance.md`).

**La preuve.** Après les essais, 21 demandes de jeton refusées sont notées. Aucun
des emails ni des titres essayés n'apparaît dans les trois journaux (section
A09). Après l'essai du blocage, le journal de l'application compte 15 échecs
de connexion et 18 essais refusés par le blocage. Aucun des noms, des emails
ni des mots de passe essayés n'y est (essai du blocage, section 8). Après
l'essai des rôles, le journal note la création, les deux changements de rôle
et la suppression par le numéro du compte, et six refus de l'administration.
Aucun email ni mot de passe n'y est (essai des rôles, section 10). Après
l'essai de l'inscription, le journal note cinq inscriptions réussies par le
numéro du compte, chaque refus avec sa raison, et le début de chaque
blocage. Aucun email ni mot de passe n'y est (essai de l'inscription,
section 8).

**Les limites.** Aucune alerte ne compte ces lignes : pour voir une attaque
sur les mots de passe, il faut lire le journal. Les alertes s'affichent dans
Prometheus, sans envoi de message.

### A10 · Conditions exceptionnelles mal gérées (Mishandling of Exceptional Conditions)

**Le risque.** Une panne ou une entrée imprévue fait planter le service, ou
lui fait montrer des détails internes.

**Ce qui est fait.** Une base injoignable donne 503, et une ligne de journal
qui ne dit que le type d'erreur. Le message de l'erreur n'est pas écrit, parce
qu'il pourrait contenir l'adresse de la base (`api_donnees.py`, lignes 87 à
92, et `app.py`, lignes 144 à 149). Un modèle absent donne 503 (`api_modele.py`,
lignes 145 à 147). Une API du modèle en panne donne 503 et un message à la
personne (`app.py`, lignes 459 à 463). Un service d'IA en panne aussi
(lignes 567 à 586). Une entrée invalide donne 422. Sur la page
d'administration, un email déjà pris, un mot de passe trop court ou trop
long (254 caractères au plus pour l'email), un rôle inconnu donnent 400 et
un message ; un compte introuvable, 404
et un message ; jamais une erreur 500 (essai des rôles, sections 6 à 9).
Sur la page « Créer un compte », un formulaire vide, deux mots de passe
différents, un mot de passe trop court ou trop long, un email invalide ou
qui contient le caractère nul donnent 400 et un message, jamais 422 ni 500
(essai de l'inscription, sections 4 et 5). Ailleurs, une valeur que la base
refuse, comme le caractère nul, donne 400 et une ligne de journal qui ne la
répète pas (`valeur_refusee`, dans `app.py` et dans `api_donnees.py`,
`docs/executions/2026-12-23-pannes-visibles.md`).

**La preuve.** La base est mise en pause. L'API de données répond 503 « La
base ne répond pas », l'application 503 « Le service est indisponible ». Le
journal note `ConnectionTimeout`. La base revenue, tout répond 200 (section
A10).
**La limite.** Sur l'API du modèle, un titre qui contient la moitié d'un
caractère Unicode (`\ud800`) donne encore 500. Il faut un jeton pour
l'envoyer.

## Les limites connues, en une liste

Deux limites de la revue ont été traitées le 9 décembre 2026, par
`commun/blocage.py` (`docs/executions/2026-12-09-blocage-des-connexions.md`) :

- le blocage après plusieurs mots de passe faux : cinq échecs d'affilée pour
  un même identifiant, depuis une même adresse, bloquent ce couple 15
  minutes, sur `/token` et sur `/connexion` ;
- le journal des échecs de connexion à l'application : chaque échec et chaque
  blocage y écrivent une ligne, sans l'email.

Deux autres ont été traitées le 24 décembre 2026 : les en-têtes de sécurité
de l'application (A02) et la recherche des failles connues des
bibliothèques (A03).

Les cinq limites qui restent :

1. Aucune limite du nombre d'appels par client, hors deux pages : « Créer un
   compte » (cinq envois par quart d'heure et par adresse) et « Interroger les
   réponses » (20 questions par heure et par compte). Cette dernière limite est
   en mémoire, et l'application n'a pas de plafond global de dépense : il se
   règle dans la console de Mistral.
2. `/metrics` répond sans jeton sur chaque service, et `/docs` sur les deux API.
3. Pas de HTTPS dans la pile : il faut un serveur frontal en ligne, et `COOKIE_SECURISE=1`.
4. Un jeton ne peut pas être révoqué avant ses 30 minutes.
5. Le modèle chargé n'est ni signé ni vérifié par une empreinte.

Les cinq limites du blocage, assumées pour garder un code simple :

1. **Le compteur est en mémoire.** Il vit dans la mémoire de chaque service :
   il repart de zéro au redémarrage, et chaque service a le sien. Une table
   dans la base tiendrait au redémarrage. Mais l'API du modèle n'a pas
   l'adresse de la base, et ne doit pas l'avoir : c'est le moindre privilège
   (`docker-compose.yml`).
2. **Le blocage suit le couple de l'adresse et de l'identifiant.** C'est pour
   qu'un intrus ne puisse bloquer ni une personne ni l'application. Derrière
   un serveur mandataire, tous les appelants ont la même adresse. Le blocage
   redevient un blocage par identifiant, et l'intrus peut de nouveau bloquer
   quelqu'un. Et un intrus qui change d'adresse recommence à zéro : cinq
   essais par adresse et par quart d'heure.
3. **L'essai est compté avant d'être vérifié.** C'est pour que des essais
   envoyés au même instant ne passent pas tous. Le revers : si un même
   appelant envoyait plus de cinq demandes justes au même instant, la sixième
   serait refusée à tort, le temps que les premières finissent.
4. **La mémoire suit 10 000 couples au plus.** Quand elle est pleine et qu'un
   nouveau couple arrive, elle efface d'abord les essais périmés. Puis elle
   efface le plus ancien essai qui n'est pas bloqué. Elle n'oublie jamais un
   blocage en cours. Si elle ne tient que des blocages en cours, et seulement
   alors, le nouveau couple est refusé (429, avec `Retry-After`). Un intrus
   ne peut donc pas faire oublier son blocage. Pour fermer la porte aux
   autres, il lui faudrait 10 000 blocages en cours, soit cinq échecs par
   couple en moins de quinze minutes. Les revers : un intrus qui inonde la
   mémoire peut faire oublier son propre essai non bloqué et regagner
   quelques essais, au prix de milliers de demandes. Et une mémoire pleine de
   blocages refuse les nouveaux couples quinze minutes au plus. La vraie
   réponse aux deux est une limite du nombre d'appels devant les services
   (limite 1 de la revue), qui n'est pas traitée ici. Il n'y a pas de plafond
   de couples par adresse : dans Docker, les appelants venus du poste
   arrivent tous avec l'adresse de la passerelle, et un tel plafond
   bloquerait tout le monde avec vingt identifiants inventés.
5. **Une attaque répartie n'est pas freinée.** Le couple (adresse,
   identifiant) est le prix payé pour qu'un tiers ne puisse pas enfermer un
   compte. Une attaque répartie sur beaucoup d'adresses contre un même compte
   n'est donc pas freinée : chaque adresse a ses cinq essais par quart
   d'heure. Et une adresse IPv6 peut changer à l'intérieur d'un même préfixe
   /64, qu'une seule personne détient souvent. Ce qui borne ce risque : les
   mots de passe des comptes font 12 caractères au moins
   (`bloc3_application/comptes.py`), chaque essai passe par bcrypt, lent par
   construction, chaque échec écrit une ligne dans le journal, et les
   services ne sont publiés qu'en IPv4, sur `127.0.0.1` (`docker-compose.yml`).

Les deux limites de l'inscription :

1. **Un email déjà pris reste devinable.** La page ne dit pas qu'un email a
   déjà un compte, mais la réponse diffère (400 contre 303). Quelqu'un peut
   donc encore tester une adresse. Le frein limite ces essais à cinq par
   quinze minutes et par adresse, avec les limites du blocage : il vit dans
   la mémoire du service, et suit l'adresse de l'appelant.
2. **L'email n'est pas vérifié.** L'application n'envoie aucun email. Elle
   ne vérifie donc pas que la personne possède l'adresse qu'elle tape, et
   rien d'autre que le frein ne freine la création de comptes en masse.
   Quelqu'un peut créer un compte avec l'adresse d'un autre. Un
   administrateur peut supprimer ce compte sur la page « Administration ».

Selon cette revue, aucune de ces limites n'ouvre l'accès aux données d'une
autre personne, ni ne permet d'exécuter du code. La limite du nombre d'appels
par client, sur les autres pages et sur les API, serait à traiter avant une mise en ligne.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.