# Les données personnelles de ParlIA

Cette page est le registre des traitements de données personnelles de
ParlIA. Elle donne aussi les procédures de tri qui le font respecter. Elle
suit le Règlement général sur la protection des données (RGPD).

Les tables citées sont dans `bloc1_donnees/schema.sql` et
`bloc3_application/schema_application.sql`. Les essais sont dans
`docs/executions/2026-12-08-tri-rgpd.md`. Pour le retrait d'une question qui
a une proposition, l'essai est dans
`docs/executions/2026-12-08-corrections-bloc1.md`.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Donnée personnelle | Une information sur une personne qu'on peut reconnaître : un email, un nom, une adresse IP |
| Adresse IP | Le numéro qui désigne un ordinateur sur le réseau |
| Traitement | Ce qu'on fait d'une donnée : la collecter, la ranger, la lire, l'effacer |
| Base légale | La raison que le RGPD reconnaît pour traiter une donnée |
| Minimisation | La règle du RGPD qui demande de ne collecter que ce qui sert |
| Sous-traitant | Une entreprise qui traite des données pour le compte du responsable du traitement, et sur ses instructions |
| Empreinte | Le résultat d'un calcul à sens unique (bcrypt, SHA-256). On ne peut pas retrouver la donnée de départ à partir d'elle |
| Jeton | Une preuve signée qu'une personne s'est connectée, valable un temps limité |
| Cookie | Une petite donnée que le navigateur garde et renvoie au site à chaque page |
| Journal | Les messages qu'un service écrit pendant qu'il tourne |
| Conteneur | Un programme lancé par Docker dans un espace isolé |
| Licence Ouverte | La licence sous laquelle le Sénat publie ses données, qui permet de les réutiliser |
| Procédure de tri | Une opération qui efface les données dont on n'a plus besoin |

## Le registre des traitements

Une ligne par traitement. Le service d'IA en a quatre. Le principal est le
7 bis : répondre à une question, sur la page « Interroger les réponses ». Le
7 ter prépare sa recherche. Le 7 et le 8 portent sur les propositions de
périmètre, faites par des commandes à part.

| Traitement | Personnes concernées | Données | Pourquoi | Base légale | Combien de temps | Où |
|---|---|---|---|---|---|---|
| 1 · Les comptes de l'application | Les collaborateurs des sénateurs qui utilisent l'outil. Chacun crée son compte sur la page « Créer un compte », ou un administrateur le crée pour lui | L'email ; l'empreinte bcrypt du mot de passe, jamais le mot de passe ; le rôle (`utilisateur` ou `administrateur`) | Réserver l'outil aux personnes autorisées, et la gestion des comptes aux administrateurs | Intérêt légitime du responsable de l'outil (article 6.1.f) ; si le Sénat exploitait l'outil, sa mission d'intérêt public (article 6.1.e) | Tant que la personne utilise l'outil ; effacé à sa demande ou à son départ (procédures 2 et 3) | Table `utilisateur` ; le cookie `session` du navigateur, qui porte l'email dans un jeton signé, 30 minutes. Les administrateurs voient l'email et le rôle de chaque compte sur la page « Administration » |
| 2 · L'historique des questions posées | Les mêmes ; et une personne que le titre citerait | Le titre saisi, le premier périmètre proposé, son score, le ministère que la personne retient, la date, le compte | Montrer à la personne ses dix dernières questions ; compter, sans nom, combien de fois la personne retient le premier ministère proposé | La même | 12 mois, puis effacé au passage du vendredi (procédure 1) ; avec le compte, s'il est effacé avant | Table `prediction`. Le texte de la question n'est jamais gardé : il sert à la proposition, puis il est oublié (`bloc3_application/app.py`, `poser_une_question`) |
| 3 · Les questions du Sénat | Les sénateurs, nommés au début du texte ; les personnes que le titre ou le texte citent (un maire, une entreprise) | La référence, le titre, le texte, la nature, la date, les ministères, l'adresse de la page ; le texte et la date de la réponse du ministre (table `reponse`) | Apprendre au modèle à proposer un ministère ; servir les questions par l'API de données (une interface que d'autres programmes appellent) | Données publiées par le Sénat sous Licence Ouverte, réutilisées pour un intérêt légitime | Durée du projet. Une question retirée à la demande : procédure 5 | Table `question`. L'API de données rend ces données à qui présente un jeton ; le texte, avec le nom de l'auteur, ne vient qu'avec une question demandée seule |
| 4 · La copie de la base complète du Sénat | Les sénateurs | Toute la base publiée, dont le nom, le prénom, la circonscription et le groupe politique de l'auteur | Lire le texte et les questions depuis 2017 (la troisième source) | La même | Le temps de la collecte, quelques minutes, puis effacée par la commande elle-même (procédure 4) | La base `senat_source`, et les fichiers `questions.zip` et `questions.sql`, dans un dossier temporaire du poste. À chaque passage de la chaîne du modèle (le lundi, surtout), la même copie est faite sur une machine de GitHub, dont je ne choisis pas la région, et effacée à la fin |
| 5 · Les journaux des services | Les personnes qui appellent l'application ou les API | L'adresse IP et le port de l'appelant, la page demandée, le code de réponse (journal d'accès d'uvicorn). Une ligne par connexion refusée et par blocage, sans l'email, le nom ni le mot de passe essayés, et sans l'adresse de l'appelant | Comprendre une panne | Intérêt légitime | Tant que le conteneur existe (voir les limites) | La sortie de `docker compose logs` |
| 6 · Le modèle gardé par la chaîne GitHub | Les personnes citées dans les titres et les textes | Le vocabulaire du modèle : les mots et paires de mots vus au moins deux fois | Garder le modèle et ses scores pour les comparer | La même | 30 jours, puis GitHub l'efface (`retention-days: 30`, `.github/workflows/modele.yml`) | Les artefacts de la chaîne du modèle, c'est-à-dire les fichiers qu'elle garde après chaque passage. Le dépôt est public : toute personne qui a un compte GitHub peut les télécharger |
| 7 · L'envoi d'une question écrite au service d'IA du marché, pour un périmètre (Mistral, sous-traitant ; son contrat reste à vérifier, voir les limites connues) | Les personnes que le titre ou le texte citent (un maire, une entreprise). Le sénateur auteur, quand son nom n'est pas reconnu. Le ministre choisi au dépôt, quand la formule d'ouverture n'est pas reconnue (0,78 % des textes) | Le titre et le texte d'une question écrite, sans la formule d'ouverture ni le nom de l'auteur quand ils sont reconnus ; avec eux, la consigne et la liste des 24 périmètres. Jamais la référence, la date ni le ministère qui a répondu | Faire proposer un périmètre pour une question écrite sans réponse. Mesurer le service sur 96 questions au plus (4 par périmètre) dont la réponse est connue. Rien ne part tout seul : seulement quand une personne lance `bloc2_service_ia.etiqueter` ou `bloc2_service_ia.mesurer`. Au 23 décembre 2026, `mesurer` a tourné une fois contre le vrai service, le 10 décembre, sur 24 questions ; `etiqueter` n'a tourné que contre un faux service | Celle du traitement 3 : des données publiées sous Licence Ouverte, réutilisées pour un intérêt légitime | Chez Mistral, d'après sa politique de confidentialité telle que `docs/service-ia.md` la cite : le temps de produire la réponse, puis 30 jours glissants pour contrôler les abus, sauf si la conservation nulle (ZDR, « zero data retention ») est activée. Sur le poste : pas de tri automatique, les fichiers s'effacent à la main | Le point d'accès européen de Mistral, `api.eu.mistral.ai` : le traitement a lieu dans l'Union européenne et l'AELE (Association européenne de libre-échange). Sur le poste, le dossier `resultats/`, hors de Git : la réponse du service pour chaque question mesurée, avec sa référence, et le fichier des appels, sans titre ni texte |
| 7 bis · Répondre à une question à partir des réponses publiées (Mistral, sous-traitant, comme au traitement 7) | La personne qui tape la question, si elle y écrit quelque chose sur elle ; les personnes que les questions ou les réponses citent. Le sénateur auteur, quand son nom n'est pas reconnu | La question tapée, seule pour calculer son vecteur, puis avec les extraits ; pour cinq questions écrites au plus : la référence, la date, le titre, le début du texte sans la formule d'ouverture ni le nom de l'auteur quand ils sont reconnus, et le début de la réponse du ministre ; la consigne | Répondre à une question à partir des réponses déjà publiées par les ministres, en citant les sources. Rien ne part tout seul : seulement quand une personne connectée envoie sa question sur la page « Interroger les réponses » de l'application, ou lance `bloc2_service_ia.repondre`, et les extraits jamais quand aucune question n'est assez proche ; la question tapée part avant, seule, pour calculer son vecteur. Rien ne part si la page refuse la question (longueur, limite par heure) ou si la base n'a aucun vecteur | Celle du traitement 3 pour les questions et les réponses publiées ; l'intérêt légitime pour la question tapée | Chez Mistral, comme au traitement 7. Côté ParlIA, ni la question ni la réponse : elles s'affichent, puis sont oubliées, sans historique. Pour la limite de 20 questions par heure, la mémoire du service garde le numéro du compte et l'heure de chaque question, jamais la base ni le disque (`commun/limite_de_questions.py`). Une heure plus tard, ils ne comptent plus : ils s'effacent à la question suivante de bonne longueur, de qui que ce soit, ou au redémarrage. Le fichier des appels garde la date, la commande, l'adresse du service, le modèle, le nom de la consigne, le statut, la durée, les jetons, le coût et l'identifiant de la réponse chez Mistral : ni la question, ni la réponse, ni le compte. Le journal note la référence des sources trouvées, sans le compte. Rapprochée par l'heure du journal d'accès (traitement 5), elle peut relier un sujet à une adresse IP | Le point d'accès européen de Mistral, `api.eu.mistral.ai`, dans l'Union européenne et l'AELE |
| 7 ter · Le calcul du vecteur de chaque question répondue (Mistral, sous-traitant, comme au traitement 7) | Les personnes que le titre ou le texte citent. Le sénateur auteur, quand son nom n'est pas reconnu | Le titre et le début du texte de chaque question qui a une réponse, coupés à 1 500 caractères, sans la formule d'ouverture ni le nom de l'auteur quand ils sont reconnus. Jamais la référence, la date ni la réponse | Chercher les questions proches par le sens, pour la page « Interroger les réponses » et pour `bloc2_service_ia.repondre`. L'envoi part chaque vendredi, à la fin de la collecte (`planification/collecte.sh`), ou quand une personne lance `bloc2_service_ia.calculer_les_embeddings` | Celle du traitement 3 | Chez Mistral, comme au traitement 7. Côté ParlIA, le vecteur reste dans la table `embedding_question` tant que la question est en base (procédure 5) | Le point d'accès européen de Mistral, `api.eu.mistral.ai`, dans l'Union européenne et l'AELE ; la table `embedding_question` |
| 8 · Les propositions du service d'IA | Aucune directement : la table ne garde ni titre, ni texte, ni nom, ni la personne qui a décidé. Par la référence, chaque ligne renvoie à une question du traitement 3 | La référence de la question, le périmètre proposé, le modèle et la version de la consigne, la date de la proposition, le statut (« à valider », « validée » ou « refusée ») et la date de la décision | Faire valider ou refuser chaque proposition par une personne (`bloc2_service_ia.valider`) | Celle du traitement 3 | Tant que la question est en base, donc la durée du projet. Pas de tri automatique : une proposition part avec sa question (procédure 5) | Table `proposition_service_ia` |
| 9 · Le blocage des connexions | Les personnes qui essaient de se connecter, avec un compte ou non, et celles qui envoient le formulaire « Créer un compte » | Une empreinte SHA-256, calculée sur l'adresse IP de l'appelant et l'email essayé (ou le nom envoyé à une API, ou le mot fixe `inscription` pour la page « Créer un compte » : là, qui connaît l'adresse IP seule peut recalculer l'empreinte) ; le nombre d'essais et l'heure du dernier. Jamais l'adresse, l'email ni le mot de passe eux-mêmes. Une empreinte reste une donnée personnelle : qui connaît l'adresse et l'email peut la recalculer | Empêcher qu'un programme essaie des mots de passe en série ; freiner la création de comptes en masse et le test d'adresses sur la page « Créer un compte » | Intérêt légitime : la sécurité de l'outil (article 6.1.f) | Un essai ne compte plus 15 minutes après. Son empreinte quitte la mémoire à l'essai suivant, connexion ou inscription, de qui que ce soit, à une connexion réussie du même couple, ou au redémarrage du service. Sans nouvel essai, elle peut donc y rester plus de 15 minutes. 10 000 empreintes au plus | La mémoire du service, jamais la base ni le disque (`commun/blocage.py`) |

**Mistral, sous-traitant.** Ce que Mistral reçoit, où et combien de temps :
`docs/service-ia.md`, section « Les données envoyées ». Ce qui reste à
vérifier est dans les limites connues, à la fin de cette page.

**L'information de la personne qui crée son compte.** Sous le formulaire
« Créer un compte », une phrase lui dit ce que l'application garde : son
email, une empreinte de son mot de passe (jamais le mot de passe lui-même),
le titre des questions qu'elle pose et le ministère qu'elle retient, environ
12 mois. Elle dit aussi
qu'un administrateur peut supprimer son compte, et son historique avec lui
(`bloc3_application/templates/inscription.html`). Ce sont les traitements 1
et 2 de ce registre.

**L'information de la personne qui interroge les réponses.** Sous le champ de
la page « Interroger les réponses », une phrase lui dit que sa question est
envoyée à Mistral AI, qui la traite dans l'Union européenne et l'AELE, et lui
demande de n'y écrire aucune donnée personnelle
(`bloc3_application/templates/reponses.html`). C'est le traitement 7 bis.

**Les mesures de Prometheus.** Elles ne contiennent aucune donnée
personnelle. Leurs étiquettes sont un périmètre, une route et un code de
réponse.

## Ce qui n'est pas collecté

**La règle.** Le RGPD demande de ne collecter que ce qui sert. Le modèle
propose un ministère à partir de ce que dit la question, pas de qui la pose.
L'auteur n'y sert donc à rien.

| Endroit | Ce qui est fait | Vérifié par |
|---|---|---|
| Le fichier CSV, `bloc1_donnees/collecte.py` | Huit colonnes lues sur vingt et une (`COLONNES`), dont sept rangées en base : ni le nom, ni le prénom, ni la civilité, ni la circonscription, ni le groupe politique du sénateur. Le fichier est lu en mémoire, jamais écrit sur le disque : les colonnes écartées disparaissent à la fin du script | `tests/test_collecte.py`, `test_nettoyer_garde_sept_colonnes_sans_le_nom_du_senateur` |
| La base du Sénat, `bloc1_donnees/requete_base_senat.sql` | Les colonnes de l'auteur et de son groupe politique ne sont pas lues | `tests/test_collecte_base_senat.py`, `test_la_requete_ne_lit_pas_l_auteur` |
| Le modèle, `bloc2_modele/preparer_texte.py` | La formule d'ouverture (« M. X attire l'attention de M. le ministre… ») est retirée avant l'entraînement et la prédiction | `tests/test_preparer_texte.py` |
| L'API de données, `bloc1_donnees/api_donnees.py` | La liste ne lit pas la colonne `texte`. Une question demandée seule rend son texte tel que le Sénat le publie, donc avec le nom de l'auteur : voir les limites connues. Les deux requêtes ne lisent que les tables `question` et `ministere` (`docs/requetes-sql.md`) | `tests/test_api_donnees.py`, `test_seule_la_requete_d_une_question_lit_le_texte` ; `docs/executions/2026-12-10-texte-par-l-api.md` |
| Le service d'IA, `bloc2_service_ia/client_mistral.py` | Le texte d'une question écrite part chez Mistral sans la formule d'ouverture ni le nom de l'auteur, quand ils sont reconnus. Pour proposer un périmètre ou calculer un vecteur, la référence et la date ne partent jamais. Pour répondre à une question, elles partent avec chaque source, parce que la réponse doit la citer et la dater (traitement 7 bis) | `tests/test_service_ia.py`, `test_le_message_n_a_ni_la_formule_ni_l_auteur` |
| L'application, `bloc3_application/app.py` | Le texte saisi n'est pas gardé ; seul le titre va dans l'historique | `tests/test_application.py`, `test_poser_une_question_avec_son_texte` |
| La page « Interroger les réponses », `bloc3_application/app.py` | Ni la question ni la réponse ne sont gardées, ni en base ni dans le journal | `tests/test_reponses.py`, `test_le_journal_n_ecrit_ni_la_question_ni_la_reponse` |
| Les journaux, `commun/journal.py` | Ils n'écrivent jamais l'email, le titre, le texte, un mot de passe ou un jeton. Une connexion refusée s'écrit sans l'email essayé | `tests/test_journaux.py` ; `docs/executions/2026-12-08-owasp.md`, section A09 ; `docs/executions/2026-12-09-blocage-des-connexions.md`, section 8 |
| Le blocage des connexions, `commun/blocage.py` | La mémoire du service garde une empreinte SHA-256 de l'adresse de l'appelant et de l'email essayé, pas l'adresse ni l'email. Une empreinte de plus de 15 minutes est effacée à l'essai de connexion suivant | `tests/test_blocage.py`, `test_la_memoire_ne_garde_ni_l_adresse_ni_l_identifiant` et `test_les_essais_de_plus_de_quinze_minutes_quittent_la_memoire` |

**Le groupe politique.** C'est une opinion politique, donc une donnée
sensible pour le RGPD (article 9). Il n'est gardé nulle part. Le fichier CSV
et la copie de la base du Sénat le contiennent, mais la collecte ne le range
pas.

## Les procédures de tri

| N° | Quoi | Comment | Quand | Automatique ? |
|---:|---|---|---|---|
| 1 | Effacer l'historique de plus de 12 mois | `uv run --env-file .env python -m bloc3_application.tri_des_donnees` | Chaque vendredi, à la fin de la collecte | Oui, dans `planification/collecte.sh` |
| 2 | Effacer un compte, et son historique avec lui | `uv run --env-file .env python -m bloc3_application.tri_des_donnees --compte <email>`, ou le bouton « Supprimer » de la page « Administration » | À la demande de la personne, dans le mois ; ou à son départ | Non : l'administrateur la lance |
| 3 | Repérer les comptes qui ne servent plus | La requête SQL ci-dessous, puis la procédure 2 pour chaque compte sans question depuis 12 mois | Chaque année, en janvier | Non |
| 4 | Effacer la copie de la base du Sénat | La dernière étape de `uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat` : `DROP DATABASE senat_source`, puis le dossier temporaire et ses fichiers | À la fin de chaque mise à jour de la base du Sénat, même ratée | Oui, faite par la commande |
| 5 | Retirer une question du Sénat, et sa proposition du service d'IA si elle en a une | `DELETE FROM proposition_service_ia WHERE reference = '<référence>';`, `DELETE FROM reponse WHERE reference = '<référence>';`, `DELETE FROM embedding_question WHERE reference = '<référence>';` puis `DELETE FROM question WHERE reference = '<référence>';` | À la demande d'une personne citée, ou si le Sénat retire la question | Non |

### Procédure 1 : le tri de l'historique

**Ce qu'elle fait.** Le script `bloc3_application/tri_des_donnees.py` efface
les lignes de `prediction` créées il y a plus de 12 mois :

```sql
DELETE FROM prediction WHERE cree_le < now() - make_interval(months => 12)
```

Le journal dit combien de lignes sont parties.

**Pourquoi 12 mois.** L'historique sert à retrouver une question posée
récemment. Au-delà d'un an, il ne sert plus.

**Quand elle se lance.** Chaque vendredi, à la fin de la collecte automatique
(`planification/collecte.sh`, README, partie 4). Une ligne part donc au plus
tard une semaine après ses 12 mois, si la collecte réussit. Sinon, elle part
au passage suivant.

### Procédure 2 : effacer un compte

**Ce qu'elle fait.** Le même script, avec `--compte` et l'email. La table
`prediction` est reliée à `utilisateur` par `ON DELETE CASCADE` : effacer le
compte efface aussi son historique. Le journal dit « Compte effacé », jamais
l'email.

Un administrateur peut aussi le faire sur la page « Administration », avec le
bouton « Supprimer » du compte. L'historique part de la même façon. Le
journal dit alors le numéro du compte supprimé, jamais son email.

**Le droit d'accès.** Si la personne demande plutôt ce que l'outil garde sur
elle, cette requête le montre :

```sql
SELECT u.email, p.titre, p.perimetre_propose, p.score, p.perimetre_choisi, p.cree_le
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

Un compte sans question depuis 12 mois, ou qui n'en a jamais posé, est
signalé à la personne. Puis il est effacé avec la procédure 2.

### Procédure 4 : la copie de la base du Sénat

**Pourquoi l'effacer.** La base `senat_source` sert une seule fois, à la
collecte. Elle contient l'auteur de chaque question et son groupe politique,
que le projet ne lit pas.

**Ce qui est fait.** Depuis le 9 décembre 2026, la commande qui met à jour la
base du Sénat l'efface elle-même, à la fin, même quand une étape a échoué
(`bloc1_donnees/mettre_a_jour_base_senat.py`, le bloc `finally`) :

1. `DROP DATABASE senat_source WITH (FORCE)`, par la connexion de
   `DATABASE_URL` ;
2. le dossier temporaire où l'archive et le dump ont été écrits s'efface à la
   sortie de la commande (`tempfile.TemporaryDirectory`). L'archive, elle,
   part dès que le dump en est sorti.

**Comment on le sait.** Le journal le dit (« Base senat_source effacée »,
« Fichiers téléchargés effacés »). Deux tests le vérifient, l'un sans base,
l'autre sur une vraie base (`tests/test_mettre_a_jour_base_senat.py`,
`tests/test_base.py`). L'essai du 9 décembre le montre
(`docs/executions/2026-12-09-base-du-jour.md`).

**Ce qui reste à faire à la main.** Un seul cas : la copie restaurée pour les
notebooks (`docs/collecte-et-nettoyage.md`, étape 4). Après eux :

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DROP DATABASE senat_source"
```

```bash
rm questions.zip questions.sql
```

### Procédure 5 : retirer une question

**L'ordre.** D'abord la proposition du service d'IA, la réponse du ministre et
le vecteur, puis la question. Les tables `proposition_service_ia`, `reponse`
et `embedding_question` renvoient à `question` par une clé étrangère. Tant
qu'une de leurs lignes existe, PostgreSQL refuse d'effacer sa question. Si la
question n'a pas de ligne dans l'une d'elles, la commande de cette table
n'efface rien.

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DELETE FROM proposition_service_ia WHERE reference = '<référence>'"
```

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DELETE FROM reponse WHERE reference = '<référence>'"
```

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DELETE FROM embedding_question WHERE reference = '<référence>'"
```

```bash
docker compose exec -T db psql -U parlia -d parlia -c "DELETE FROM question WHERE reference = '<référence>'"
```

**Ensuite.** On relance l'entraînement, pour que le modèle ne la lise plus.
Ces commandes n'effacent rien chez Mistral, ni dans le dossier
`resultats/` du poste : voir les limites connues.

## Les essais

Le 8 décembre 2026, sur une base jetable
(`docs/executions/2026-12-08-tri-rgpd.md`) :

- le tri de l'historique a effacé les deux questions datées de 13 et 25 mois, et
  gardé les deux du jour ;
- l'effacement d'un compte a retiré le compte. Relancé, il répond « Aucun
  compte à cet email » ;
- `DROP DATABASE senat_source` et `DELETE FROM question` ont fait ce qu'on
  attend ;
- pour une question qui a une proposition du service d'IA, PostgreSQL a
  refusé `DELETE FROM question` seul. La proposition puis la question : les
  deux sont parties (`docs/executions/2026-12-08-corrections-bloc1.md`,
  section 4).

Les tests : `tests/test_tri_des_donnees.py` (sans base, 13 tests) et deux
tests sur une vraie base dans `tests/test_base.py`.

## Les limites connues

**Une question retirée peut revenir.** Avec la procédure 5, elle revient à la
collecte suivante, donc au plus tard le vendredi, si le Sénat la publie
encore : la collecte range tout ce que les sources contiennent. Une liste de références à ne pas reprendre
n'existe pas encore.

**Le journal d'accès garde l'adresse IP.** Le journal d'accès d'uvicorn écrit
l'adresse IP de l'appelant. Docker garde ce journal tant que le conteneur
existe, sans limite de taille ni de durée. Une option `logging` dans
`docker-compose.yml` (par exemple `max-size`) la bornerait.

**L'email n'est pas vérifié à l'inscription.** L'application n'envoie aucun
email. Elle ne vérifie donc pas que la personne qui crée un compte possède
l'adresse qu'elle tape. Quelqu'un peut créer un compte avec l'adresse d'un
autre. Un administrateur peut supprimer ce compte (procédure 2).

**L'information donnée à l'inscription est courte.** La phrase sous le
formulaire dit ce qui est gardé, pas tout ce que demande l'article 13 du
RGPD : le nom du responsable, la base légale, la durée de garde du compte,
les droits de la personne et le moyen de les exercer. Une page « Données
personnelles », reliée au formulaire, serait à écrire avant une mise en
ligne.

**La date de dernière connexion n'est pas gardée.** La revue des comptes
s'appuie sur la date de la dernière question.

**Le texte en base commence par le nom de l'auteur.** Il est gardé dans la
table `question` tel que le Sénat l'a publié, et l'API de données le rend tel
quel avec une question demandée seule. C'est une donnée publique, celle d'un
élu dans sa fonction, publiée sous Licence Ouverte. Le modèle, lui, ne lit
pas la formule d'ouverture qui contient ce nom. Le texte peut aussi citer
d'autres personnes (un maire, une entreprise) : l'API les rend comme le Sénat
les publie, sous la même licence.

**Ce qui part chez Mistral quand la formule n'est pas reconnue.** Cela arrive
pour 0,78 % des textes. Le texte part alors avec la formule, donc
avec le ministre choisi au dépôt. Le nom de l'auteur, lui, est lu juste après
la civilité (« M. », « Mme »). Il est retiré même dans ce cas, sauf si le
code ne le reconnaît pas. Les autres personnes citées dans un titre ou un
texte partent toujours.

**Trois points sur Mistral ne sont pas prouvés dans ce dépôt.** Le premier
l'est ailleurs, les deux autres restent à vérifier.

- Le réglage « Data usage for improving our services » de la console.
  L'installation demande de le couper, pour que les questions ne servent pas
  à entraîner les modèles de Mistral. Il est coupé sur mon compte : la capture
  est hors de ce dépôt, dans mon rapport de l'épreuve E2 (figure 1, la page
  « Confidentialité » de la console).
- Le contrat qui fait de Mistral un sous-traitant (RGPD, article 28). Le
  dépôt ne le cite pas.
- La conservation nulle (ZDR), qui se demande au support de Mistral. Le
  dépôt ne dit pas si elle est demandée.

**Les données du compte Mistral.** Les clés, la facturation et les
statistiques d'usage peuvent être traitées ailleurs que dans l'Union
européenne, d'après la page « Regional inference » citée dans
`docs/service-ia.md`.

**Retirer une question n'efface pas tout.** La procédure 5 n'efface pas ce
que Mistral garde pendant ses 30 jours. Elle n'efface pas non plus la ligne
de cette question dans les réponses de la mesure
(`resultats/mesure-<date>.jsonl`, sur le poste). Ce fichier s'efface à la
main.

**Les propositions du service d'IA n'ont ni durée propre ni tri
automatique.** Elles restent tant que leur question est en base.

**La mesure réelle des périmètres est petite.** `mesurer` a tourné une fois
contre le vrai service, le 10 décembre 2026, sur 24 questions, une par
périmètre. `etiqueter` n'a tourné que contre un faux service
(`docs/executions/2026-12-08-service-ia.md`). La réponse à une question, elle,
a été essayée avec le vrai service : par la commande les 10 et
11 décembre (`docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md`),
et depuis la page le 23 décembre
(`docs/executions/2026-12-23-page-des-reponses.md`, partie 11).

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
