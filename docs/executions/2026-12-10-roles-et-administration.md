# Essai du 10 décembre 2026 · Les rôles et la page d'administration

Ce que l'essai montre : la colonne `role` s'ajoute à une table qui a déjà un
compte, sans rien effacer, et le schéma se rejoue ; la commande crée un
administrateur avec `--admin` et un utilisateur sans ; une personne non
connectée est renvoyée à la connexion ; un utilisateur reçoit 403 sur la page
et sur chacune de ses actions, et ne voit pas le lien « Administration » ;
l'administrateur ouvre la page, crée un compte, change un rôle, supprime un
compte ; un changement de rôle compte dès la requête suivante, avec le même
cookie ; le dernier administrateur garde son rôle ; chaque refus donne un
message clair, jamais une erreur 500 ; le journal note les changements par le
numéro du compte, sans email ni mot de passe. Le code :
`bloc3_application/comptes.py` et `bloc3_application/app.py`. Le document qui
interprète ces sorties : `docs/securite-owasp.md` (API5 et A01).

La pile jetable :

- une base postgres:18-alpine dans un conteneur à part (`essai-roles`, port
  `127.0.0.1:5440`), effacée après l'essai ;
- l'application, lancée depuis la branche avec
  `uv run uvicorn bloc3_application.app:app --host 127.0.0.1 --port 8040`,
  son journal écrit dans `application.log`. L'API du modèle n'est pas lancée :
  l'essai porte sur les comptes.

Les mots de passe d'essai sont tirés au hasard (`openssl rand -hex 12`) et
restent dans l'environnement : la sortie écrit `$ADMIN_MDP`, `$UTIL_MDP` ou
`$NOUVEAU_MDP`, jamais leur valeur. Les adresses email sont inventées.

Pour lire les commandes :

- `$A` : l'adresse de l'application, `http://127.0.0.1:8040` ;
- `$J` : le dossier de l'essai, où vivent les cookies (`util.txt` pour
  l'utilisateur, `admin.txt` pour l'administrateur) et le journal ;
- `psql_` : envoie du SQL à la base du conteneur
  (`docker exec -i essai-roles psql -U parlia -d parlia -q -v ON_ERROR_STOP=1`) ;
- `code` : lance `curl` et n'affiche que le code HTTP
  (`curl -s -o /dev/null -w 'HTTP %{http_code}\n'`) ;
- `resume` : ne garde de la page que le code HTTP et le message affiché
  (`grep -o 'HTTP [0-9]*\|<p class="..." role="...">...</p>'`).

Les numéros des comptes : 1 est le compte d'avant les rôles
(`ancien@exemple.fr`, avec une fausse empreinte : il ne sert qu'à montrer
qu'aucun compte n'est perdu), 2 l'administrateur, 3 l'utilisateur, 4 le compte créé
sur la page.

**Le dernier administrateur et la suppression.** Sur la page, le seul
administrateur qui pourrait supprimer le dernier administrateur, c'est lui-même :
la règle « pas son propre compte » répond donc en premier (section 8). La
règle « pas le dernier administrateur » de `supprimer_un_compte` sert quand
deux administrateurs agissent au même instant. Elle est essayée sur une vraie
base par `tests/test_comptes_base.py`.

Le script a été lancé une fois, de haut en bas, le 10 décembre 2026.

Début : 2026-12-10 09:19:23

## 1 · Une table d'avant les rôles, avec un compte, puis les schémas rejoués

```text
$ echo "CREATE TABLE utilisateur (id SERIAL PRIMARY KEY, email TEXT NOT NULL UNIQUE, mot_de_passe_hache TEXT NOT NULL); INSERT INTO utilisateur (email, mot_de_passe_hache) VALUES ('ancien@exemple.fr', 'empreinte-factice');" | psql_

$ psql_ < bloc1_donnees/schema.sql && psql_ < bloc3_application/schema_application.sql && psql_ < bloc3_application/schema_application.sql && echo "joués sans erreur"
NOTICE:  column "texte" of relation "question" already exists, skipping
NOTICE:  relation "utilisateur" already exists, skipping
NOTICE:  relation "utilisateur" already exists, skipping
NOTICE:  column "role" of relation "utilisateur" already exists, skipping
NOTICE:  relation "prediction" already exists, skipping
joués sans erreur

$ docker exec essai-roles psql -U parlia -d parlia -c "\d utilisateur"
                                  Table "public.utilisateur"
       Column       |  Type   | Collation | Nullable |                 Default                 
--------------------+---------+-----------+----------+-----------------------------------------
 id                 | integer |           | not null | nextval('utilisateur_id_seq'::regclass)
 email              | text    |           | not null | 
 mot_de_passe_hache | text    |           | not null | 
 role               | text    |           | not null | 'utilisateur'::text
Indexes:
    "utilisateur_pkey" PRIMARY KEY, btree (id)
    "utilisateur_email_key" UNIQUE CONSTRAINT, btree (email)
Check constraints:
    "utilisateur_role_check" CHECK (role = ANY (ARRAY['utilisateur'::text, 'administrateur'::text]))
Referenced by:
    TABLE "prediction" CONSTRAINT "prediction_utilisateur_id_fkey" FOREIGN KEY (utilisateur_id) REFERENCES utilisateur(id) ON DELETE CASCADE
```

## 2 · Un administrateur et un utilisateur, créés par la commande

```text
$ echo "$ADMIN_MDP" | uv run python -m bloc3_application.comptes admin@exemple.fr --admin 2>/dev/null
Compte créé : admin@exemple.fr (administrateur)

$ echo "$UTIL_MDP" | uv run python -m bloc3_application.comptes utilisateur@exemple.fr 2>/dev/null
Compte créé : utilisateur@exemple.fr (utilisateur)

$ echo court | uv run python -m bloc3_application.comptes court@exemple.fr 2>&1 | tail -1
Le mot de passe doit faire au moins 12 caractères.

$ docker exec essai-roles psql -U parlia -d parlia -c "SELECT id, email, role, left(mot_de_passe_hache, 7) AS debut_empreinte FROM utilisateur ORDER BY id"
 id |         email          |      role      | debut_empreinte 
----+------------------------+----------------+-----------------
  1 | ancien@exemple.fr      | utilisateur    | emprein
  2 | admin@exemple.fr       | administrateur | $2b$12$
  3 | utilisateur@exemple.fr | utilisateur    | $2b$12$
(3 rows)


$ docker exec essai-roles psql -U parlia -d parlia -c "UPDATE utilisateur SET role = 'chef' WHERE id = 2" 2>&1 | head -1
ERROR:  new row for relation "utilisateur" violates check constraint "utilisateur_role_check"
```

## 3 · Sans connexion : retour à la page de connexion

```text
$ curl -s -o /dev/null -w "HTTP %{http_code} vers %{redirect_url}\n" $A/administration
HTTP 303 vers http://127.0.0.1:8040/connexion

$ curl -s -o /dev/null -w "HTTP %{http_code} vers %{redirect_url}\n" -X POST $A/administration/comptes/2/suppression
HTTP 303 vers http://127.0.0.1:8040/connexion
```

## 4 · L'utilisateur : 403 sur la page et sur chaque action, pas de lien dans le menu

```text
$ code -c $J/util.txt -d email=utilisateur@exemple.fr --data-urlencode "mot_de_passe=$UTIL_MDP" $A/connexion
HTTP 303

$ code -b $J/util.txt $A/
HTTP 200

$ curl -s -b $J/util.txt $A/ | grep -c "href=\"/administration\""
0

$ code -b $J/util.txt $A/administration
HTTP 403

$ curl -s -b $J/util.txt $A/administration | grep -o "<h1>.*</h1>\|<p>Cette page[^<]*</p>"
<h1>Accès refusé</h1>
<p>Cette page est réservée aux administrateurs. Votre compte n'y a pas accès.</p>

$ code -b $J/util.txt -d email=intrus@exemple.fr -d mot_de_passe=un-mot-de-passe-long -d role=administrateur $A/administration/comptes
HTTP 403

$ code -b $J/util.txt -d role=administrateur $A/administration/comptes/3/role
HTTP 403

$ code -b $J/util.txt -X POST $A/administration/comptes/2/suppression
HTTP 403
```

## 5 · L'administrateur : la page s'ouvre, le lien est dans le menu

```text
$ code -c $J/admin.txt -d email=admin@exemple.fr --data-urlencode "mot_de_passe=$ADMIN_MDP" $A/connexion
HTTP 303

$ curl -s -b $J/admin.txt $A/ | grep -o "<a href=\"/administration\">Administration</a>"
<a href="/administration">Administration</a>

$ code -b $J/admin.txt $A/administration
HTTP 200

$ curl -s -b $J/admin.txt $A/administration | grep -o "<td>[^<]*</td>"
<td>admin@exemple.fr</td>
<td>administrateur</td>
<td>ancien@exemple.fr</td>
<td>utilisateur</td>
<td>utilisateur@exemple.fr</td>
<td>utilisateur</td>
```

## 6 · Créer un compte, puis les refus

```text
$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d email=nouveau@exemple.fr --data-urlencode "mot_de_passe=$NOUVEAU_MDP" -d role=utilisateur $A/administration/comptes | resume
<p class="message" role="status">Compte créé.</p>
HTTP 200

$ code -d email=nouveau@exemple.fr --data-urlencode "mot_de_passe=$NOUVEAU_MDP" $A/connexion
HTTP 303

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d email=NOUVEAU@exemple.fr --data-urlencode "mot_de_passe=$NOUVEAU_MDP" -d role=utilisateur $A/administration/comptes | resume
<p class="erreur" role="alert">Cet email a déjà un compte.</p>
HTTP 400

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d email=autre@exemple.fr -d mot_de_passe=court -d role=utilisateur $A/administration/comptes | resume
<p class="erreur" role="alert">Le mot de passe doit faire au moins 12 caractères.</p>
HTTP 400

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d email=autre@exemple.fr -d mot_de_passe=$(printf "x%.0s" $(seq 80)) -d role=utilisateur $A/administration/comptes | resume
<p class="erreur" role="alert">Le mot de passe doit faire au plus 72 octets.</p>
HTTP 400

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d email=autre@exemple.fr --data-urlencode "mot_de_passe=$NOUVEAU_MDP" -d role=chef $A/administration/comptes | resume
<p class="erreur" role="alert">Le rôle doit être « utilisateur » ou « administrateur ».</p>
HTTP 400
```

## 7 · Changer un rôle : l'effet est immédiat, sans se reconnecter

```text
$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d role=administrateur $A/administration/comptes/3/role | resume
<p class="message" role="status">Rôle changé.</p>
HTTP 200

$ code -b $J/util.txt $A/administration
HTTP 200

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d role=utilisateur $A/administration/comptes/3/role | resume
<p class="message" role="status">Rôle changé.</p>
HTTP 200

$ code -b $J/util.txt $A/administration
HTTP 403

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d role=chef $A/administration/comptes/3/role | resume
<p class="erreur" role="alert">Le rôle doit être « utilisateur » ou « administrateur ».</p>
HTTP 400

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d role=utilisateur $A/administration/comptes/999/role | resume
<p class="erreur" role="alert">Ce compte n&#39;existe pas.</p>
HTTP 404
```

## 8 · Le dernier administrateur est protégé

```text
$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -d role=utilisateur $A/administration/comptes/2/role | resume
<p class="erreur" role="alert">Le dernier administrateur ne peut pas perdre son rôle.</p>
HTTP 400

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -X POST $A/administration/comptes/2/suppression | resume
<p class="erreur" role="alert">Un administrateur ne peut pas supprimer son propre compte.</p>
HTTP 400

$ docker exec essai-roles psql -U parlia -d parlia -c "SELECT id, role FROM utilisateur WHERE id = 2"
 id |      role      
----+----------------
  2 | administrateur
(1 row)
```

## 9 · Supprimer un compte

```text
$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -X POST $A/administration/comptes/4/suppression | resume
<p class="message" role="status">Compte supprimé.</p>
HTTP 200

$ curl -s -w "HTTP %{http_code}\n" -b $J/admin.txt -X POST $A/administration/comptes/4/suppression | resume
<p class="erreur" role="alert">Ce compte n&#39;existe pas.</p>
HTTP 404

$ code -d email=nouveau@exemple.fr --data-urlencode "mot_de_passe=$NOUVEAU_MDP" $A/connexion
HTTP 401

$ docker exec essai-roles psql -U parlia -d parlia -c "SELECT id, email, role FROM utilisateur ORDER BY id"
 id |         email          |      role      
----+------------------------+----------------
  1 | ancien@exemple.fr      | utilisateur
  2 | admin@exemple.fr       | administrateur
  3 | utilisateur@exemple.fr | utilisateur
(3 rows)
```

## 10 · Le journal de l'application

```text
$ grep -E "INFO comptes|WARNING application" $J/application.log | cut -d" " -f3-
WARNING application Administration refusée au compte 3 : il n'est pas administrateur
WARNING application Administration refusée au compte 3 : il n'est pas administrateur
WARNING application Administration refusée au compte 3 : il n'est pas administrateur
WARNING application Administration refusée au compte 3 : il n'est pas administrateur
WARNING application Administration refusée au compte 3 : il n'est pas administrateur
INFO comptes Compte 4 créé, rôle utilisateur
INFO comptes Rôle du compte 3 changé en administrateur
INFO comptes Rôle du compte 3 changé en utilisateur
WARNING application Administration refusée au compte 3 : il n'est pas administrateur
INFO comptes Compte 4 supprimé
WARNING application Connexion refusée : email ou mot de passe incorrect

$ grep -c "exemple\.fr" $J/application.log
0

$ grep -c -F -e "$ADMIN_MDP" -e "$UTIL_MDP" -e "$NOUVEAU_MDP" $J/application.log
0
```

Fin : 2026-12-10 09:19:28

## 11 · Les contrôles et la suite de tests

Lancés sur la branche, après la relecture, contre une base jetable neuve
(le même conteneur `essai-roles`, recréé vide). Les quatre lignes de
couverture de `bloc3_application` sont gardées, avec le total. Les
avertissements de pytest sont masqués (`-p no:warnings`).

```text
$ uv run ruff check . && uv run ruff format --check .
All checks passed!
89 files already formatted

$ uv run bandit -q -r commun bloc1_donnees bloc2_modele bloc2_service_ia bloc3_application; echo "code de sortie : $?"
code de sortie : 0

$ uv run pytest -q -m "not integration"   (sans DATABASE_URL)
393 passed, 32 deselected in 17.87s

$ DATABASE_URL=... uv run pytest -q --cov --cov-fail-under=80
bloc3_application/__init__.py                   0      0   100%
bloc3_application/app.py                      165      0   100%
bloc3_application/comptes.py                   87      1    99%
bloc3_application/tri_des_donnees.py           28      1    96%
TOTAL                                        1285     26    98%
Required test coverage of 80% reached. Total coverage: 97.98%
425 passed in 25.07s
```
