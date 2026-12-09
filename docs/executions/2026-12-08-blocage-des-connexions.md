# Essai du 8 décembre 2026 · Le blocage des connexions, preuve par de vraies requêtes

Ce que l'essai montre : après cinq mots de passe faux d'affilée, le bon mot de
passe est refusé pendant 15 minutes, sur `POST /token` des deux API et sur
`POST /connexion` de l'application, et chaque échec écrit une ligne dans le
journal. Le code : `commun/blocage.py`. Le document qui interprète ces
sorties : `docs/securite-owasp.md` (API2, A07 et A09).

Pile jetable : une base postgres:18-alpine sur le port 5461 (conteneur à part,
supprimé avec son volume après l'essai), avec les tables de `schema.sql` et de
`schema_application.sql`, puis les trois services lancés avec `uvicorn` sur
`127.0.0.1` : API de données sur 8161, API du modèle sur 8162, application sur
8163. Chaque service reçoit les seules variables que lui donne
`docker-compose.yml` : l'API du modèle n'a pas l'adresse de la base. Aucun
modèle n'est entraîné : l'essai porte sur la connexion. Deux comptes d'essai,
`essai@exemple.fr` et `autre@exemple.fr`, créés par
`bloc3_application.comptes.creer_un_compte`. Les secrets d'essai sont tirés au
hasard (`openssl rand -hex`) et restent dans l'environnement : la sortie écrit
`$API_MOT_DE_PASSE` ou `$COMPTE_MDP`, jamais leur valeur.

Pour lire les commandes :

- `$D`, `$M` et `$A` : les adresses de l'API de données (`http://127.0.0.1:8161`),
  de l'API du modèle (`http://127.0.0.1:8162`) et de l'application (`http://127.0.0.1:8163`) ;
- `code` : une petite fonction qui lance `curl` et n'affiche que le code HTTP
  (`curl -s -o /dev/null -w 'HTTP %{http_code}\n'`) ;
- `$API_UTILISATEUR` : le nom du compte de service ; `faux-1` à `faux-6` : les mots de passe faux ;
- `$JAR_AUTRE` : le cookie de session du compte `autre@exemple.fr` ;
- `journaux/` : la sortie des trois services, gardée hors du dépôt pendant l'essai ;
- dans la section 10, la valeur du cookie est remplacée par `<jeton>`.

Les deux scripts ont été lancés une fois chacun, de haut en bas, le 8 décembre
2026 : le premier à 17 h 07, le second juste après, qui attend la fin du
blocage et se termine à 17 h 22.

## Première partie · Cinq mots de passe faux, puis le bon

Début de la première partie : 2026-12-08 17:07:13

### 1 · API de données, POST /token : cinq mots de passe faux, puis le bon

Heure : 17:07:13

```
$ for i in 1 2 3 4 5; do code -X POST $D/token -d "username=$API_UTILISATEUR" -d "password=faux-$i"; done
HTTP 401
HTTP 401
HTTP 401
HTTP 401
HTTP 401
```
```
$ curl -s -i -X POST $D/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE" | grep -iE "^(HTTP|retry-after|\{)"
HTTP/1.1 429 Too Many Requests
retry-after: 900
{"detail":"Trop d'échecs pour ce nom. Réessayez plus tard."}
```

### 2 · API du modèle, POST /token : son compteur est à part

Heure : 17:07:13

Le nom du service vient d'être bloqué sur l'API de données. L'API du modèle, elle, donne encore un jeton.

```
$ code -X POST $M/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
HTTP 200
```
Quatre échecs, puis le bon mot de passe : accepté, et le compteur repart de zéro.

```
$ for i in 1 2 3 4; do code -X POST $M/token -d "username=$API_UTILISATEUR" -d "password=faux-$i"; done
HTTP 401
HTTP 401
HTTP 401
HTTP 401
```
```
$ code -X POST $M/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
HTTP 200
```
Cinq échecs, puis le bon mot de passe : refusé.

```
$ for i in 1 2 3 4 5; do code -X POST $M/token -d "username=$API_UTILISATEUR" -d "password=faux-$i"; done
HTTP 401
HTTP 401
HTTP 401
HTTP 401
HTTP 401
```
```
$ curl -s -i -X POST $M/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE" | grep -iE "^(HTTP|retry-after|\{)"
HTTP/1.1 429 Too Many Requests
retry-after: 900
{"detail":"Trop d'échecs pour ce nom. Réessayez plus tard."}
```

### 3 · Un nom qui n'existe pas est bloqué de la même façon

Heure : 17:07:13

```
$ for i in 1 2 3 4 5; do code -X POST $D/token -d "username=nom-inconnu" -d "password=faux-$i"; done
HTTP 401
HTTP 401
HTTP 401
HTTP 401
HTTP 401
```
```
$ curl -s -i -X POST $D/token -d "username=nom-inconnu" -d "password=faux-6" | grep -iE "^(HTTP|\{)"
HTTP/1.1 429 Too Many Requests
{"detail":"Trop d'échecs pour ce nom. Réessayez plus tard."}
```

### 4 · Application, POST /connexion : cinq mots de passe faux, puis le bon

Heure : 17:07:13

```
$ for i in 1 2 3 4 5; do curl -s -X POST $A/connexion -d "email=essai@exemple.fr" -d "mot_de_passe=faux-$i" -w "HTTP %{http_code}\n" | grep -oE "<p class=\"erreur\".*</p>|HTTP.*"; done
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
```
```
$ curl -s -i -X POST $A/connexion -d "email=essai@exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP" | grep -iE "^(HTTP|retry-after|set-cookie|location)|<p class=\"erreur\""
HTTP/1.1 429 Too Many Requests
retry-after: 900
<p class="erreur" role="alert">Trop d&#39;essais de connexion avec cet email. Réessayez dans 15 minutes.</p>
```
Les majuscules de l'email ne contournent pas le blocage.

```
$ code -X POST $A/connexion -d "email=ESSAI@Exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP"
HTTP 429
```

### 5 · Un autre compte se connecte pendant ce temps ; un email inconnu est bloqué de la même façon

Heure : 17:07:14

```
$ curl -s -i -c $JAR_AUTRE -X POST $A/connexion -d "email=autre@exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP" | grep -iE "^(HTTP|location)"
HTTP/1.1 303 See Other
location: /
```
```
$ for i in 1 2 3 4 5 6; do curl -s -X POST $A/connexion -d "email=inconnu@exemple.fr" -d "mot_de_passe=faux-$i" -w "HTTP %{http_code}\n" | grep -oE "<p class=\"erreur\".*</p>|HTTP.*"; done
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Email ou mot de passe incorrect.</p>
HTTP 401
<p class="erreur" role="alert">Trop d&#39;essais de connexion avec cet email. Réessayez dans 15 minutes.</p>
HTTP 429
```

### 6 · Limite assumée : le nom du service bloqué sur l'API du modèle, l'application n'obtient plus de jeton

Heure : 17:07:16

```
$ curl -s -b $JAR_AUTRE -X POST $A/ --data-urlencode "titre=Fermeture de la gare de Mirebeau" | grep -o "Le service de proposition est indisponible. Réessayez dans un instant."
Le service de proposition est indisponible. Réessayez dans un instant.
```
```
$ grep -c "429 Client Error: Too Many Requests for url: http://127.0.0.1:8162/token" journaux/application.log
1
```

### 7 · Le journal : chaque échec et chaque blocage, sans nom, sans email, sans mot de passe

Heure : 17:07:16

```
$ grep -hE "securite|blocage" journaux/api_donnees.log | head -7
2026-12-08 17:07:13,234 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-08 17:07:13,252 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-08 17:07:13,268 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-08 17:07:13,285 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-08 17:07:13,307 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-08 17:07:13,307 WARNING blocage Identifiant bloqué pour 15 minutes après 5 échecs d'affilée
2026-12-08 17:07:13,331 WARNING securite Demande de jeton refusée : nom bloqué après trop d'échecs
```
```
$ grep -hE "application Connexion|blocage" journaux/application.log | head -7
2026-12-08 17:07:13,955 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-08 17:07:14,173 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-08 17:07:14,387 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-08 17:07:14,609 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-08 17:07:14,824 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-08 17:07:14,824 WARNING blocage Identifiant bloqué pour 15 minutes après 5 échecs d'affilée
2026-12-08 17:07:14,849 WARNING application Connexion refusée : email bloqué après trop d'échecs
```
```
$ grep -c "Demande de jeton refusée : nom ou mot de passe incorrect" journaux/api_donnees.log journaux/api_modele.log
journaux/api_donnees.log:10
journaux/api_modele.log:9
```
```
$ grep -c "Connexion refusée : email ou mot de passe incorrect" journaux/application.log
10
```
```
$ grep -c "Identifiant bloqué pour 15 minutes après 5 échecs" journaux/api_donnees.log journaux/api_modele.log journaux/application.log
journaux/api_donnees.log:2
journaux/api_modele.log:1
journaux/application.log:2
```
```
$ grep -ciE "essai@exemple|autre@exemple|inconnu@exemple|nom-inconnu|faux-[0-9]|$API_UTILISATEUR|$API_MOT_DE_PASSE|$COMPTE_MDP" journaux/api_donnees.log journaux/api_modele.log journaux/application.log
journaux/api_donnees.log:0
journaux/api_modele.log:0
journaux/application.log:0
```

### 8 · Limite assumée : le compteur est en mémoire, un redémarrage le remet à zéro

Heure : 17:07:16

```
$ code -X POST $D/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
HTTP 429
```
L'API de données est arrêtée, puis relancée.

```
$ code -X POST $D/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
HTTP 200
```

Fin de la première partie : 2026-12-08 17:07:18

## Seconde partie · Quinze minutes plus tard

Début de la seconde partie : 2026-12-08 17:07:24

### 9 · Pendant le blocage : le délai qui reste

Heure : 17:07:24

```
$ curl -s -i -X POST $M/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE" | grep -iE "^(HTTP|retry-after)"
HTTP/1.1 429 Too Many Requests
retry-after: 890
```
```
$ curl -s -i -X POST $A/connexion -d "email=essai@exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP" | grep -iE "^(HTTP|retry-after|set-cookie|location)|<p class=\"erreur\""
HTTP/1.1 429 Too Many Requests
retry-after: 891
<p class="erreur" role="alert">Trop d&#39;essais de connexion avec cet email. Réessayez dans 15 minutes.</p>
```
Attente de 893 secondes : les 891 de l'en-tête Retry-After de l'application, la dernière bloquée, plus 2.

### 10 · Après les quinze minutes : le bon mot de passe est de nouveau accepté

Heure : 17:22:17

```
$ code -X POST $M/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
HTTP 200
```
```
$ curl -s -i -X POST $A/connexion -d "email=essai@exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP" | grep -iE "^(HTTP|retry-after|set-cookie|location)|<p class=\"erreur\""
HTTP/1.1 303 See Other
location: /
set-cookie: session=<jeton>; HttpOnly; Max-Age=1800; Path=/; SameSite=lax
```

Fin de l'essai : 2026-12-08 17:22:17

## Les tests

Toute la suite, avec la même base jetable, relancée le 9 décembre 2026 avant
la pull request (les lignes du blocage et le total). Le code des services est
celui de l'essai ; seuls un test et des commentaires ont changé depuis :

```
$ DATABASE_URL=postgresql://parlia:$POSTGRES_MDP@localhost:5461/parlia uv run pytest --cov --cov-fail-under=80 -q
Name                                   Stmts   Miss  Cover
----------------------------------------------------------
bloc3_application/app.py                  96      0   100%
commun/blocage.py                         38      0   100%
commun/securite.py                        43      0   100%
----------------------------------------------------------
TOTAL                                   1026     31    97%
Required test coverage of 80% reached. Total coverage: 96.98%
290 passed, 2 warnings in 16.77s
```

Les tests du blocage seuls, sans base :

```
$ uv run pytest tests/test_blocage.py tests/test_securite.py -q
32 passed, 1 warning in 0.35s
```

Le style et la sécurité du code, comme dans la chaîne GitHub :

```
$ uv run ruff check . && uv run ruff format --check .
All checks passed!
82 files already formatted
```
```
$ uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc2_service_ia bloc3_application ; echo "code $?"
[tester]	WARNING	nosec encountered (B105), but no failed test on file commun/securite.py:122
[tester]	WARNING	nosec encountered (B105), but no failed test on file commun/securite.py:122
code 0
```

## Ce que l'essai ne montre pas

- Le message « Le service de proposition est indisponible » de la section 6
  s'afficherait aussi sans blocage, puisque aucun modèle n'est chargé. C'est
  la ligne du journal de l'application, « 429 Client Error: Too Many Requests »
  sur `/token`, qui montre que la demande de jeton a été refusée.
- La section 2 montre aussi une limite : sur l'API du modèle, un jeton donné
  avec le bon mot de passe remet le compteur à zéro. L'application en demande
  un à chaque question (`docs/securite-owasp.md`, les limites du blocage).
- La fin du délai est aussi vérifiée sans attendre, avec une fausse horloge :
  `tests/test_blocage.py`, `test_le_blocage_finit_apres_quinze_minutes`.
