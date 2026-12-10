# Essai du 10 décembre 2026 · La page « Créer un compte »

Ce que l'essai montre : la page d'inscription s'affiche avec ses labels et
ses liens ; une inscription crée un compte `utilisateur`, même avec un champ
`role=administrateur` forgé ; ce compte se connecte, et reçoit 403 sur
l'administration ; chaque refus donne 400 et un message clair, garde l'email
dans le champ et jamais le mot de passe ; un email déjà pris reçoit un
message général ; le sixième envoi depuis une même adresse est bloqué (429),
sans créer de compte, et la connexion du même poste n'est pas bloquée ; un
email libre et un email déjà pris prennent le même temps ; le journal note
les inscriptions par le numéro du compte, sans email ni mot de passe. Le
code : `bloc3_application/app.py` (`inscription`, `s_inscrire`) et
`bloc3_application/comptes.py` (`creer_un_compte`, `EmailDejaPris`). Le
document qui interprète ces sorties : `docs/securite-owasp.md` (API5, API6,
A07, A09 et A10).

La pile jetable :

- une base postgres:18-alpine dans un conteneur à part
  (`essai-inscription`, port `127.0.0.1:5441`), vide, avec les deux schémas
  joués (`bloc1_donnees/schema.sql`, puis
  `bloc3_application/schema_application.sql`), effacée après l'essai ;
- l'application, lancée depuis la branche avec
  `uv run uvicorn bloc3_application.app:app --host 127.0.0.1 --port 8041`,
  son journal écrit dans `application.log`. L'API du modèle n'est pas
  lancée : l'essai porte sur les comptes.

Les mots de passe d'essai sont tirés au hasard (`openssl rand -hex 12`) et
restent dans l'environnement : la sortie écrit `$MDP` ou `$AUTRE_MDP`, jamais
leur valeur. Les adresses email sont inventées.

Pour lire les commandes :

- `$A` : l'adresse de l'application, `http://127.0.0.1:8041` ;
- `$J` : le dossier de l'essai, où vivent le cookie (`nouvelle.txt`) et le
  journal ;
- `psql_` : envoie du SQL à la base du conteneur
  (`docker exec -i essai-inscription psql -U parlia -d parlia`) ;
- `code` : lance `curl` et n'affiche que le code HTTP
  (`curl -s -o /dev/null -w 'HTTP %{http_code}\n'`) ;
- `resume` : ne garde de la page que le code HTTP et le message affiché
  (`grep -o 'HTTP [0-9]*\|<p class="..." role="...">...</p>'`).

**Pourquoi l'application a été lancée quatre fois.** Le frein de
l'inscription compte cinq envois par adresse et par quart d'heure, et tous
les envois de l'essai partent de `127.0.0.1`. L'essai en fait plus de
vingt. Le compteur vit dans la mémoire du service : il repart de zéro quand
le service redémarre. C'est une limite connue du blocage
(`docs/securite-owasp.md`, « Les limites connues »), utilisée ici pour
continuer l'essai. Chaque section dit dans quel lancement elle a tourné :

1. premier lancement : sections 1, 2, 3, 5, les deux premiers refus de la
   section 4, puis la section 6 (le sixième envoi) ;
2. deuxième lancement : les autres refus de la section 4, puis de nouveau
   un sixième envoi bloqué ;
3. troisième lancement : le formulaire vide (section 4), puis les deux
   premières mesures du temps (section 7) ;
4. quatrième lancement : les deux autres mesures du temps, puis le journal
   (section 8).

La base, elle, n'a pas été touchée entre les lancements.

Début : 2026-12-10 09:54:29

## 1 · Les deux pages et leurs liens

```text
$ code $A/inscription
HTTP 200

$ curl -s $A/inscription | grep -o "<label for=\"[a-z_]*\">[^<]*</label>\|autocomplete=\"[a-z-]*\"\|aria-describedby=\"[a-z-]*\"\|<a href=\"/connexion\">[^<]*</a>"
<label for="email">Email</label>
autocomplete="username"
<label for="mot_de_passe">Mot de passe</label>
autocomplete="new-password"
aria-describedby="aide-mot-de-passe"
<label for="confirmation">Confirmation du mot de passe</label>
autocomplete="new-password"
aria-describedby="aide-confirmation"
<a href="/connexion">J'ai déjà un compte</a>

$ curl -s $A/inscription | grep -c "name=\"role\"\|<script"
0

$ curl -s $A/inscription | tr -s " \n" " " | grep -o "L.application garde[^<]*"
L'application garde votre email, une empreinte de votre mot de passe (jamais le mot de passe lui-même) et le titre des questions que vous posez (12 mois au plus). Un administrateur peut supprimer votre compte, et son historique avec lui.

$ curl -s $A/connexion | grep -o "<a href=\"/inscription\">[^<]*</a>"
<a href="/inscription">Créer un compte</a>
```

Après l'essai, la relecture a changé « (12 mois au plus) » en « (environ
12 mois) » dans cette phrase : l'historique est effacé chaque mois, après
12 mois, donc une question peut rester un peu plus de 12 mois
(`docs/rgpd.md`, procédure 1).

## 2 · L'inscription réussie, avec un champ `role=administrateur` forgé

```text
$ curl -s -o /dev/null -w "HTTP %{http_code} vers %{redirect_url}\n" -d email=nouvelle@exemple.fr --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$MDP" -d role=administrateur $A/inscription
HTTP 303 vers http://127.0.0.1:8041/connexion?compte=cree

$ curl -s "$A/connexion?compte=cree" | resume
<p class="message" role="status">Compte créé. Vous pouvez vous connecter.</p>

$ psql_ -c "SELECT id, email, role, left(mot_de_passe_hache, 7) AS debut_empreinte FROM utilisateur ORDER BY id"
 id |        email        |    role     | debut_empreinte 
----+---------------------+-------------+-----------------
  1 | nouvelle@exemple.fr | utilisateur | $2b$12$
(1 row)
```

## 3 · Ce compte se connecte, et n'ouvre pas l'administration

```text
$ code -c $J/nouvelle.txt -d email=nouvelle@exemple.fr --data-urlencode "mot_de_passe=$MDP" $A/connexion
HTTP 303

$ code -b $J/nouvelle.txt $A/
HTTP 200

$ code -b $J/nouvelle.txt $A/administration
HTTP 403

$ curl -s -o /dev/null -w "HTTP %{http_code} vers %{redirect_url}\n" -b $J/nouvelle.txt $A/inscription
HTTP 303 vers http://127.0.0.1:8041/
```

## 4 · Les refus : 400, un message, l'email gardé, jamais le mot de passe

Premier lancement :

```text
$ curl -s -w "HTTP %{http_code}\n" -d email=autre@exemple.fr --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$AUTRE_MDP" $A/inscription | resume
<p class="erreur" role="alert">Les deux mots de passe ne sont pas les mêmes.</p>
HTTP 400

$ curl -s -w "HTTP %{http_code}\n" -d email=autre@exemple.fr -d mot_de_passe=court -d confirmation=court $A/inscription | resume
<p class="erreur" role="alert">Le mot de passe doit faire au moins 12 caractères.</p>
HTTP 400
```

Deuxième lancement. `$LONG` vaut 80 fois la lettre « x ». `%00` est le
caractère nul.

```text
$ curl -s -w "\nHTTP %{http_code}\n" -d email=autre@exemple.fr -d mot_de_passe=$LONG -d confirmation=$LONG $A/inscription | resume
<p class="erreur" role="alert">Le mot de passe doit faire au plus 72 octets.</p>
HTTP 400

$ curl -s -w "\nHTTP %{http_code}\n" -d email=sans-arobase.exemple.fr --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$MDP" $A/inscription | resume
<p class="erreur" role="alert">L&#39;email doit contenir « @ ».</p>
HTTP 400

$ curl -s -w "\nHTTP %{http_code}\n" -d "email=nul%00@exemple.fr" --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$MDP" $A/inscription | resume
<p class="erreur" role="alert">L&#39;email doit contenir « @ ».</p>
HTTP 400

$ curl -s -w "\nHTTP %{http_code}\n" -d email=autre@exemple.fr --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$AUTRE_MDP" $A/inscription > $J/page.html
$ grep -o "value=\"[^\"]*\"" $J/page.html
value="autre@exemple.fr"
$ grep -c -F -e "$MDP" -e "$AUTRE_MDP" $J/page.html
0
```

Ce deuxième lancement a aussi envoyé un formulaire vide, entre le caractère
nul et le dernier envoi. Sa sortie à l'écran a été perdue ; le journal
d'accès note bien 400 pour lui, et le journal de l'application la raison
(section 8). Il a été rejoué au troisième lancement :

```text
$ curl -s -w "\nHTTP %{http_code}\n" -X POST $A/inscription | resume
<p class="erreur" role="alert">L&#39;email doit contenir « @ ».</p>
HTTP 400
```

## 5 · L'email déjà pris : un message général

```text
$ curl -s -w "HTTP %{http_code}\n" -d email=NOUVELLE@exemple.fr --data-urlencode "mot_de_passe=$AUTRE_MDP" --data-urlencode "confirmation=$AUTRE_MDP" $A/inscription | resume
<p class="erreur" role="alert">Inscription impossible avec cet email et ce mot de passe.</p>
HTTP 400

$ curl -s -d email=nouvelle@exemple.fr --data-urlencode "mot_de_passe=$AUTRE_MDP" --data-urlencode "confirmation=$AUTRE_MDP" $A/inscription | grep -c "a déjà un compte"
0

$ psql_ -c "SELECT count(*) AS comptes FROM utilisateur"
 comptes 
---------
       1
(1 row)
```

**Ce que cela ne cache pas.** Le message ne dit pas que l'email a un compte.
Mais le code diffère : 400 ici, 303 pour un email libre (section 2).
Quelqu'un peut donc encore tester une adresse. Le frein de la section 6
limite ces essais.

## 6 · Le sixième envoi depuis la même adresse est bloqué

Au premier lancement, les sections 2, 4 (deux refus) et 5 ont fait cinq
envois du formulaire depuis `127.0.0.1`. Le sixième :

```text
$ curl -s -D - -w "HTTP %{http_code}\n" -d email=sixieme@exemple.fr --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$MDP" $A/inscription | grep -i "^retry-after\|role=\"alert\""
retry-after: 900
<p class="erreur" role="alert">Trop d&#39;essais. Réessayez dans 15 minutes.</p>

$ psql_ -c "SELECT count(*) AS comptes FROM utilisateur WHERE email = 'sixieme@exemple.fr'"
 comptes 
---------
       0
(1 row)

$ code -d email=nouvelle@exemple.fr --data-urlencode "mot_de_passe=$MDP" $A/connexion
HTTP 303
```

La connexion du même poste passe : le compteur de l'inscription est à part.

Au deuxième lancement, après les cinq envois de la section 4, le code
était affiché aussi :

```text
$ curl -s -D $J/entetes.txt -w "\nHTTP %{http_code}\n" -d email=sixieme@exemple.fr --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$MDP" $A/inscription | resume; grep -i "^retry-after" $J/entetes.txt
<p class="erreur" role="alert">Trop d&#39;essais. Réessayez dans 15 minutes.</p>
HTTP 429
retry-after: 900
```

Le journal d'accès d'uvicorn, pour ces six envois :

```text
INFO:     127.0.0.1:52392 - "POST /inscription HTTP/1.1" 400 Bad Request
INFO:     127.0.0.1:52393 - "POST /inscription HTTP/1.1" 400 Bad Request
INFO:     127.0.0.1:52394 - "POST /inscription HTTP/1.1" 400 Bad Request
INFO:     127.0.0.1:52395 - "POST /inscription HTTP/1.1" 400 Bad Request
INFO:     127.0.0.1:52396 - "POST /inscription HTTP/1.1" 400 Bad Request
INFO:     127.0.0.1:52397 - "POST /inscription HTTP/1.1" 429 Too Many Requests
```

## 7 · Le temps de réponse : un email libre et un email déjà pris

Une inscription avec un email libre, puis une avec un email déjà pris, deux
fois par lancement (troisième et quatrième). Le temps est le temps total de
`curl`, en secondes.

```text
$ for i in 1 2; do libre=$(curl -s -o /dev/null -w "%{http_code} en %{time_total}" -d email=temps-$i@exemple.fr --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$MDP" $A/inscription); pris=$(curl -s -o /dev/null -w "%{http_code} en %{time_total}" -d email=nouvelle@exemple.fr --data-urlencode "mot_de_passe=$MDP" --data-urlencode "confirmation=$MDP" $A/inscription); echo "essai $i : libre $libre s, déjà pris $pris s"; done
essai 1 : libre 303 en 0.224801 s, déjà pris 400 en 0.231915 s
essai 2 : libre 303 en 0.213613 s, déjà pris 400 en 0.219137 s

$ for i in 3 4; do ... ; done   (la même boucle, au quatrième lancement)
essai 3 : libre 303 en 0.267374 s, déjà pris 400 en 0.220082 s
essai 4 : libre 303 en 0.217477 s, déjà pris 400 en 0.236789 s

$ curl -s -o /dev/null -w "court : %{http_code} en %{time_total} s\n" -d email=autre@exemple.fr -d mot_de_passe=court -d confirmation=court $A/inscription
court : 400 en 0.001340 s
```

**Ce qu'on lit.** Libre ou déjà pris, la réponse prend entre 0,21 et
0,27 seconde : bcrypt calcule l'empreinte dans les deux cas, avant l'envoi à
la base (`comptes.py`, `creer_un_compte`). Le temps ne distingue donc pas
les deux cas ; le code de réponse, si (section 5). Un mot de passe trop
court est refusé en une milliseconde, sans bcrypt : ce refus ne dépend pas
de l'email, il ne dit rien sur un compte.

**Les numéros des comptes sautent** (1, 4, 6, 8, 10, en section 8) : un
`INSERT` refusé pour un email déjà pris consomme quand même un numéro de la
séquence de PostgreSQL. Ces numéros ne sont montrés qu'aux administrateurs
et dans le journal.

## 8 · Le journal de l'application

```text
$ grep -E "Inscription|INFO comptes|WARNING blocage" $J/application.log | cut -d" " -f3-
INFO comptes Compte 1 créé, rôle utilisateur
INFO application Inscription réussie : compte 1 créé
WARNING application Inscription refusée : Inscription impossible avec cet email et ce mot de passe.
WARNING application Inscription refusée : Inscription impossible avec cet email et ce mot de passe.
WARNING application Inscription refusée : Les deux mots de passe ne sont pas les mêmes.
WARNING blocage Identifiant bloqué pour 15 minutes après 5 échecs d'affilée
WARNING application Inscription refusée : Le mot de passe doit faire au moins 12 caractères.
WARNING application Inscription refusée : adresse bloquée après trop d'envois
WARNING application Inscription refusée : Le mot de passe doit faire au plus 72 octets.
WARNING application Inscription refusée : L'email doit contenir « @ ».
WARNING application Inscription refusée : L'email doit contenir « @ ».
WARNING application Inscription refusée : L'email doit contenir « @ ».
WARNING blocage Identifiant bloqué pour 15 minutes après 5 échecs d'affilée
WARNING application Inscription refusée : Les deux mots de passe ne sont pas les mêmes.
WARNING application Inscription refusée : adresse bloquée après trop d'envois
WARNING application Inscription refusée : L'email doit contenir « @ ».
INFO comptes Compte 4 créé, rôle utilisateur
INFO application Inscription réussie : compte 4 créé
WARNING application Inscription refusée : Inscription impossible avec cet email et ce mot de passe.
INFO comptes Compte 6 créé, rôle utilisateur
INFO application Inscription réussie : compte 6 créé
WARNING blocage Identifiant bloqué pour 15 minutes après 5 échecs d'affilée
WARNING application Inscription refusée : Inscription impossible avec cet email et ce mot de passe.
INFO comptes Compte 8 créé, rôle utilisateur
INFO application Inscription réussie : compte 8 créé
WARNING application Inscription refusée : Inscription impossible avec cet email et ce mot de passe.
INFO comptes Compte 10 créé, rôle utilisateur
INFO application Inscription réussie : compte 10 créé
WARNING application Inscription refusée : Inscription impossible avec cet email et ce mot de passe.
WARNING blocage Identifiant bloqué pour 15 minutes après 5 échecs d'affilée
WARNING application Inscription refusée : Le mot de passe doit faire au moins 12 caractères.

$ grep -c "exemple\.fr" $J/application.log
0

$ grep -c -F -e "$MDP" -e "$AUTRE_MDP" $J/application.log
0

$ psql_ -c "SELECT id, email, role FROM utilisateur ORDER BY id"
 id |        email        |    role     
----+---------------------+-------------
  1 | nouvelle@exemple.fr | utilisateur
  4 | temps-1@exemple.fr  | utilisateur
  6 | temps-2@exemple.fr  | utilisateur
  8 | temps-3@exemple.fr  | utilisateur
 10 | temps-4@exemple.fr  | utilisateur
(5 rows)
```

La ligne « Identifiant bloqué pour 15 minutes après 5 échecs d'affilée »
vient de `commun/blocage.py`, partagé avec la connexion. Pour l'inscription,
elle s'écrit au cinquième envoi, réussi ou non : le frein compte chaque
envoi. Elle apparaît quatre fois : une par lancement, chacun ayant fait
cinq envois.

Fin : vers 09:56 (l'heure exacte n'a pas été notée).

## 9 · Les contrôles et la suite de tests

Lancés sur la branche, contre une base jetable neuve (le même conteneur
`essai-inscription`, recréé vide). Les quatre lignes de couverture de
`bloc3_application` sont gardées, avec le total. Les avertissements de
pytest sont masqués (`-p no:warnings`).

```text
$ uv run ruff check . && uv run ruff format --check .
All checks passed!
91 files already formatted

$ uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc2_service_ia bloc3_application; echo "code de sortie : $?"
code de sortie : 0

$ uv run pytest -q -m "not integration"   (sans DATABASE_URL)
423 passed, 33 deselected in 20.58s

$ DATABASE_URL=... uv run pytest -q --cov --cov-fail-under=80
bloc3_application/__init__.py                   0      0   100%
bloc3_application/app.py                      199      0   100%
bloc3_application/comptes.py                   88      1    99%
bloc3_application/tri_des_donnees.py           28      1    96%
TOTAL                                        1320     26    98%
Required test coverage of 80% reached. Total coverage: 98.03%
456 passed in 29.25s
```

Avant ce lot : 425 tests, dont 32 d'intégration
(`docs/executions/2026-12-10-roles-et-administration.md`, section 11).
Après : 456, dont 33 d'intégration. Les 31 nouveaux : les 30 de
`tests/test_inscription.py`, et l'inscription sur une vraie base dans
`tests/test_comptes_base.py`.
