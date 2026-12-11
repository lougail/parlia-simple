# L'installation en préproduction, sur une machine Azure — 11 décembre 2026

## Ce que l'essai prouve

Sur une machine Linux neuve, louée chez Azure, la section « Lancer le projet »
du README suffit à obtenir les sept services en marche, avec les vraies
données du Sénat. Un seul écart : l'entraînement du modèle demande plus de
mémoire que la machine n'en a (partie 4). Le modèle entraîné sur mon poste y
est copié.

L'adresse de la machine est remplacée par `<adresse>` dans cette page, et mon
adresse de compte par `prenom.nom@exemple.fr`.

## 1. La machine

| | |
|---|---|
| Hébergeur | Azure, région France Central, en paiement à l'usage |
| Système | Ubuntu Server 24.04 LTS |
| Taille | Standard D2als v6 : 2 cœurs, 4 Go de mémoire, 0,0944 $ l'heure |
| Disque | 30 Go, supprimé avec la machine |
| Ouvert sur Internet | Le port SSH (22), rien d'autre |
| Garde-fous | Un budget de 10 $ par mois avec deux alertes par courriel, et un arrêt automatique chaque soir à 23 heures |

Je voulais une taille moins chère (B2als v2, 0,0425 $ l'heure). Mon abonnement
est neuf et n'a aucun quota pour cette famille : Azure a refusé la création,
puis la demande de quota. La D2als v6 est la plus petite taille que mon
abonnement peut créer dans cette région.

Première connexion, avec la clé créée par Azure :

```
$ ssh -i ~/.ssh/parlia-preprod_key.pem azureuser@<adresse>
Welcome to Ubuntu 24.04.5 LTS (GNU/Linux 7.0.0-1020-azure x86_64)
[…]
  Usage of /:   6.5% of 28.02GB   Processes:             145
  Memory usage: 8%                Users logged in:       0
[…]
azureuser@parlia-preprod:~$
```

## 2. Docker, le code et uv

Docker vient des paquets d'Ubuntu :

```
$ sudo apt update && sudo apt install -y docker.io docker-compose-v2 docker-buildx
[…]
Setting up docker-compose-v2 (2.40.3+ds1-0ubuntu1~24.04.1) ...
Setting up docker.io (29.1.3-0ubuntu3~24.04.2) ...
Setting up docker-buildx (0.30.1-0ubuntu1~24.04.1) ...
[…]
$ sudo usermod -aG docker azureuser && newgrp docker
$ docker ps
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES
```

Le dépôt est privé. La machine le lit avec une clé de déploiement : une clé
SSH créée sur la machine, que j'ajoute au dépôt dans GitHub en lecture seule.
Elle ne donne accès qu'à ce dépôt, et ne permet pas d'y écrire.

```
$ ssh-keygen -t ed25519 -f ~/.ssh/github_parlia -N "" -C "parlia-preprod"
Your identification has been saved in /home/azureuser/.ssh/github_parlia
Your public key has been saved in /home/azureuser/.ssh/github_parlia.pub
$ git clone -c core.sshCommand="ssh -i ~/.ssh/github_parlia -o IdentitiesOnly=yes" git@github.com:lougail/parlia-simple.git
Cloning into 'parlia-simple'...
[…]
Receiving objects: 100% (1371/1371), 3.03 MiB | 5.03 MiB/s, done.
Resolving deltas: 100% (951/951), done.
```

Puis uv, comme le dit le README :

```
$ curl -LsSf https://astral.sh/uv/install.sh | sh && source $HOME/.local/bin/env && cd parlia-simple && uv --version
downloading uv 0.13.14 x86_64-unknown-linux-gnu
[…]
uv 0.13.14 (x86_64-unknown-linux-gnu)
```

## 3. Les réglages, la base et la collecte

Le fichier `.env` est écrit sur la machine, avec des secrets tirés au hasard
par Python. Aucun n'est repris de mon poste. La clé Mistral reste vide : la
préproduction n'appelle pas le service d'IA. `COOKIE_SECURISE` vaut 0 parce
que l'application est lue en HTTP, à travers un tunnel SSH (partie 6).

```
$ P=$(python3 -c "import secrets; print(secrets.token_urlsafe(24))")
$ cat > .env <<EOF
POSTGRES_PASSWORD=$P
DATABASE_URL=postgresql://parlia:$P@localhost:5434/parlia
SENAT_SOURCE_URL=postgresql://parlia:$P@localhost:5434/senat_source
JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
API_UTILISATEUR=parlia
API_MOT_DE_PASSE=$(python3 -c "import secrets; print(secrets.token_urlsafe(18))")
URL_API_MODELE=http://localhost:8001
GRAFANA_MOT_DE_PASSE=$(python3 -c "import secrets; print(secrets.token_urlsafe(18))")
COOKIE_SECURISE=0
MISTRAL_API_KEY=
EOF
$ chmod 600 .env
$ cut -d= -f1 .env
POSTGRES_PASSWORD
DATABASE_URL
SENAT_SOURCE_URL
JWT_SECRET
API_UTILISATEUR
API_MOT_DE_PASSE
URL_API_MODELE
GRAFANA_MOT_DE_PASSE
COOKIE_SECURISE
MISTRAL_API_KEY
```

La base :

```
$ uv sync && docker compose up -d db && docker compose ps
[…]
 ✔ Network parlia-simple_default          Created                             0.1s
 ✔ Volume parlia-simple_donnees_postgres  Created                             0.0s
 ✔ Container parlia-simple-db-1           S...                                2.0s
NAME                 IMAGE                COMMAND                  SERVICE   CREATED         STATUS                                     PORTS
parlia-simple-db-1   postgres:18-alpine   "docker-entrypoint.s…"   db        3 seconds ago   Up Less than a second (health: starting)   127.0.0.1:5434->5432/tcp
```

La collecte, puis l'entraînement, enchaînés :

```
$ uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat && uv run --env-file .env python -m bloc1_donnees.collecte && uv run --env-file .env python -m bloc2_modele.entrainer
2026-12-11 10:12:20,794 INFO mettre_a_jour_base_senat Téléchargement de https://data.senat.fr/data/questions/questions.zip
2026-12-11 10:12:30,410 INFO mettre_a_jour_base_senat Archive téléchargée : 285 Mo
2026-12-11 10:12:35,902 INFO mettre_a_jour_base_senat Dump extrait : 998 Mo
2026-12-11 10:13:25,977 INFO mettre_a_jour_base_senat Dump restauré (2 erreur(s) de psql, 2 attendues sur le rôle postgres)
2026-12-11 10:13:26,092 INFO mettre_a_jour_base_senat 294980 questions dans la base du Sénat
2026-12-11 10:13:33,350 INFO collecte_base_senat 4666 questions rangées
[…]
2026-12-11 10:14:48,410 INFO collecte_base_senat 47664 questions rangées
2026-12-11 10:14:50,764 INFO mettre_a_jour_base_senat Base senat_source effacée
2026-12-11 10:14:50,764 INFO mettre_a_jour_base_senat Fichiers téléchargés effacés
2026-12-11 10:14:50,764 INFO mettre_a_jour_base_senat Terminé : 47664 questions de la base du Sénat rangées dans ParlIA
2026-12-11 10:14:51,708 INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-11 10:14:51,916 INFO collecte 4756 questions après nettoyage
2026-12-11 10:14:57,239 INFO collecte 4756 questions rangées dans la base
2026-12-11 10:15:01,258 INFO entrainer 32317 exemples, 24 périmètres
```

La collecte entière prend deux minutes et demie : 47 664 questions de la base
du Sénat, puis 4 756 du fichier récent.

## 4. L'entraînement s'arrête, faute de mémoire

La dernière ligne ci-dessus est celle de l'entraînement. Il aurait dû finir
par une ligne « Scores : … ». Il n'écrit plus rien, et aucun message d'erreur
ne s'affiche. Le journal de Linux donne la raison :

```
$ ls -la modele/ ; free -h ; sudo dmesg | grep -i -E "out of memory|killed process" | tail -3
total 8
drwxrwxr-x  2 azureuser docker 4096 Dec 11 10:07 .
drwxrwxr-x 15 azureuser docker 4096 Dec 11 10:11 ..
-rw-rw-r--  1 azureuser docker    0 Dec 11 10:07 .gitkeep
               total        used        free      shared  buff/cache   available
Mem:           3.8Gi       819Mi       2.8Gi       147Mi       657Mi       3.0Gi
Swap:             0B          0B          0B
[ 3151.587725] Out of memory: Killed process 4571 (python) total-vm:5070268kB, anon-rss:3303264kB, file-rss:2888kB, shmem-rss:0kB, UID:1000 pgtables:7284kB oom_score_adj:0
```

L'entraînement occupait 3,3 Go sur une machine qui en a 3,8 : Linux l'a
arrêté. Aucun fichier de modèle n'a été écrit, et la collecte est intacte.

Je n'agrandis pas la machine pour un entraînement. Je copie le modèle entraîné
la veille sur mon poste, avec le même code et presque les mêmes données
(32 285 exemples sur mon poste, 32 317 sur la machine). La préproduction sert
le modèle ; elle ne l'entraîne pas. Depuis mon poste :

```
$ scp -i ~/.ssh/parlia-preprod_key.pem modele/modele.joblib modele/scores.json azureuser@<adresse>:parlia-simple/modele/
modele.joblib               100%   82MB   4.8MB/s   00:17
scores.json                 100%  177     9.0KB/s   00:00
```

## 5. Les sept services et le premier compte

Après un `git pull`, pour prendre la version du jour :

```
$ docker compose up -d --build && docker compose ps
[…]
NAME                          IMAGE                       COMMAND                  SERVICE       CREATED             STATUS                       PORTS
parlia-simple-api-donnees-1   parlia-simple-api-donnees   "uvicorn bloc1_donne…"   api-donnees   9 seconds ago       Up 1 second                  127.0.0.1:8000->8000/tcp
parlia-simple-api-modele-1    parlia-simple-api-modele    "uvicorn bloc2_model…"   api-modele    9 seconds ago       Up 2 seconds                 127.0.0.1:8001->8001/tcp
parlia-simple-application-1   parlia-simple-application   "uvicorn bloc3_appli…"   application   3 seconds ago       Up 1 second                  127.0.0.1:8002->8002/tcp
parlia-simple-db-1            postgres:18-alpine          "docker-entrypoint.s…"   db            About an hour ago   Up About an hour (healthy)   127.0.0.1:5434->5432/tcp
parlia-simple-grafana-1       grafana/grafana:13.3.2      "/run.sh"                grafana       3 seconds ago       Up 1 second                  127.0.0.1:3000->3000/tcp
parlia-simple-prometheus-1    prom/prometheus:v3.16.0     "/bin/prometheus --c…"   prometheus    9 seconds ago       Up 2 seconds                 127.0.0.1:9090->9090/tcp
parlia-simple-prototype-1     parlia-simple-prototype     "python -m streamlit…"   prototype     3 seconds ago       Up 2 seconds                 127.0.0.1:8501->8501/tcp
$ uv run --env-file .env python -m bloc3_application.comptes prenom.nom@exemple.fr --admin
Mot de passe (12 caractères au moins) :
2026-12-11 12:00:31,036 INFO comptes Compte 1 créé, rôle administrateur
Compte créé : prenom.nom@exemple.fr (administrateur)
```

## 6. Voir l'application depuis mon poste

Comme sur mon poste, les services n'écoutent que la machine elle-même
(`127.0.0.1`). Je les lis par un tunnel SSH : chaque `-L` relie un port de mon
poste à un service de la machine. Les ports de mon poste portent un « 1 »
devant, pour ne pas gêner la version locale.

```
$ ssh -i ~/.ssh/parlia-preprod_key.pem -N -L 18002:localhost:8002 -L 13000:localhost:3000 -L 19090:localhost:9090 -L 18000:localhost:8000 -L 18001:localhost:8001 -L 18501:localhost:8501 azureuser@<adresse>
```

Les sept services répondent, et je me connecte à l'application avec le compte
créé à la partie 5 :

```
$ for u in "18002/connexion" "18002/inscription" "18000/docs" "18001/docs" "18501/" "19090/-/healthy" "13000/api/health"; do printf "%s -> " "$u"; curl -s -o /dev/null -m 8 -w "%{http_code}\n" "http://localhost:$u"; done
18002/connexion -> 200
18002/inscription -> 200
18000/docs -> 200
18001/docs -> 200
18501/ -> 200
19090/-/healthy -> 200
13000/api/health -> 200
```

Prometheus voit ses trois cibles, et aucune des quatre alertes ne sonne
(lu dans `http://localhost:19090/api/v1/targets` et `/api/v1/rules`) :

```
api-donnees http://api-donnees:8000/metrics up
api-modele http://api-modele:8001/metrics up
application http://application:8002/metrics up
ServiceArrete inactive
ErreursServeur inactive
ConfianceDuModeleBasse inactive
MinistereSansPerimetre inactive
```

## Ce que l'essai laisse à faire

- La machine s'éteint chaque soir à 23 heures, et les services n'ont pas de
  règle de redémarrage : après un arrêt, il faut relancer
  `docker compose up -d`.
- La préproduction n'a pas les vecteurs de la recherche par embeddings, ni de
  clé Mistral : elle montre le modèle et l'application, pas la commande
  `repondre`.
