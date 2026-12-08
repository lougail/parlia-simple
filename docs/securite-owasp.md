# La revue de sécurité OWASP de ParlIA

L'OWASP (Open Worldwide Application Security Project) est une fondation qui
publie la liste des risques de sécurité les plus fréquents. Ce document passe
ParlIA au crible de deux de ses listes.

Les sigles du document :

- API (Application Programming Interface) : une interface que d'autres
  programmes appellent ;
- HTTP, et HTTPS sa version chiffrée : le protocole du web ;
- JWT (JSON Web Token) : un jeton signé qui prouve qu'on s'est identifié ;
- SQL : le langage des requêtes à la base de données ;
- HTML : le langage des pages web.

Les deux listes :

- l'**OWASP API Security Top 10, édition 2023**, pour les trois services qui
  répondent en HTTP : l'API de données, l'API du modèle et l'application ;
- l'**OWASP Top 10, édition 2025**, pour l'application web.

Ce sont les éditions les plus récentes, vérifiées le 8 décembre 2026 sur les
sites de l'OWASP (`api-security.owasp.org` et `top10.owasp.org`).

Pour chaque risque : s'il concerne ParlIA, ce que fait le code (fichier et
ligne), la preuve, et ce qui reste comme limite connue. Les preuves sont de
vraies requêtes, lancées le 8 décembre 2026 sur une pile jetable (une base et
des ports à part) : `docs/executions/2026-12-08-owasp.md`. Chaque section de
ce fichier porte le même nom que le risque (« API1 », « A05 »…).

## Le résultat en bref

La revue n'a trouvé aucune faille grave : aucun code n'est corrigé dans ce
lot. Elle laisse neuf limites connues, listées à la fin. La plus importante :
ni les API ni l'application ne bloquent après plusieurs mots de passe faux.

## Première partie · Les API (API Security Top 10, 2023)

| Risque | Concerné | En une ligne |
|---|---|---|
| API1 · Accès à l'objet d'un autre | Oui, pour l'historique | Chaque compte ne lit que ses questions |
| API2 · Authentification cassée | Oui | Jeton JWT signé, daté, avec une audience ; pas de blocage après des échecs |
| API3 · Champs exposés ou modifiables | Oui | Les réponses listent leurs champs ; le texte n'est pas rendu |
| API4 · Consommation sans limite | Oui | Tailles bornées ; pas de limite du nombre d'appels |
| API5 · Fonction d'administration exposée | Non | Aucune fonction d'administration en HTTP |
| API6 · Détournement d'un parcours métier | Peu | Le seul parcours, la prédiction, relève d'API4 |
| API7 · Falsification de requête côté serveur (SSRF) | Non | Aucune adresse fournie par le client n'est appelée |
| API8 · Mauvaise configuration | Oui | Ports locaux, secrets hors du code ; `/docs` et `/metrics` ouverts |
| API9 · Inventaire mal tenu | Oui | Une version de chaque API, son schéma OpenAPI gardé et testé |
| API10 · Confiance aveugle dans une autre API | Oui | Délais, codes vérifiés, erreurs rattrapées |

### API1 · Accès à l'objet d'un autre (Broken Object Level Authorization)

Le risque : un client lit ou modifie l'objet d'un autre en changeant un
identifiant dans l'adresse.

- **Concerné** : pour l'historique de l'application. Pas pour l'API de
  données : les questions du Sénat sont publiques, tout client authentifié
  peut toutes les lire, c'est voulu.
- **Ce que fait le code** : l'historique se lit avec l'email tiré du jeton
  signé du cookie (`bloc3_application/app.py`, lignes 54 à 57), jamais d'un
  paramètre que la personne pourrait changer. La requête filtre sur cet email
  (`app.py`, ligne 80).
- **Preuve** : le compte A pose une question ; le compte B ne la voit pas
  (section API1 de l'essai).
- **Limite** : aucune.

### API2 · Authentification cassée (Broken Authentication)

- **Concerné** : oui, chaque API demande un jeton.
- **Ce que fait le code** (`commun/securite.py`) :
  - le jeton est signé avec le secret `JWT_SECRET`, lu dans l'environnement (ligne 47) ;
  - à la lecture, l'algorithme est imposé (`HS256`, ligne 60), l'audience
    vérifiée (ligne 61), et `sub` et `exp` sont exigés (ligne 62) ;
  - il dure 30 minutes (ligne 31) ;
  - le nom et le mot de passe du service se comparent en temps constant
    (lignes 81 à 87), et un échec répond 401 sans dire lequel est faux (ligne 98).
- **Preuve** : sans jeton, avec un jeton signé par un autre secret, expiré,
  sans signature (« none »), ou destiné à l'application : 401 à chaque fois.
  Avec le bon jeton : 200 (section API2).
- **Limites** :
  - après 20 mots de passe faux de suite, le 21e essai, juste, passe : aucun
    blocage ni ralentissement (section « API2 · Limite connue ») ;
  - un seul compte de service (`API_UTILISATEUR`) pour tous les clients ;
  - un jeton reste valable jusqu'à sa fin, 30 minutes au plus : on ne peut pas
    le révoquer avant.

### API3 · Champs exposés ou modifiables (Broken Object Property Level Authorization)

- **Concerné** : oui, les réponses de l'API de données et l'entrée de `/predire`.
- **Ce que fait le code** : les requêtes SQL nomment chaque colonne rendue
  (`bloc1_donnees/api_donnees.py`, lignes 37 à 53). Le texte de la question,
  qui commence par le nom de son auteur, n'y est pas. L'entrée de `/predire`
  est décrite par une classe Pydantic qui n'accepte que `titre` et `texte`
  (`bloc2_modele/api_modele.py`, lignes 67 à 75) : un champ en plus est ignoré.
- **Preuve** : la réponse d'une question a huit champs, sans `texte` ; un
  appel à `/predire` avec `"role": "admin"` rend seulement `propositions` (section API3).
- **Limite** : aucune.

### API4 · Consommation sans limite (Unrestricted Resource Consumption)

- **Concerné** : oui.
- **Ce que fait le code** :
  - `limite` va de 1 à 100 questions (`api_donnees.py`, ligne 114) ;
  - le titre fait de 5 à 500 caractères, le texte 10 000 au plus
    (`api_modele.py`, lignes 74 et 75), et l'application vérifie la même chose
    avant d'appeler le modèle (`app.py`, lignes 163 à 166) ;
  - un appel à l'API du modèle abandonne après 10 secondes
    (`commun/client_api_modele.py`, ligne 12), une connexion à la base après
    3 secondes (`commun/base_de_donnees.py`, ligne 20).
- **Preuve** : `limite=101` et `limite=0` répondent 422 ; un titre de 501
  caractères et un texte de 10 001 aussi ; l'application refuse un titre de
  4 caractères (section API4).
- **Limites** : aucun service ne limite le nombre d'appels par client ou par
  minute ; l'application lit le formulaire en entier avant de vérifier sa taille.

### API5 · Fonction d'administration exposée (Broken Function Level Authorization)

- **Concerné** : non. Aucune route ne crée, ne modifie ni n'efface une donnée,
  sauf l'historique de la personne connectée. Les comptes se créent en ligne
  de commande (`bloc3_application/comptes.py`), et s'effacent de même
  (`bloc3_application/tri_des_donnees.py`).
- **Preuve** : `POST` et `DELETE` sur les questions répondent 405 (méthode non
  permise) ; `/inscription` n'existe pas, 404 (section API5).
- **Limite** : un seul rôle ; l'administrateur passe par le terminal.

### API6 · Détournement d'un parcours métier (Unrestricted Access to Sensitive Business Flows)

- **Concerné** : peu. ParlIA n'a ni achat, ni réservation, ni inscription en
  ligne. Le seul parcours est la prédiction : l'abus possible serait de
  l'appeler en masse, ce qui relève de la limite d'API4.

### API7 · Falsification de requête côté serveur (Server Side Request Forgery, SSRF)

Le risque : le client donne une adresse, et le serveur va la chercher à sa place.

- **Concerné** : non. Les quatre appels HTTP du code vont vers des adresses
  fixées par le code ou par l'environnement (`URL_API_MODELE`), jamais par le client.
- **Preuve** : la liste des appels `requests.get` et `requests.post` du code (section API7).

### API8 · Mauvaise configuration (Security Misconfiguration)

- **Concerné** : oui.
- **Ce que fait le code** :
  - chaque port n'est ouvert qu'à l'ordinateur lui-même, `127.0.0.1`
    (`docker-compose.yml`, lignes 20, 42, 58, 69, 85) ;
  - les secrets sont lus dans l'environnement, jamais écrits dans le code ;
    `.env` est exclu de Git (`.gitignore`) ;
  - aucune règle CORS n'est ouverte : un autre site ne peut pas lire les
    réponses depuis un navigateur (CORS, Cross-Origin Resource Sharing : la
    règle qui dit quels sites peuvent lire une API depuis le navigateur) ;
  - une base injoignable donne une réponse 503 courte, sans trace technique
    (`api_donnees.py`, lignes 84 à 89 ; `app.py`, lignes 46 à 51) ;
  - le conteneur ne tourne pas en administrateur (`Dockerfile`, lignes 26 et 27),
    et le dossier du modèle lui est prêté en lecture seule (`docker-compose.yml`, ligne 56).
- **Preuve** : aucune en-tête `Access-Control-Allow-Origin` ; une référence
  inconnue répond `{"detail":"Question introuvable"}` (section API8).
- **Limites** : `/docs` et `/metrics` répondent sans jeton sur chaque service
  (fermés au réseau par `127.0.0.1`, mais ouverts sur un serveur) ; la pile
  ne fait pas de HTTPS elle-même ; l'en-tête `server: uvicorn` dit quel serveur tourne.

### API9 · Inventaire mal tenu (Improper Inventory Management)

- **Concerné** : oui.
- **Ce que fait le code** : chaque service a une seule version, en service.
  Son schéma OpenAPI est gardé dans `docs/openapi/`, et
  `tests/test_openapi.py` échoue si le code change sans que le schéma suive.
  Chaque point d'entrée est décrit dans `docs/api.md`.
- **Preuve** : la liste des routes de chaque service, lue dans son `/openapi.json` (section API9).
- **Limite** : aucune.

### API10 · Confiance aveugle dans une autre API (Unsafe Consumption of APIs)

- **Concerné** : oui, deux fois. L'application appelle l'API du modèle ; la
  collecte appelle l'API de data.gouv.fr, puis le site du Sénat.
- **Ce que fait le code** :
  - chaque appel a un délai (`client_api_modele.py`, ligne 12 ;
    `bloc1_donnees/collecte.py`, lignes 51 et 65) et vérifie le code de
    réponse (`raise_for_status`) ;
  - si l'API du modèle tombe, l'application rattrape l'erreur et affiche un
    message (`app.py`, lignes 171 à 174) ;
  - le fichier du Sénat est lu comme du texte, nettoyé, puis rangé avec des
    requêtes à paramètres.
- **Preuve** : `tests/test_application.py`, `test_poser_une_question_quand_l_api_ne_repond_pas`
  et `test_quand_l_api_du_modele_repond_503` ; `tests/test_collecte.py`,
  `test_trouver_url_quand_l_api_repond_404`.
- **Limite** : l'adresse du fichier donnée par data.gouv.fr n'est vérifiée
  que par son nom de fichier (`collecte.py`, ligne 54), pas par son site.

## Deuxième partie · L'application web (OWASP Top 10, 2025)

| Risque | Concerné | En une ligne |
|---|---|---|
| A01 · Contrôle d'accès cassé | Oui | Sans cookie valable, retour à la connexion |
| A02 · Mauvaise configuration | Oui | Cookie protégé ; pas d'en-têtes de sécurité |
| A03 · Chaîne d'approvisionnement logicielle | Oui | Versions verrouillées ; pas d'analyse des dépendances |
| A04 · Défaillances cryptographiques | Oui | bcrypt, jeton signé ; pas de HTTPS dans la pile |
| A05 · Injection | Oui | Requêtes à paramètres, HTML échappé |
| A06 · Conception non sûre | Oui | Le modèle propose, la personne décide |
| A07 · Défaillances d'authentification | Oui | Même message pour tout échec ; pas de blocage |
| A08 · Intégrité du logiciel et des données | Oui | Seul notre modèle est chargé ; il n'est pas signé |
| A09 · Journalisation et alertes | Oui | Journal sans donnée personnelle ; échec de connexion non journalisé |
| A10 · Conditions exceptionnelles mal gérées | Oui | Une panne donne une réponse 503 claire |

### A01 · Contrôle d'accès cassé (Broken Access Control)

- **Ce que fait le code** : sans cookie valable, la page d'accueil et l'envoi
  d'une question renvoient vers la connexion (`app.py`, lignes 136-137 et
  157-158). Le cookie doit porter l'audience « application » (`app.py`,
  ligne 57) : un jeton des API ne sert pas de cookie. L'historique est celui
  de la personne connectée (voir API1). Le cookie est `SameSite=Lax`
  (`app.py`, ligne 117) : un autre site ne peut pas envoyer de formulaire
  avec lui. La déconnexion se fait par un formulaire, pas par un lien.
- **Preuve** : sans cookie, et avec un jeton des API en guise de cookie :
  303 vers `/connexion` (section A01) ; `tests/test_application.py`,
  `test_la_deconnexion_ne_se_fait_pas_par_un_simple_lien`.
- **Limite** : les formulaires n'ont pas de jeton anti-falsification (CSRF,
  Cross-Site Request Forgery) ; `SameSite=Lax` en tient lieu.

### A02 · Mauvaise configuration (Security Misconfiguration)

- **Ce que fait le code** : le cookie est `HttpOnly` (le JavaScript de la page
  ne peut pas le lire), `SameSite=Lax`, et `Secure` quand
  `COOKIE_SECURISE=1`, à mettre en HTTPS (`app.py`, lignes 113 à 120).
- **Preuve** : l'en-tête `set-cookie` (section A02).
- **Limites** : aucun en-tête de sécurité (`Content-Security-Policy`,
  `X-Frame-Options`, `X-Content-Type-Options`) : la page pourrait être
  affichée dans le cadre d'un autre site ; `/docs` de l'application répond 200
  (section « A02 · Limite connue »).

### A03 · Chaîne d'approvisionnement logicielle (Software Supply Chain Failures)

- **Ce que fait le code** : chaque dépendance est verrouillée à sa version
  exacte dans `uv.lock`, installée avec `uv sync --frozen` dans la chaîne
  (`.github/workflows/ci.yml`, ligne 45) et dans l'image (`Dockerfile`,
  ligne 14). Les images Docker sont fixées à une version (`postgres:18-alpine`,
  `prom/prometheus:v3.16.0`, `grafana/grafana:13.3.2`). Chaque dépendance est
  justifiée dans `pyproject.toml`. bandit vérifie notre code à chaque pull request.
- **Limites** : rien ne cherche les failles connues des dépendances (par
  exemple pip-audit ou Dependabot) ; les actions GitHub sont fixées à une
  version majeure (`@v4`), pas à un commit précis.

### A04 · Défaillances cryptographiques (Cryptographic Failures)

- **Ce que fait le code** : les mots de passe sont hachés avec bcrypt, avec
  un sel au hasard (`bloc3_application/comptes.py`, lignes 19 à 25) ; 12
  caractères au moins à la création (ligne 15). Les jetons sont signés en
  HS256 avec un secret lu dans l'environnement.
- **Preuve** : les empreintes en base commencent par `$2b$12$`, la marque de
  bcrypt avec un facteur de coût de 12 (section A07).
- **Limites** : la pile ne fait pas de HTTPS ; il faut un serveur frontal pour
  la mettre en ligne. Le README demande un secret de 32 caractères au moins,
  mais le code ne vérifie pas sa longueur.

### A05 · Injection (Injection)

- **Ce que fait le code** : chaque valeur venue de l'extérieur passe en
  paramètre de la requête SQL (`%s`, `%(nom)s`), jamais collée dans son texte
  (`docs/requetes-sql.md`). Les pages HTML sont écrites avec Jinja2, qui
  échappe chaque valeur affichée : `<` devient `&lt;`.
- **Preuve** : `perimetre=x' OR 1=1 --` rend une liste vide, et la table
  garde ses 5 230 questions ; un titre `<script>alert(1)</script>` s'affiche
  comme du texte, et la page ne contient aucune balise `<script>` (section A05).
- **Limite** : aucune.

### A06 · Conception non sûre (Insecure Design)

- **Ce que fait le code** : le modèle propose trois ministères, la personne
  décide (« Le modèle propose, vous décidez. », `templates/accueil.html`). Le
  navigateur n'appelle jamais l'API du modèle : l'application le fait côté
  serveur, avec son propre compte. Les jetons des API et celui de
  l'application ont deux audiences différentes. Le projet ne collecte pas
  l'auteur des questions (`docs/rgpd.md`).
- **Limite** : pas de document d'analyse des menaces à part ce fichier.

### A07 · Défaillances d'authentification (Authentication Failures)

- **Ce que fait le code** : le même message, « Email ou mot de passe
  incorrect », que l'email existe ou non (`app.py`, ligne 108). Quand l'email
  est inconnu, bcrypt vérifie quand même le mot de passe contre une empreinte
  factice (`comptes.py`, ligne 31 ; `app.py`, lignes 104 à 106) : le temps de
  réponse ne trahit pas un compte. Un mot de passe de plus de 72 octets est
  refusé sans planter (`comptes.py`, lignes 36 et 37). La session dure 30 minutes.
- **Preuve** : un email connu et un email inconnu donnent le même message,
  401, en 0,21 et 0,22 seconde (section A07).
- **Limites** : aucun blocage après plusieurs échecs, pas de double facteur,
  pas de changement de mot de passe dans l'application ; la déconnexion
  efface le cookie, mais un jeton copié avant reste valable jusqu'à sa fin.

### A08 · Intégrité du logiciel et des données (Software or Data Integrity Failures)

- **Ce que fait le code** : `joblib.load` peut exécuter du code caché dans un
  fichier. L'API ne charge donc que le modèle écrit par notre `entrainer.py`
  (`api_modele.py`, lignes 38 à 41), prêté en lecture seule au conteneur.
  L'image Docker est construite par la chaîne GitHub depuis le dépôt, et
  publiée seulement si les tests passent (`docs/ci-cd.md`).
- **Limite** : le fichier du modèle n'a ni signature ni empreinte vérifiée au chargement.

### A09 · Journalisation et alertes (Security Logging and Alerting Failures)

- **Ce que fait le code** : chaque service écrit son journal au même format
  (`commun/journal.py`), sans email, titre, texte, mot de passe ni jeton. Une
  demande de jeton refusée est notée (`securite.py`, ligne 97), comme une base
  injoignable. Prometheus vérifie quatre alertes (`docs/surveillance.md`).
- **Preuve** : après les essais, 21 demandes de jeton refusées sont notées, et
  aucun des emails ni des titres essayés n'apparaît dans les trois journaux (section A09).
- **Limites** : un échec de connexion à l'application n'est pas noté (le
  journal de l'application ne contient aucune ligne pour ces échecs) : on ne
  verrait pas une attaque sur les mots de passe. Les alertes s'affichent dans
  Prometheus, sans envoi de message.

### A10 · Conditions exceptionnelles mal gérées (Mishandling of Exceptional Conditions)

- **Ce que fait le code** : une base injoignable donne 503 et une ligne de
  journal qui ne dit que le type d'erreur, pas son message, qui pourrait
  contenir l'adresse de la base (`api_donnees.py`, lignes 84 à 89 ; `app.py`,
  lignes 46 à 51). Un modèle absent donne 503 (`api_modele.py`, lignes 100 à
  102). Une API du modèle en panne donne un message à la personne (`app.py`,
  lignes 171 à 174). Une entrée invalide donne 422.
- **Preuve** : la base mise en pause, l'API de données répond 503 « La base ne
  répond pas », l'application 503 « Le service est indisponible » ; le
  journal note `ConnectionTimeout` ; la base revenue, tout répond 200 (section A10).
- **Limite** : aucune.

## Les limites connues, en une liste

1. Aucun blocage ni ralentissement après plusieurs mots de passe faux, ni sur `/token` ni sur `/connexion`.
2. Aucune limite du nombre d'appels par client.
3. Un échec de connexion à l'application n'est pas journalisé.
4. Pas d'en-têtes de sécurité dans les réponses de l'application.
5. `/docs` et `/metrics` répondent sans jeton sur chaque service.
6. Pas de HTTPS dans la pile : il faut un serveur frontal en ligne, et `COOKIE_SECURISE=1`.
7. Un jeton ne peut pas être révoqué avant ses 30 minutes.
8. Aucune analyse automatique des failles connues des dépendances.
9. Le modèle chargé n'est ni signé ni vérifié par une empreinte.

Selon cette revue, aucune n'ouvre l'accès aux données d'une autre personne
ni ne permet d'exécuter du code. Les trois premières seraient à traiter avant
une mise en ligne.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné, comme le décrit le gabarit de documentation accessible du projet. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
