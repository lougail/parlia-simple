# Les API de ParlIA

ParlIA a trois services qui répondent en HTTP, le protocole du web :

- deux API, qui répondent en JSON ;
- l'application web, qui répond en pages HTML.

Cette page décrit chaque point d'entrée, ses paramètres et ses réponses, puis
les règles d'authentification.

Les trois services sont écrits avec FastAPI. FastAPI décrit chaque service au
format OpenAPI 3.1. Ces descriptions sont gardées dans `docs/openapi/`, et
produites par le code (voir la dernière section).

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| API (Application Programming Interface) | Une interface que d'autres programmes appellent |
| API REST | Une API où chaque adresse est une ressource, lue ou changée par les verbes HTTP : GET pour lire, POST pour envoyer |
| JSON | Un format de texte pour décrire des objets, par exemple `{"statut": "ok"}` |
| HTML | Le langage des pages web |
| OpenAPI | Le standard qui décrit une API REST : ses routes, leurs paramètres et leurs réponses |
| Route | Une adresse du service, avec son verbe, par exemple `GET /questions` |
| Port | Le numéro qui distingue les services sur un même ordinateur |
| Jeton JWT (JSON Web Token) | Un jeton signé. Il dit à qui il appartient et jusqu'à quand il vaut |
| En-tête | Une information envoyée avec une requête HTTP, à côté de son contenu |
| Cookie | Une petite donnée que le navigateur garde et renvoie au site à chaque page |
| Empreinte bcrypt | Le résultat d'un calcul à sens unique sur le mot de passe. On ne peut pas retrouver le mot de passe à partir d'elle |
| Code de réponse | Le nombre que rend le service : 200 tout va bien, 303 aller à une autre page, 400 demande refusée, 401 non authentifié, 403 accès interdit, 404 introuvable, 422 paramètre invalide, 429 trop d'essais ou trop de questions, 503 service indisponible |
| Prometheus | L'outil de surveillance qui lit les mesures des services |

## L'architecture

```mermaid
flowchart LR
    client["Un programme client"] -->|"jeton"| donnees["API de données<br>port 8000"]
    donnees -->|"SQL"| base[("PostgreSQL")]
    navigateur["Le navigateur"] -->|"cookie de session"| appli["Application<br>port 8002"]
    appli -->|"SQL"| base
    appli -->|"jeton"| modele["API du modèle<br>port 8001"]
    appli -->|"clé"| mistral["Service d'IA de Mistral"]
    prototype["Prototype Streamlit<br>port 8501"] -->|"jeton"| modele
    modele -->|"lit"| fichier["modele/modele.joblib"]
```

Le même schéma, en texte :

1. un programme client appelle l'API de données avec un jeton. Elle lit les
   questions dans PostgreSQL ;
2. le navigateur parle à l'application avec un cookie de session.
   L'application lit les comptes et l'historique dans PostgreSQL ;
3. pour proposer des ministères, l'application appelle l'API du modèle avec
   un jeton, côté serveur. Le prototype Streamlit fait de même ;
4. l'API du modèle lit le modèle entraîné dans le fichier
   `modele/modele.joblib` ;
5. pour répondre à une question à partir des réponses des ministres,
   l'application appelle le service d'IA de Mistral avec une clé, côté
   serveur.

| Service | Code | Port avec Docker Compose | Schéma OpenAPI |
|---|---|---|---|
| API de données | `bloc1_donnees/api_donnees.py` | 8000 | `docs/openapi/api-donnees.json` |
| API du modèle | `bloc2_modele/api_modele.py` | 8001 | `docs/openapi/api-modele.json` |
| Application | `bloc3_application/app.py` | 8002 | `docs/openapi/application.json` |

Les deux API publient aussi leur documentation interactive sur `/docs`, et leur
schéma sur `/openapi.json`. L'application ne le fait pas : elle sert des pages.

## L'authentification

### Les deux API : un jeton JWT

Le code est dans `commun/securite.py`, partagé par les deux API.

1. Le client envoie son nom et son mot de passe à `POST /token`, en
   formulaire (`username`, `password`). Ce sont ceux du compte de service,
   lus dans `API_UTILISATEUR` et `API_MOT_DE_PASSE`.
2. Si les deux sont bons, l'API rend `{"access_token": "<jeton>", "token_type": "bearer"}`.
   Sinon, elle rend 401, « Nom ou mot de passe incorrect », sans dire lequel
   est faux. Après cinq échecs d'affilée pour un même nom, depuis une même
   adresse, elle rend 429 pendant 15 minutes (voir « Le blocage après cinq
   échecs »).
3. Le client met le jeton dans l'en-tête de chaque appel :
   `Authorization: Bearer <jeton>`.
4. L'API vérifie le jeton avant de répondre. S'il n'est pas bon, elle rend
   401, « Jeton absent, invalide ou expiré ».

**Les règles du jeton.**

| Règle | Valeur | Où |
|---|---|---|
| Signature | HS256, avec le secret `JWT_SECRET` ; un autre algorithme est refusé | `securite.py`, lignes 36, 53 et 66 |
| Durée | 30 minutes (`exp`) | ligne 37 |
| Audience (`aud`) | `api` pour les deux API | lignes 50 et 67 |
| Champs exigés | `sub` (à qui il appartient) et `exp` | ligne 68 |

**Un jeton pour les deux API.** Le même jeton vaut pour les deux, car elles
partagent le secret.

**Les routes sans jeton.** `/sante`, `/token`, `/metrics`, `/docs` et
`/openapi.json` ne demandent pas de jeton.

**Dans `/docs`.** Le bouton « Authorize » demande le nom et le mot de passe,
puis ajoute le jeton à chaque essai.

### L'application : un cookie de session

1. La personne envoie son email et son mot de passe à `POST /connexion`. Le
   mot de passe est vérifié contre son empreinte bcrypt, dans la table
   `utilisateur`.
2. Si c'est bon, l'application pose le cookie `session`. C'est un jeton JWT
   d'audience `application`, valable 30 minutes. Il est `HttpOnly` (le
   JavaScript de la page ne peut pas le lire) et `SameSite=Lax`, et `Secure`
   si `COOKIE_SECURISE=1`. Sinon, l'application rend 401, « Email ou mot de
   passe incorrect. », que l'email existe ou non. Après cinq échecs
   d'affilée pour un même email, depuis une même adresse, elle rend 429
   pendant 15 minutes.
3. Chaque page lit ce cookie. Sans cookie valable, la personne revient à
   `/connexion`.
4. Chaque page lit aussi, dans la table `utilisateur`, le rôle du compte :
   `utilisateur` ou `administrateur`. Le rôle n'est pas dans le jeton : un
   rôle changé compte dès la page suivante. Un compte supprimé revient à
   `/connexion`.

**Le cookie ne donne pas accès aux API.** Un jeton d'audience `application`
ne sert pas pour les API. Un jeton d'audience `api` ne sert pas de cookie.
Un cookie copié depuis le navigateur ne donne donc pas accès aux API.

**Trois façons de créer un compte.**

- Une personne crée elle-même son compte sur la page « Créer un compte »
  (`/inscription`). Ce compte a toujours le rôle `utilisateur`.
- Le premier administrateur se crée en ligne de commande :
  `uv run --env-file .env python -m bloc3_application.comptes <email> --admin`.
  Sans `--admin`, la même commande crée un utilisateur.
- Un administrateur crée, change ou supprime les comptes sur la page
  « Administration » (`/administration`).

### Le blocage après cinq échecs

**Pourquoi.** Sans lui, un programme pourrait essayer des mots de passe en
série jusqu'à tomber sur le bon.

**Où.** Le code est dans `commun/blocage.py`. Il est partagé par
`POST /token` des deux API et `POST /connexion` de l'application.
`POST /inscription` s'en sert aussi, autrement : voir « Le frein de
l'inscription », plus bas.

| Règle | Valeur |
|---|---|
| Ce qui est compté | Les essais d'un couple : l'adresse de l'appelant, et l'identifiant qu'il essaie (le nom envoyé à `/token`, l'email envoyé à `/connexion`, sans ses majuscules). Un intrus ne bloque donc que lui-même |
| Quand | Avant la vérification du mot de passe, sous un verrou : des essais envoyés au même instant ne passent pas tous |
| Le seuil | 5 échecs. Le cinquième répond encore 401 ; l'essai suivant répond 429 |
| La durée | 15 minutes après le cinquième échec. Pendant ce temps, même le bon mot de passe est refusé, depuis cette adresse |
| La réponse des API | 429, `{"detail": "Trop d'échecs pour ce nom. Réessayez plus tard."}`, et l'en-tête `Retry-After` : le nombre de secondes à attendre |
| La réponse de l'application | 429, la page de connexion avec « Trop d'essais de connexion avec cet email. Réessayez dans 15 minutes. » (les minutes qui restent), et le même en-tête |
| La remise à zéro | Une connexion réussie du même couple avant le cinquième échec ; ou 15 minutes sans essai |
| Un identifiant qui n'existe pas | Il se bloque de la même façon : la réponse de la connexion ne dit pas si le compte existe. La page d'inscription, elle, laisse tester une adresse (voir le frein, plus bas) |

**Le frein de l'inscription.** `POST /inscription` compte chaque envoi du
formulaire, réussi ou refusé, pour l'adresse de l'appelant, avec
l'identifiant fixe `inscription`. Un succès ne remet pas ce compteur à
zéro. Au-delà de cinq envois en quinze minutes depuis une même adresse, la
page répond 429, « Trop d'essais. Réessayez dans 15 minutes. », avec
`Retry-After`, sans lire la base ni créer de compte. Ce compteur est à part
de celui de la connexion : cinq inscriptions ne bloquent pas la connexion
depuis le même poste, et l'inverse. Une seule exception, sans effet sur un
vrai compte : une connexion essayée avec le faux email `inscription`, qui
n'a pas de « @ », partage le compteur de l'inscription, depuis la même
adresse.

**Un client honnête ne se bloque pas.** Un mot de passe juste remet le
compteur à zéro. Un client qui donne le bon mot de passe à chaque appel ne
se bloque donc pas. C'est le cas de l'application, qui demande un jeton neuf
à l'API du modèle à chaque question.

**Un intrus ne bloque pas l'application.** Elle appelle depuis sa propre
adresse. Les mots de passe faux d'un intrus ne la bloquent donc pas, et ses
jetons ne remettent pas le compteur de l'intrus à zéro.

Exemple réel, le 9 décembre 2026, après cinq mots de passe faux
(`docs/executions/2026-12-09-blocage-des-connexions.md`) :

```bash
curl -s -i -X POST http://localhost:8000/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
```

```
HTTP/1.1 429 Too Many Requests
retry-after: 900
{"detail":"Trop d'échecs pour ce nom. Réessayez plus tard."}
```

**Les limites assumées.** Le détail est dans `docs/securite-owasp.md`.

- Le compteur vit dans la mémoire de chaque service. Il repart de zéro au
  redémarrage, et chaque service a le sien.
- Derrière un serveur mandataire (un serveur qui reçoit les appels à la
  place des services), tous les appelants ont la même adresse.
- Un intrus qui change d'adresse recommence à zéro.
- Si le même appelant envoie plus de cinq demandes justes au même instant,
  la sixième est refusée à tort.
- La mémoire suit 10 000 couples au plus. Pleine, elle oublie le plus ancien
  essai non bloqué, jamais un blocage en cours. Elle ne refuse un nouveau
  couple (429) que si elle ne tient que des blocages.
- Une attaque répartie sur beaucoup d'adresses n'est pas freinée.

## L'API de données

**Ce qu'elle sert.** Les questions du Sénat rangées dans la base : les
questions écrites (`QE`), mais aussi les questions orales (`QOSD`) et
d'actualité au Gouvernement (`QG`) que le fichier CSV apporte.

| Méthode et route | Jeton | Paramètres | Réponses |
|---|---|---|---|
| `GET /sante` | non | aucun | 200 `{"statut": "ok"}` |
| `POST /token` | non | formulaire `username`, `password` | 200 le jeton ; 401 ; 429 après cinq échecs d'affilée, avec `Retry-After` ; 422 si un champ manque |
| `GET /questions` | oui | `limite` : de 1 à 100, 20 par défaut ; `perimetre` : un périmètre, par exemple `Intérieur`, facultatif ; `decalage` : le nombre de questions à sauter, de 0 à 1 000 000, 0 par défaut | 200 une liste de questions, vide au-delà de la fin ; 400 « Valeur refusée par la base » pour le caractère nul ; 401 ; 422 si `limite` sort de 1 à 100, ou si `decalage` est négatif, dépasse 1 000 000 ou n'est pas un nombre ; 503 si la base ne répond pas |
| `GET /questions/{reference}` | oui | `reference` dans l'adresse, par exemple `SEQ26111083G` | 200 une question, avec son texte ; 400 « Valeur refusée par la base » pour le caractère nul ; 401 ; 404 « Question introuvable » ; 503 |
| `GET /metrics` | non | aucun | 200 les mesures pour Prometheus, en texte |

**L'ordre.** `GET /questions` rend les questions les plus récentes d'abord.
À date égale, elles suivent l'ordre des références. Ainsi, une page et la
suivante ne se recouvrent jamais.

**Lire toute la base.** On lit page par page, avec `limite=100` :
`decalage=0`, puis `decalage=100`, `decalage=200`… jusqu'à une liste vide.
Pour le texte d'une question, on la demande ensuite par sa référence.

**Les champs rendus.** Chaque question de `GET /questions` a cinq champs :
`reference`, `titre`, `date_publication`, `ministere_reponse` (le nom du
ministère qui a répondu) et `perimetre` (son périmètre).
`GET /questions/{reference}` en rend quatre de plus : `texte`, `nature` (QE
pour une question écrite), `url` (la page du Sénat) et `ministere_depot`.

**Le texte.** Il est rendu tel que le Sénat le publie, formule d'ouverture
comprise (« M. X attire l'attention de… »). Il vaut `null` pour une question
que seul le fichier CSV apporte : ce fichier n'a pas le texte. La liste ne le
rend pas, pour rester légère : un texte fait 1 687 caractères en moyenne
(`docs/executions/2026-12-10-texte-par-l-api.md`).

Exemple réel, le 8 décembre 2026, avant le paramètre `decalage`
(`docs/executions/2026-12-08-exemples-api.md`) :

```bash
curl -s -X POST http://localhost:8000/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
```

```bash
curl -s "http://localhost:8000/questions?limite=2&perimetre=Int%C3%A9rieur" -H "Authorization: Bearer <jeton>"
```

```json
[
    {
        "reference": "SEQ26111083G",
        "titre": "Agression du maire de Mirebeau et violences à l'encontre des élus",
        "date_publication": "2026-11-26",
        "ministere_reponse": "Intérieur",
        "perimetre": "Intérieur"
    },
    {
        "reference": "SEQ26111087G",
        "titre": "Annulation du bouclier de sécurité régional par le tribunal administratif de Montreuil",
        "date_publication": "2026-11-26",
        "ministere_reponse": "Intérieur",
        "perimetre": "Intérieur"
    }
]
```

## L'API du modèle

**Ce qu'elle fait.** Elle reçoit une question et rend les trois périmètres
les plus probables, avec les mots de la question qui ont compté pour chacun.

| Méthode et route | Jeton | Paramètres | Réponses |
|---|---|---|---|
| `GET /sante` | non | aucun | 200 `{"statut": "ok", "modele_charge": true}` ; `false` si le modèle n'est pas encore entraîné |
| `POST /token` | non | formulaire `username`, `password` | comme l'API de données |
| `POST /predire` | oui | JSON : `titre`, de 5 à 500 caractères, obligatoire ; `texte`, 10 000 caractères au plus, facultatif (`null` ou absent : le modèle lit le titre seul) | 200 trois propositions ; 401 ; 422 si le titre ou le texte sort des limites ; 503 si le modèle n'est pas chargé |
| `GET /metrics` | non | aucun | 200 les mesures, dont `parlia_confiance`, `parlia_predictions_total` et `parlia_reponses_comparees` |

**La réponse de `POST /predire`.**
`{"propositions": [{"perimetre": "...", "score": 0.0, "mots": [{"mot": "...", "poids": 0.0}]}, ...]}`. Elle donne
trois propositions, de la plus probable à la moins probable. Le score est
une probabilité entre 0 et 1, arrondie à trois chiffres.

**Les mots qui ont compté.** `mots` donne trois mots au plus, du plus lourd au
plus léger, chacun avec son poids arrondi à deux décimales. Le poids d'un mot
pour un périmètre se calcule en multipliant deux nombres :

- sa note TF-IDF dans cette question : forte si le mot y revient souvent et
  s'il est rare dans les autres questions ;
- son coefficient dans la régression logistique : ce que le modèle a appris
  sur ce mot pour ce périmètre.

Un mot qui pèse moins de 0,10 n'est pas rendu : il ne compte presque pas. Un
mot qui fait baisser le périmètre a un poids négatif, il est donc écarté aussi.
Le poids n'est pas un pourcentage : il peut dépasser 1.

Le modèle lit les mots seuls et les paires de mots : `mots` peut donc contenir
« les écoles ». La liste est vide si aucun mot de la question n'atteint 0,10,
par exemple quand le modèle n'en connaît aucun. Le calcul est dans
`mots_qui_ont_compte` (`bloc2_modele/api_modele.py`).

Il y a deux limites. Le seuil regarde le poids, pas le sens : un mot courant
comme « dans les » peut rester s'il atteint 0,10. Et chaque ministère est
regardé seul. Un mot peut compter pour deux ministères à la fois, et peser plus
lourd pour l'autre. La liste dit ce qui pousse vers un ministère, pas ce qui le
départage des autres.

**La préparation du texte.** Avant d'aller au modèle, le texte perd sa
formule d'ouverture (« M. X attire l'attention de M. le ministre de Y
sur… »). C'est la même préparation qu'à l'entraînement
(`bloc2_modele/preparer_texte.py`).

Exemple réel :

```bash
curl -s -X POST http://localhost:8001/predire -H "Authorization: Bearer <jeton>" -H "Content-Type: application/json" -d '{"titre":"Fermeture de classes dans les écoles rurales"}'
```

```json
{"propositions":[{"perimetre":"Éducation nationale","score":0.607,"mots":[{"mot":"classes","poids":1.0},{"mot":"écoles","poids":0.83},{"mot":"les écoles","poids":0.5}]},{"perimetre":"Intérieur","score":0.044,"mots":[{"mot":"écoles","poids":0.14}]},{"perimetre":"Territoires et décentralisation","score":0.039,"mots":[{"mot":"rurales","poids":0.29}]}]}
```

L'essai complet, avec trois autres questions, est dans
`docs/executions/2026-12-23-mots-qui-ont-compte.md`.

## L'application

**Ce qu'elle fait.** Elle répond en pages HTML, pour un navigateur. Ses
routes sont décrites dans le même format OpenAPI que les deux API.

| Méthode et route | Cookie | Paramètres | Réponses |
|---|---|---|---|
| `GET /sante` | non | aucun | 200 `{"statut": "ok"}` |
| `GET /connexion` | non | `compte` (facultatif) | 200 le formulaire de connexion, et un lien « Créer un compte ». Avec `?compte=cree`, la page dit aussi « Compte créé. Vous pouvez vous connecter. » |
| `POST /connexion` | non | formulaire `email`, `mot_de_passe` | 303 vers `/`, avec le cookie ; 401 la page de connexion avec « Email ou mot de passe incorrect. » ; 429 la même page avec « Trop d'essais de connexion avec cet email. », après cinq échecs d'affilée ; 400 si l'email contient le caractère nul |
| `POST /deconnexion` | non | aucun | 303 vers `/connexion`, cookie effacé |
| `GET /inscription` | non | aucun | 200 le formulaire « Créer un compte » (email, mot de passe, confirmation) ; 303 vers `/` pour une personne déjà connectée |
| `POST /inscription` | non | formulaire `email`, `mot_de_passe` (12 caractères à 72 octets), `confirmation` ; aucun champ de rôle | 303 vers `/connexion?compte=cree`, compte créé avec le rôle `utilisateur` ; 400 la page avec le refus (mots de passe différents, trop court ou trop long, email invalide), l'email gardé dans le champ ; 400 « Inscription impossible avec cet email et ce mot de passe. » pour un email déjà pris ; 429 après cinq envois depuis la même adresse ; 303 vers `/` pour une personne déjà connectée ; 503 si la base ne répond pas |
| `GET /` | oui | `choix` (facultatif) | 200 le formulaire, trois titres à essayer et les dix dernières questions de la personne ; avec `?choix=enregistre`, la page dit aussi « Votre choix est enregistré. » ; 303 vers `/connexion` sans cookie valable ; 503 si la base ne répond pas |
| `POST /` | oui | formulaire `titre` (5 à 500 caractères), `texte` (10 000 au plus, facultatif) | 200 la page avec trois propositions ; 303 vers `/connexion` sans cookie valable ; 400 la page avec un message si le titre ou le texte sort de ces longueurs, ou un refus si la base n'accepte pas une valeur (le caractère nul) ; 422 si `titre` manque ; 503 la page avec un message si l'API du modèle est en panne, ou un message seul si la base ne répond pas |
| `POST /choix` | oui | formulaire `prediction` (le numéro de la question), `choix` (un des 24 périmètres, ou « Aucun des trois ») | 303 vers `/?choix=enregistre`, choix gardé ; 303 vers `/connexion` sans cookie valable ; 400 la page avec un message si le choix n'est pas dans la liste ; 409 la page avec un message si la question a déjà un choix ou appartient à un autre compte ; 422 si un champ manque ; 503 si la base ne répond pas |
| `GET /reponses` | oui | aucun | 200 le formulaire « Interroger les réponses des ministres » et trois questions à essayer ; 303 vers `/connexion` sans cookie valable ; 503 si la base ne répond pas |
| `POST /reponses` | oui | formulaire `question` (5 à 1 500 caractères) | 200 la page avec la réponse et ses sources, ou « Je ne sais pas » sans source ; 400 la page avec un message si la question est vide, trop courte ou trop longue ; 429 la même page avec « Vous avez posé 20 questions en une heure. Réessayez plus tard. », quand le compte en a déjà posé 20 dans l'heure ; 303 vers `/connexion` sans cookie valable ; 503 la page avec un message si le service d'IA ne répond pas, si sa clé manque ou si les vecteurs ne sont pas calculés ; 503 aussi si la base ne répond pas |
| `GET /administration` | oui, d'un administrateur | aucun | 200 la liste des comptes (email, rôle) et le formulaire de création ; 303 vers `/connexion` sans cookie valable ; 403 la page « Accès refusé » pour un compte qui n'est pas administrateur ; 503 si la base ne répond pas |
| `POST /administration/comptes` | oui, d'un administrateur | formulaire `email`, `mot_de_passe` (12 caractères à 72 octets), `role` (`utilisateur` ou `administrateur`) | 200 la page avec « Compte créé. » ; 400 la page avec le refus (email invalide ou déjà pris, mot de passe trop court ou trop long, rôle inconnu) ; 303 et 403 comme ci-dessus |
| `POST /administration/comptes/{identifiant}/role` | oui, d'un administrateur | `identifiant` : le numéro du compte ; formulaire `role` | 200 la page avec « Rôle changé. » ; 303 vers `/` si l'administrateur s'est retiré son propre rôle ; 400 pour un rôle inconnu ou le dernier administrateur ; 404 si le compte n'existe pas ; 422 si le numéro n'est pas un nombre ; 303 et 403 comme ci-dessus |
| `POST /administration/comptes/{identifiant}/suppression` | oui, d'un administrateur | `identifiant` : le numéro du compte | 200 la page avec « Compte supprimé. » (son historique part avec lui) ; 400 pour son propre compte ou le dernier administrateur ; 404 si le compte n'existe pas ; 422 si le numéro n'est pas un nombre ; 303 et 403 comme ci-dessus |
| `GET /static/style.css` | non | aucun | 200 la feuille de style |
| `GET /metrics` | non | aucun | 200 les mesures |

**Ce qui est gardé.** Après `POST /`, seul le titre est gardé dans
l'historique, avec le premier périmètre proposé et son score. `POST /choix` y
ajoute le ministère que la personne retient. Après
`POST /reponses`, ni la question ni la réponse ne sont gardées. Seuls le numéro
du compte et l'heure de la question restent dans la mémoire du service, pour la
limite de 20 questions par heure (`commun/limite_de_questions.py`).

**Un champ `role` ajouté à `POST /inscription`.** Il n'est pas lu : la
route ne déclare que `email`, `mot_de_passe` et `confirmation`, et crée
toujours un `utilisateur`. Les exemples réels de l'inscription sont dans
`docs/executions/2026-12-10-page-inscription.md`.

**Pourquoi `POST` pour supprimer.** Un formulaire HTML ne sait envoyer que
`GET` et `POST`. Les actions qui changent quelque chose passent par `POST`,
jamais par un simple lien. Les exemples réels de chaque route de
l'administration sont dans
`docs/executions/2026-12-10-roles-et-administration.md`.

**Si l'API du modèle ne répond pas.** La page répond 503 et affiche
« Le service de proposition est indisponible. Réessayez dans un instant. »

**Si le service d'IA ne répond pas.** La page « Interroger les réponses »
affiche un message et répond 503. Chaque cas et son message sont dans
`docs/service-ia.md`.

Exemple réel, la connexion :

```bash
curl -s -i -X POST http://localhost:8002/connexion -d "email=essai@exemple.fr" --data-urlencode "mot_de_passe=$MOT_DE_PASSE"
```

```
HTTP/1.1 303 See Other
location: /
set-cookie: session=<jeton>; HttpOnly; Max-Age=1800; Path=/; SameSite=lax
```

## Les schémas OpenAPI

**D'où ils viennent.** Les trois fichiers de `docs/openapi/` sont produits
par FastAPI, avec `app.openapi()`. Ils ne sont pas écrits à la main. Pour les
refaire après un changement de route :

```bash
uv run python - <<'EOF'
import json
from pathlib import Path

from bloc1_donnees.api_donnees import app as api_donnees
from bloc2_modele.api_modele import app as api_modele
from bloc3_application.app import app as application

for nom, app in [("api-donnees", api_donnees), ("api-modele", api_modele), ("application", application)]:
    schema = json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"
    Path(f"docs/openapi/{nom}.json").write_text(schema, encoding="utf-8")
EOF
```

**Comment on sait qu'ils sont à jour.** `tests/test_openapi.py` compare
chaque fichier à ce que le code produit. Si une route change sans que le
fichier suive, le test échoue, et la chaîne GitHub refuse la pull request.

**Comment les lire.** Les fichiers s'ouvrent dans tout outil qui lit
OpenAPI, par exemple l'éditeur en ligne Swagger Editor.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
