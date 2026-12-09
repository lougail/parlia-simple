# Essai du 9 décembre 2026 · Le blocage des connexions, preuve par de vraies requêtes

Ce que l'essai montre : après cinq mots de passe faux d'affilée, depuis une
même adresse, le bon mot de passe est refusé pendant 15 minutes depuis cette
adresse, sur `POST /token` des deux API et sur `POST /connexion` de
l'application ; depuis une autre adresse, il passe encore ; un succès d'une
autre adresse ne remet pas le compteur de l'intrus à zéro ; des essais
envoyés au même instant ne passent pas à plus de cinq ; chaque échec et
chaque blocage écrivent une ligne dans le journal, sans identifiant, sans
adresse et sans mot de passe. Le code : `commun/blocage.py`. Le document qui
interprète ces sorties : `docs/securite-owasp.md` (API2, A07 et A09).

Il remplace l'essai du 8 décembre, fait avant que le compteur suive le couple
(adresse de l'appelant, identifiant) et compte l'essai avant la vérification.

Pile jetable, sur un réseau Docker à part (`parlia-blocage-net`), supprimée
avec ses volumes après l'essai :

- une base postgres:18-alpine (port 5461), avec les tables de `schema.sql` et
  de `schema_application.sql`, et deux comptes d'essai, `essai@exemple.fr` et
  `autre@exemple.fr`, créés par `bloc3_application.comptes.creer_un_compte` ;
- les trois services, dans l'image construite depuis le `Dockerfile` de la
  branche, lancés comme dans `docker-compose.yml` (`uvicorn ...
  --no-proxy-headers`) : API de données sur `127.0.0.1:8161`, API du modèle
  sur `127.0.0.1:8162`, application sur `127.0.0.1:8163`. Chaque service
  reçoit les seules variables que lui donne `docker-compose.yml`. Aucun
  modèle n'est entraîné : l'essai porte sur la connexion.

Les secrets d'essai sont tirés au hasard (`openssl rand -hex`) et restent
dans l'environnement : la sortie écrit `$API_MOT_DE_PASSE` ou `$COMPTE_MDP`,
jamais leur valeur.

Pour lire les commandes :

- `$D`, `$M` et `$A` : les adresses de l'API de données, de l'API du modèle
  et de l'application, vues depuis l'ordinateur (`http://127.0.0.1:8161`,
  `8162`, `8163`). Les services voient ces appels venir de la passerelle du
  réseau Docker : c'est « l'adresse de l'intrus » ;
- `$DI` et `$AI` : les mêmes services, vus depuis le réseau Docker
  (`http://parlia-blocage-api-donnees:8000`, `http://parlia-blocage-application:8002`) ;
- `code` : une petite fonction qui lance `curl` et n'affiche que le code HTTP
  (`curl -s -o /dev/null -w 'HTTP %{http_code}\n'`) ;
- `ailleurs` : envoie le formulaire depuis un conteneur jetable du réseau
  Docker, donc depuis une autre adresse
  (`docker run --rm --network parlia-blocage-net ... python -c "requests.post(...)"`),
  et n'affiche que le code HTTP ;
- `jeton_de_l_application` : lance, dans le conteneur de l'application, la
  fonction qui demande un jeton à l'API du modèle
  (`commun.client_api_modele.demander_un_jeton`) ;
- `$API_UTILISATEUR` : le nom du compte de service ; `faux-1` à `faux-20` :
  les mots de passe faux.

Les deux scripts ont été lancés une fois chacun, de haut en bas, le
9 décembre 2026 : le premier à 11 h 07, le second juste après, qui attend la
fin du blocage et se termine à 11 h 22.

## Première partie · Cinq mots de passe faux, puis le bon

Début de la première partie : 2026-12-09 11:07:12

### 1 · API de données, POST /token : cinq mots de passe faux, puis le bon, depuis la même adresse

Heure : 11:07:12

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

### 2 · Depuis une autre adresse, le même nom avec le bon mot de passe passe encore

Heure : 11:07:12

```
$ NOM=$API_UTILISATEUR MDP=$API_MOT_DE_PASSE ailleurs $DI/token username password
HTTP 200
```

### 3 · API du modèle : l'intrus ne bloque pas l'application, et l'application ne remet pas son compteur à zéro

Heure : 11:07:13

Quatre mots de passe faux de l'intrus, avec le nom du compte de service.

```
$ for i in 1 2 3 4; do code -X POST $M/token -d "username=$API_UTILISATEUR" -d "password=faux-$i"; done
HTTP 401
HTTP 401
HTTP 401
HTTP 401
```
L'application demande un jeton, avec son propre code et depuis son conteneur : elle le reçoit.

```
$ jeton_de_l_application
jeton reçu
```
Le cinquième échec de l'intrus, puis le bon mot de passe : il est bloqué, le succès de l'application n'a pas effacé ses quatre échecs.

```
$ for i in 5; do code -X POST $M/token -d "username=$API_UTILISATEUR" -d "password=faux-$i"; done
HTTP 401
```
```
$ curl -s -i -X POST $M/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE" | grep -iE "^(HTTP|retry-after|\{)"
HTTP/1.1 429 Too Many Requests
retry-after: 900
{"detail":"Trop d'échecs pour ce nom. Réessayez plus tard."}
```
L'application, elle, reçoit toujours son jeton.

```
$ jeton_de_l_application
jeton reçu
```

### 4 · Un nom qui n'existe pas est bloqué de la même façon

Heure : 11:07:14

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

### 5 · Application, POST /connexion : cinq mots de passe faux, puis le bon, depuis la même adresse

Heure : 11:07:14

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
$ curl -s -i -X POST $A/connexion -d "email=essai@exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP" | grep -iE "^(HTTP|retry-after|location)|<p class=\"erreur\""
HTTP/1.1 429 Too Many Requests
retry-after: 900
<p class="erreur" role="alert">Trop d&#39;essais de connexion avec cet email. Réessayez dans 15 minutes.</p>
```
Les majuscules de l'email ne contournent pas le blocage.

```
$ code -X POST $A/connexion -d "email=ESSAI@Exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP"
HTTP 429
```

### 6 · Depuis une autre adresse, la vraie personne se connecte ; un autre compte aussi ; un email inconnu est bloqué de la même façon

Heure : 11:07:15

```
$ NOM=essai@exemple.fr MDP=$COMPTE_MDP ailleurs $AI/connexion email mot_de_passe
HTTP 303
```
```
$ curl -s -i -X POST $A/connexion -d "email=autre@exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP" | grep -iE "^(HTTP|location)"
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

### 7 · Vingt mots de passe faux envoyés en même temps : cinq sont vérifiés, quinze sont refusés

Heure : 11:07:18

```
$ (for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do code -X POST $A/connexion -d "email=course@exemple.fr" -d "mot_de_passe=faux-$i" & done; wait) | sort | uniq -c
   5 HTTP 401
  15 HTTP 429
```

### 8 · Le journal : chaque échec et chaque blocage, sans nom, sans email, sans mot de passe

Heure : 11:07:18

```
$ docker logs parlia-blocage-api-donnees 2>&1 | grep -E "securite|blocage" | head -7
2026-12-09 10:07:12,708 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-09 10:07:12,724 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-09 10:07:12,739 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-09 10:07:12,757 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-09 10:07:12,772 WARNING securite Demande de jeton refusée : nom ou mot de passe incorrect
2026-12-09 10:07:12,772 WARNING blocage Identifiant bloqué pour 15 minutes après 5 échecs d'affilée
2026-12-09 10:07:12,794 WARNING securite Demande de jeton refusée : nom bloqué après trop d'échecs
```
```
$ docker logs parlia-blocage-application 2>&1 | grep -E "application Connexion|blocage" | head -7
2026-12-09 10:07:14,786 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-09 10:07:15,021 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-09 10:07:15,261 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-09 10:07:15,485 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-09 10:07:15,705 WARNING application Connexion refusée : email ou mot de passe incorrect
2026-12-09 10:07:15,705 WARNING blocage Identifiant bloqué pour 15 minutes après 5 échecs d'affilée
2026-12-09 10:07:15,742 WARNING application Connexion refusée : email bloqué après trop d'échecs
```
```
$ docker logs parlia-blocage-api-donnees 2>&1 | grep -c "Demande de jeton refusée : nom ou mot de passe incorrect"
10
```
```
$ docker logs parlia-blocage-api-modele 2>&1 | grep -c "Demande de jeton refusée : nom ou mot de passe incorrect"
5
```
```
$ docker logs parlia-blocage-application 2>&1 | grep -c "Connexion refusée : email ou mot de passe incorrect"
15
```
```
$ docker logs parlia-blocage-application 2>&1 | grep -c "Connexion refusée : email bloqué après trop d'échecs"
18
```
```
$ for c in api-donnees api-modele application; do docker logs parlia-blocage-$c 2>&1 | grep -c "Identifiant bloqué pour 15 minutes après 5 échecs"; done
2
1
7
```
```
$ for c in api-donnees api-modele application; do docker logs parlia-blocage-$c 2>&1 | grep -ciE "@exemple|nom-inconnu|faux-[0-9]|$API_UTILISATEUR|$API_MOT_DE_PASSE|$COMPTE_MDP"; done
0
0
0
```
Les lignes « securite », « application » et « blocage » ne disent pas non plus l'adresse de l'appelant. Seul le journal d'accès d'uvicorn l'écrit, comme avant (`docs/rgpd.md`, traitement 5).

```
$ for c in api-donnees api-modele application; do docker logs parlia-blocage-$c 2>&1 | grep -E " (securite|application|blocage) " | grep -cE "[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+"; done
0
0
0
```

### 9 · Limite assumée : le compteur est en mémoire, un redémarrage le remet à zéro

Heure : 11:07:18

```
$ code -X POST $D/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
HTTP 429
```
L'API de données est redémarrée (docker restart).

```
$ code -X POST $D/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
HTTP 200
```

Fin de la première partie : 2026-12-09 11:07:20

## Seconde partie · Quinze minutes plus tard

Début de la seconde partie : 2026-12-09 11:07:35

### 10 · Pendant le blocage : le délai qui reste

Heure : 11:07:35

```
$ curl -s -i -X POST $M/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE" | grep -iE "^(HTTP|retry-after)"
HTTP/1.1 429 Too Many Requests
retry-after: 879
```
```
$ curl -s -i -X POST $A/connexion -d "email=essai@exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP" | grep -iE "^(HTTP|retry-after|location)|<p class=\"erreur\""
HTTP/1.1 429 Too Many Requests
retry-after: 880
<p class="erreur" role="alert">Trop d&#39;essais de connexion avec cet email. Réessayez dans 15 minutes.</p>
```
Attente de 882 secondes : le délai de l'en-tête Retry-After de l'application, la dernière bloquée, et 2 secondes de plus.

### 11 · Après les quinze minutes : le bon mot de passe est de nouveau accepté

Heure : 11:22:17

```
$ code -X POST $M/token -d "username=$API_UTILISATEUR" --data-urlencode "password=$API_MOT_DE_PASSE"
HTTP 200
```
```
$ curl -s -i -X POST $A/connexion -d "email=essai@exemple.fr" --data-urlencode "mot_de_passe=$COMPTE_MDP" | grep -iE "^(HTTP|location)"
HTTP/1.1 303 See Other
location: /
```

Fin de la seconde partie : 2026-12-09 11:22:18

## Les tests

Toute la suite, avec la même base jetable, lancée le 9 décembre 2026 sur le
code final de la branche (les lignes du blocage et le total) :

```
$ DATABASE_URL=postgresql://parlia:$POSTGRES_MDP@localhost:5461/parlia uv run pytest --cov --cov-fail-under=80 -q
Name                                   Stmts   Miss  Cover
----------------------------------------------------------
bloc3_application/app.py                  97      0   100%
commun/blocage.py                         43      0   100%
commun/securite.py                        44      0   100%
----------------------------------------------------------
TOTAL                                   1033     31    97%
Required test coverage of 80% reached. Total coverage: 97.00%
308 passed, 2 warnings in 17.98s
```

Les tests du compteur et de `/token` seuls, sans base :

```
$ uv run pytest tests/test_blocage.py tests/test_securite.py -q
47 passed, 1 warning in 0.41s
```

Le style et la sécurité du code, comme dans la chaîne GitHub :

```
$ uv run ruff check . && uv run ruff format --check .
All checks passed!
82 files already formatted
```
```
$ uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc2_service_ia bloc3_application ; echo "code $?"
[tester]	WARNING	nosec encountered (B105), but no failed test on file commun/securite.py:126
[tester]	WARNING	nosec encountered (B105), but no failed test on file commun/securite.py:126
code 0
```

## Ce que l'essai ne montre pas

- L'essai ne passe pas par un serveur mandataire : il ne montre pas la
  limite écrite dans `docs/securite-owasp.md` (derrière un mandataire, tous
  les appelants ont la même adresse).
- La purge des couples de plus de 15 minutes et la mémoire pleine
  (10 000 couples) ne se voient pas de l'extérieur. Elles sont vérifiées par
  `tests/test_blocage.py` (`test_les_essais_de_plus_de_quinze_minutes_quittent_la_memoire`,
  `test_une_memoire_pleine_oublie_le_plus_ancien_essai_non_bloque`,
  `test_une_memoire_pleine_d_entrees_expirees_accepte_un_nouveau_couple`,
  `test_une_memoire_pleine_de_blocages_refuse_un_nouveau_couple`) et
  `tests/test_securite.py` (`test_une_memoire_pleine_de_blocages_repond_429_au_nouveau_venu`).
  Les services de l'essai tournaient avec le code d'avant la dernière
  correction, qui ne change que ce cas de la mémoire pleine : il oubliait
  alors le couple le plus ancien, même bloqué ; il oublie désormais le plus
  ancien essai non bloqué, jamais un blocage en cours. Aucune section de
  l'essai n'atteint ce cas.
- La fin du délai est aussi vérifiée sans attendre, avec une fausse horloge :
  `tests/test_blocage.py`, `test_le_blocage_finit_apres_quinze_minutes`.
