# Les données personnelles de ParlIA

Ce document est le registre des traitements de données personnelles de
ParlIA, et la liste des procédures de tri qui le font respecter. Il suit le
Règlement général sur la protection des données (RGPD).

Une donnée personnelle est une information sur une personne qu'on peut
reconnaître : un email, un nom, une adresse IP (le numéro qui désigne un
ordinateur sur le réseau). Un traitement, c'est ce qu'on
en fait : la collecter, la ranger, la lire, l'effacer.

Les tables citées sont dans `bloc1_donnees/schema.sql` et
`bloc3_application/schema_application.sql`. Les essais sont dans
`docs/executions/2026-12-08-tri-rgpd.md` et, pour le retrait d'une question
qui a une proposition, dans `docs/executions/2026-12-08-corrections-bloc1.md`.

## Le registre des traitements

Une ligne par traitement. La « base légale » est la raison que le RGPD
reconnaît pour traiter la donnée.

| Traitement | Personnes concernées | Données | Pourquoi | Base légale | Combien de temps | Où |
|---|---|---|---|---|---|---|
| 1 · Les comptes de l'application | Les collaborateurs des sénateurs qui utilisent l'outil | L'email ; l'empreinte bcrypt du mot de passe, jamais le mot de passe | Réserver l'outil aux personnes autorisées | Intérêt légitime du responsable de l'outil (article 6.1.f) ; si le Sénat exploitait l'outil, sa mission d'intérêt public (article 6.1.e) | Tant que la personne utilise l'outil ; effacé à sa demande ou à son départ (procédures 2 et 3) | Table `utilisateur` ; le cookie `session` du navigateur, qui porte l'email dans un jeton signé, 30 minutes |
| 2 · L'historique des questions posées | Les mêmes ; et une personne que le titre citerait | Le titre saisi, le premier périmètre proposé, son score, la date, le compte | Montrer à la personne ses dix dernières questions | La même | 12 mois, puis effacé chaque mois (procédure 1) ; avec le compte, s'il est effacé avant | Table `prediction`. Le texte de la question n'est jamais gardé : il sert à la proposition, puis il est oublié (`bloc3_application/app.py`, `poser_une_question`) |
| 3 · Les questions du Sénat | Les sénateurs, nommés au début du texte ; les personnes que le titre ou le texte citent (un maire, une entreprise) | La référence, le titre, le texte, la nature, la date, les ministères, l'adresse de la page | Apprendre au modèle à proposer un ministère ; servir les questions par l'API de données (une interface que d'autres programmes appellent) | Données publiées par le Sénat sous Licence Ouverte, réutilisées pour un intérêt légitime | Durée du projet. Une question retirée à la demande : procédure 5 | Table `question` |
| 4 · La copie de la base complète du Sénat | Les sénateurs | Toute la base publiée, dont le nom, le prénom, la circonscription et le groupe politique de l'auteur | Lire le texte et les questions depuis 2017 (la troisième source) | La même | Le temps de la collecte, quelques minutes, puis effacée par la commande elle-même (procédure 4) | La base `senat_source`, et les fichiers `questions.zip` et `questions.sql`, dans un dossier temporaire du poste |
| 5 · Les journaux des services | Les personnes qui appellent l'application ou les API | L'adresse IP et le port de l'appelant, la page demandée, le code de réponse (journal d'accès d'uvicorn) ; une ligne par connexion refusée et par blocage, sans l'email, le nom ni le mot de passe essayés, et sans l'adresse de l'appelant | Comprendre une panne | Intérêt légitime | Tant que le conteneur existe (voir les limites) | La sortie de `docker compose logs` |
| 6 · Le modèle gardé par la chaîne GitHub | Les personnes citées dans les titres et les textes | Le vocabulaire du modèle : les mots et paires de mots vus au moins deux fois | Garder le modèle et ses scores pour les comparer | La même | 30 jours, puis GitHub l'efface (`retention-days: 30`, `.github/workflows/modele.yml`) | Les artefacts de la chaîne du modèle |
| 7 · L'envoi d'une question au service d'IA du marché (Mistral, sous-traitant ; son contrat reste à vérifier, voir les limites connues) | Les personnes que le titre ou le texte citent (un maire, une entreprise) ; le sénateur auteur, quand son nom n'est pas reconnu ; le ministre choisi au dépôt, quand la formule d’ouverture n’est pas reconnue (0,78 % des textes) | Le titre et le texte d'une question écrite, sans la formule d'ouverture ni le nom de l'auteur quand ils sont reconnus ; avec eux, la consigne et la liste des 24 périmètres. Jamais la référence, la date ni le ministère qui a répondu | Faire proposer un périmètre pour une question écrite sans réponse, et mesurer le service sur 96 questions au plus (4 par périmètre) dont la réponse est connue. Rien ne part tout seul : seulement quand une personne lance `bloc2_service_ia.etiqueter` ou `bloc2_service_ia.mesurer` | Celle du traitement 3 : des données publiées sous Licence Ouverte, réutilisées pour un intérêt légitime | Chez Mistral, d'après sa politique de confidentialité telle que `docs/service-ia.md` la cite : le temps de produire la réponse, puis 30 jours glissants pour contrôler les abus, sauf si la conservation nulle (ZDR, « zero data retention ») est activée. Sur le poste : pas de tri automatique, les fichiers s'effacent à la main | Le point d'accès européen de Mistral, `api.eu.mistral.ai` : le traitement a lieu dans l'Union européenne et l'AELE (Association européenne de libre-échange). Sur le poste, le dossier `resultats/`, hors de Git : la réponse du service pour chaque question mesurée, avec sa référence, et le fichier des appels, sans titre ni texte |
| 8 · Les propositions du service d'IA | Aucune directement : la table ne garde ni titre, ni texte, ni nom, ni la personne qui a décidé. Par la référence, chaque ligne renvoie à une question du traitement 3 | La référence de la question, le périmètre proposé, le modèle et la version de la consigne, la date de la proposition, le statut (« à valider », « validée » ou « refusée ») et la date de la décision | Faire valider ou refuser chaque proposition par une personne (`bloc2_service_ia.valider`) | Celle du traitement 3 | Tant que la question est en base, donc la durée du projet. Pas de tri automatique : une proposition part avec sa question (procédure 5) | Table `proposition_service_ia` |
| 9 · Le blocage des connexions | Les personnes qui essaient de se connecter, avec un compte ou non | Une empreinte SHA-256, calculée sur l'adresse IP de l'appelant et l'email essayé (ou le nom envoyé à une API) ; le nombre d'essais et l'heure du dernier. Jamais l'adresse, l'email ni le mot de passe eux-mêmes. Une empreinte reste une donnée personnelle : qui connaît l'adresse et l'email peut la recalculer | Empêcher qu'un programme essaie des mots de passe en série | Intérêt légitime : la sécurité de l'outil (article 6.1.f) | Un essai ne compte plus 15 minutes après ; son empreinte quitte la mémoire à l'essai de connexion suivant, de qui que ce soit, à une connexion réussie du même couple, ou au redémarrage du service. Sans nouvel essai, elle peut donc y rester plus de 15 minutes. 10 000 empreintes au plus | La mémoire du service, jamais la base ni le disque (`commun/blocage.py`) |

Un sous-traitant, pour le RGPD, traite des données pour le compte du
responsable du traitement, et sur ses instructions. Ce que Mistral reçoit,
où et combien de temps : `docs/service-ia.md`, section « Les données envoyées ».
Ce qui reste à vérifier est dans les limites connues, à la fin de ce document.

Les mesures de Prometheus ne contiennent aucune donnée personnelle : leurs
étiquettes sont un périmètre, une route et un code de réponse.

## Ce qui n'est pas collecté

Le RGPD demande de ne collecter que ce qui sert (la minimisation). Le modèle
propose un ministère à partir de ce que dit la question, pas de qui la pose :
l'auteur n'y sert à rien.

| Endroit | Ce qui est fait | Vérifié par |
|---|---|---|
| Le fichier CSV, `bloc1_donnees/collecte.py` | Sept colonnes gardées sur vingt et une (`COLONNES`) : ni le nom, ni le prénom, ni la civilité, ni la circonscription, ni le groupe politique du sénateur. Le fichier est lu en mémoire, jamais écrit sur le disque : les colonnes écartées disparaissent à la fin du script | `tests/test_collecte.py`, `test_nettoyer_garde_sept_colonnes_sans_le_nom_du_senateur` |
| La base du Sénat, `bloc1_donnees/requete_base_senat.sql` | Les colonnes de l'auteur et de son groupe politique ne sont pas lues | `tests/test_collecte_base_senat.py`, `test_la_requete_ne_lit_pas_l_auteur` |
| Le modèle, `bloc2_modele/preparer_texte.py` | La formule d'ouverture (« M. X attire l'attention de M. le ministre… ») est retirée avant l'entraînement et la prédiction | `tests/test_preparer_texte.py` |
| L'API de données, `bloc1_donnees/api_donnees.py` | Elle ne rend pas le texte, qui commence par le nom de l'auteur | `docs/executions/2026-12-08-owasp.md`, section API3 |
| Le service d'IA, `bloc2_service_ia/client_mistral.py` | Le message envoyé à Mistral n'a ni la formule d'ouverture ni le nom de l'auteur, quand ils sont reconnus ; ni la référence, ni la date, ni le ministère qui a répondu | `tests/test_service_ia.py`, `test_le_message_n_a_ni_la_formule_ni_l_auteur` |
| L'application, `bloc3_application/app.py` | Le texte saisi n'est pas gardé ; seul le titre va dans l'historique | `tests/test_application.py`, `test_poser_une_question_avec_son_texte` |
| Les journaux, `commun/journal.py` | Ils n'écrivent jamais l'email, le titre, le texte, un mot de passe ou un jeton. Une connexion refusée s'écrit sans l'email essayé | `tests/test_journaux.py` ; `docs/executions/2026-12-08-owasp.md`, section A09 ; `docs/executions/2026-12-09-blocage-des-connexions.md`, section 8 |
| Le blocage des connexions, `commun/blocage.py` | La mémoire du service garde une empreinte SHA-256 de l'adresse de l'appelant et de l'email essayé, pas l'adresse ni l'email ; une empreinte de plus de 15 minutes est effacée à l'essai de connexion suivant | `tests/test_blocage.py`, `test_la_memoire_ne_garde_ni_l_adresse_ni_l_identifiant` et `test_les_essais_de_plus_de_quinze_minutes_quittent_la_memoire` |

Le groupe politique est une opinion politique : une donnée sensible pour le
RGPD (article 9). Il n'est gardé nulle part : le fichier CSV et la copie de
la base du Sénat le contiennent, mais la collecte ne le range pas.

## Les procédures de tri

| N° | Quoi | Comment | Quand | Automatique ? |
|---:|---|---|---|---|
| 1 | Effacer l'historique de plus de 12 mois | `uv run --env-file .env python -m bloc3_application.tri_des_donnees` | Chaque mois, le 1er à 6 h | Oui, avec une ligne dans `crontab -e` (ci-dessous) |
| 2 | Effacer un compte, et son historique avec lui | `uv run --env-file .env python -m bloc3_application.tri_des_donnees --compte <email>` | À la demande de la personne, dans le mois ; ou à son départ | Non : l'administrateur la lance |
| 3 | Repérer les comptes qui ne servent plus | La requête SQL ci-dessous, puis la procédure 2 pour chaque compte sans question depuis 12 mois | Chaque année, en janvier | Non |
| 4 | Effacer la copie de la base du Sénat | La dernière étape de `uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat` : `DROP DATABASE senat_source`, puis le dossier temporaire et ses fichiers | À la fin de chaque mise à jour de la base du Sénat, même ratée | Oui, faite par la commande |
| 5 | Retirer une question du Sénat, et sa proposition du service d'IA si elle en a une | `DELETE FROM proposition_service_ia WHERE reference = '<référence>';` puis `DELETE FROM question WHERE reference = '<référence>';` | À la demande d'une personne citée, ou si le Sénat retire la question | Non |

### Procédure 1 : le tri du mois

Le script `bloc3_application/tri_des_donnees.py` efface les lignes de
`prediction` créées il y a plus de 12 mois :

```sql
DELETE FROM prediction WHERE cree_le < now() - make_interval(months => 12)
```

Pourquoi 12 mois : l'historique sert à retrouver une question posée
récemment. Au-delà d'un an, il ne sert plus. Le journal dit combien de lignes
sont parties.

La ligne à ajouter avec `crontab -e`, pour le lancer le 1er de chaque mois à 6 h :

```
0 6 1 * * cd /chemin/vers/parlia-simple && uv run --env-file .env python -m bloc3_application.tri_des_donnees
```

### Procédure 2 : effacer un compte

Le même script, avec `--compte` et l'email. La table `prediction` est reliée
à `utilisateur` par `ON DELETE CASCADE` : effacer le compte efface aussi son
historique. Le journal dit « Compte effacé », jamais l'email.

Si la personne demande plutôt ce que l'outil garde sur elle (le droit
d'accès), cette requête le montre :

```sql
SELECT u.email, p.titre, p.perimetre_propose, p.score, p.cree_le
FROM utilisateur AS u
LEFT JOIN prediction AS p ON p.utilisateur_id = u.id
WHERE u.email = '<email>';
```

### Procédure 3 : la revue des comptes

L'outil ne garde pas la date de dernière connexion. La date de la dernière
question en tient lieu :

```sql
SELECT u.email, max(p.cree_le)::date AS derniere_question
FROM utilisateur AS u
LEFT JOIN prediction AS p ON p.utilisateur_id = u.id
GROUP BY u.email
ORDER BY derniere_question NULLS FIRST;
```

Un compte sans question depuis 12 mois (ou jamais) est signalé à la
personne, puis effacé avec la procédure 2.

### Procédure 4 : la copie de la base du Sénat

La base `senat_source` sert une seule fois, à la collecte. Elle contient
l'auteur de chaque question et son groupe politique, que le projet ne lit
pas. Depuis le 9 décembre 2026, la commande qui met à jour la base du Sénat
l'efface elle-même, à la fin, même quand une étape a échoué
(`bloc1_donnees/mettre_a_jour_base_senat.py`, le bloc `finally`) :

1. `DROP DATABASE senat_source WITH (FORCE)`, par la connexion de
   `DATABASE_URL` ;
2. le dossier temporaire où l'archive et le dump ont été écrits s'efface à la
   sortie de la commande (`tempfile.TemporaryDirectory`) ; l'archive, elle,
   part dès que le dump en est sorti.

Le journal le dit (« Base senat_source effacée », « Fichiers téléchargés
effacés »). Deux tests le vérifient, sans base et sur une vraie base
(`tests/test_mettre_a_jour_base_senat.py`, `tests/test_base.py`), et
l'essai du 9 décembre le montre
(`docs/executions/2026-12-09-base-du-jour.md`).

Reste à faire à la main dans un cas : la copie restaurée pour les notebooks
(`docs/collecte-et-nettoyage.md`, étape 4). Après eux :

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DROP DATABASE senat_source"
```

```bash
rm questions.zip questions.sql
```

### Procédure 5 : retirer une question

D'abord la proposition du service d'IA, puis la question. La table
`proposition_service_ia` renvoie à `question` par une clé étrangère : tant
qu'une proposition existe, PostgreSQL refuse d'effacer sa question. Si la
question n'a pas de proposition, la première commande n'efface rien.

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DELETE FROM proposition_service_ia WHERE reference = '<référence>'"
```

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DELETE FROM question WHERE reference = '<référence>'"
```

Puis relancer l'entraînement, pour que le modèle ne la lise plus. Ces deux
commandes n'effacent rien chez Mistral, ni dans le dossier `resultats/` du
poste : voir les limites connues.

## Les essais

Le 8 décembre 2026, sur une base jetable (`docs/executions/2026-12-08-tri-rgpd.md`) :

- le tri du mois a effacé les deux questions datées de 13 et 25 mois, et gardé
  les deux du jour ;
- l'effacement d'un compte a retiré le compte ; relancé, il répond « Aucun
  compte à cet email » ;
- `DROP DATABASE senat_source` et `DELETE FROM question` ont fait ce qu'on attend ;
- pour une question qui a une proposition du service d'IA, PostgreSQL a refusé
  `DELETE FROM question` seul ; la proposition puis la question, les deux sont
  parties (`docs/executions/2026-12-08-corrections-bloc1.md`, section 4).

Les tests : `tests/test_tri_des_donnees.py` (sans base, 13 tests) et deux
tests sur une vraie base dans `tests/test_base.py`.

## Les limites connues

- Une question retirée avec la procédure 5 revient à la collecte suivante si
  le Sénat la publie encore : la collecte range tout ce que le fichier contient.
  Une liste de références à ne pas reprendre n'existe pas encore.
- Le journal d'accès d'uvicorn écrit l'adresse IP de l'appelant. Docker garde
  ce journal tant que le conteneur existe, sans limite de taille ni de durée :
  une option `logging` dans `docker-compose.yml` (par exemple `max-size`) la
  bornerait.
- La date de dernière connexion n'est pas gardée : la revue des comptes
  s'appuie sur la date de la dernière question.
- Le texte gardé dans la table `question` commence par le nom de l'auteur,
  tel que le Sénat l'a publié. Il n'est rendu par aucune API, et le modèle ne
  le lit pas.
- Quand la formule d’ouverture n’est pas reconnue (0,78 % des textes), le texte
  part chez Mistral entier, avec la formule, donc avec le ministre choisi au
  dépôt. Le nom de l'auteur, lui, est lu juste après la civilité (« M. »,
  « Mme ») : il est retiré même dans ce cas, sauf si le code ne le reconnaît
  pas. Les autres personnes citées dans un titre ou un texte partent toujours.
- Trois points sur Mistral ne sont pas prouvés dans ce dépôt, et restent à
  vérifier : le contrat qui fait de Mistral un sous-traitant (RGPD,
  article 28), que le dépôt ne cite pas ; le réglage « Data usage for improving our services » de la
  console, que l'installation demande de couper pour que les questions ne
  servent pas à entraîner les modèles de Mistral, sans capture qui le montre ;
  la conservation nulle (ZDR), qui se demande au support de Mistral, et dont
  le dépôt ne dit pas si elle est demandée.
- Les données du compte Mistral (clés, facturation, statistiques d'usage)
  peuvent être traitées ailleurs que dans l'Union européenne, d'après la page
  « Regional inference » citée dans `docs/service-ia.md`.
- Retirer une question (procédure 5) n'efface pas ce que Mistral garde pendant
  ses 30 jours, ni la ligne de cette question dans les réponses de la mesure
  (`resultats/mesure-<date>.jsonl`, sur le poste). Ce fichier s'efface à la main.
- Les propositions du service d'IA n'ont ni durée propre ni tri automatique :
  elles restent tant que leur question est en base.
- Le 8 décembre 2026, ce dépôt ne garde que des essais du service contre une
  API simulée (`docs/executions/2026-12-08-service-ia.md`) : la mesure réelle
  reste à y ajouter.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné, comme le décrit le gabarit de documentation accessible du projet. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
