# Les flux de données de ParlIA

Cette page suit le chemin des données, de bout en bout. Elles partent des
trois sources du Sénat. Elles arrivent à l'application et au tableau de bord
Grafana.

Chaque flèche du diagramme est un flux. Elle dit quelle donnée passe, et par
quel moyen.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| Flux | Un passage de données d'un programme à un autre |
| API (Application Programming Interface) | Une interface que d'autres programmes appellent |
| JSON | Un format de texte pour décrire des objets |
| CSV | Un format de texte pour un tableau, une ligne par rangée |
| SQL | Le langage des requêtes à la base de données |
| HTML | Le langage des pages web |
| Dump | Une copie complète d'une base de données, dans un fichier |
| Conteneur | Un programme lancé à part par Docker, avec ses propres fichiers |
| Jeton | Une preuve signée qu'un programme s'est identifié (`docs/api.md`) |
| Empreinte bcrypt | Le résultat d'un calcul à sens unique sur le mot de passe. On ne peut pas retrouver le mot de passe à partir d'elle |
| Périmètre | Le domaine d'un ministère, par exemple « Culture ». Le modèle propose des périmètres |
| Prometheus | L'outil de surveillance qui lit les mesures des services |
| Grafana | L'outil qui affiche ces mesures en graphiques |
| PromQL | Le langage de requête de Prometheus |

## Le diagramme

Ce diagramme suit une question, de sa source à l'écran. Du service d'IA du
marché, il montre ce que fait la page « Interroger les réponses ». Il ne montre
pas un autre échange avec Mistral : le calcul des vecteurs, à la fin de la
collecte du vendredi. Il est décrit dans `docs/service-ia.md` et au
traitement 8 de `docs/rgpd.md`.

```mermaid
flowchart TB
    subgraph sources["Les trois sources, publiques"]
        datagouv["API de data.gouv.fr"]
        csv["Fichier CSV du Sénat<br>un an de questions"]
        dump["Base complète du Sénat<br>dump PostgreSQL, depuis 2017"]
    end

    subgraph bloc1["Bloc 1 · Les données"]
        collecte["collecte.py"]
        collecte_senat["mettre_a_jour_base_senat.py<br>collecte_base_senat.py"]
        base[("PostgreSQL<br>ministere, question,<br>reponse, embedding_question")]
        api_donnees["API de données"]
    end

    subgraph bloc2["Bloc 2 · Le modèle"]
        entrainer["entrainer.py"]
        fichier_modele["modele.joblib<br>scores.json<br>comparaison.json"]
        api_modele["API du modèle"]
        prototype["Prototype Streamlit"]
    end

    subgraph bloc3["Bloc 3 · L'application et la surveillance"]
        appli["Application web"]
        comptes[("PostgreSQL<br>utilisateur, prediction")]
        prometheus["Prometheus"]
        grafana["Grafana"]
    end

    personne["Collaborateur du sénateur<br>navigateur"]
    client["Programme client"]
    mistral["Service d'IA de Mistral<br>point d'accès européen"]

    datagouv -->|"1 · adresse du fichier, JSON"| collecte
    datagouv -->|"1 · adresse de la base, JSON"| collecte_senat
    csv -->|"2 · questions, CSV"| collecte
    dump -->|"3 · titre, texte, ministères, SQL"| collecte_senat
    collecte -->|"4 · questions nettoyées, SQL"| base
    collecte_senat -->|"4 · questions nettoyées, SQL"| base
    base -->|"5 · titre, texte, périmètre, SQL"| entrainer
    entrainer -->|"6 · modèle et scores, fichiers"| fichier_modele
    fichier_modele -->|"7 · modèle, lu au démarrage"| api_modele
    base -->|"8 · questions, SQL"| api_donnees
    api_donnees -->|"9 · questions, JSON + jeton"| client
    personne -->|"10 · email, mot de passe, titre, texte, ministère retenu, HTML"| appli
    appli -->|"11 · compte, historique, SQL"| comptes
    appli -->|"12 · titre et texte, JSON + jeton"| api_modele
    api_modele -->|"12 · trois périmètres et leurs mots, JSON"| appli
    appli -->|"13 · page de résultat, HTML"| personne
    prototype -->|"14 · titre et texte, JSON + jeton"| api_modele
    api_donnees -->|"15 · mesures, /metrics"| prometheus
    api_modele -->|"15 · mesures, /metrics"| prometheus
    appli -->|"15 · mesures, /metrics"| prometheus
    prometheus -->|"16 · séries et alertes, PromQL"| grafana
    base -->|"17 · vecteurs, questions et réponses, SQL"| appli
    appli -->|"18 · question tapée et extraits, JSON + clé"| mistral
    mistral -->|"18 · vecteur, puis réponse, JSON"| appli
```

Le diagramme se lit de haut en bas. Les cylindres sont des tables de la base.
Les rectangles sont des programmes. Les numéros des flèches renvoient à la
liste qui suit.

Les deux cylindres sont la même base PostgreSQL. D'un côté, les tables des
questions. De l'autre, celles de l'application.

## Le même diagramme, en texte

1. **data.gouv.fr vers la collecte.** `collecte.py` et
   `mettre_a_jour_base_senat.py` demandent à l'API de data.gouv.fr la liste
   des fichiers du jeu de données des questions du Sénat. Ils y trouvent
   l'adresse du fichier CSV et celle de la base complète. Format : JSON.
2. **Le fichier CSV vers la collecte.** Chaque semaine, `collecte.py`
   télécharge le fichier des questions de l'année écoulée, en mémoire.
   Format : CSV en Windows-1252, séparé par des points-virgules. Le fichier
   contient le nom de l'auteur. La collecte ne le garde pas.
3. **La base complète du Sénat vers la collecte.** Chaque vendredi, et
   avant une démonstration, `mettre_a_jour_base_senat.py` télécharge le dump
   (`questions.zip`, 285 Mo) dans un dossier temporaire. Il le restaure dans
   une base à part, `senat_source`, par `psql` dans le conteneur `db`.
   `collecte_base_senat.py` y lit les questions écrites depuis 2017, avec leur
   texte. Il les lit par lots de 5 000, sans les colonnes de l'auteur
   (`requete_base_senat.sql`). Le nettoyage écarte ensuite les questions de
   rappel. Puis la copie et les
   fichiers sont effacés, parce qu'ils contiennent le nom et le groupe
   politique des sénateurs. Format : un dump SQL de PostgreSQL, dans une
   archive zip.
4. **La collecte vers la base.** Les deux scripts nettoient les questions
   avec les mêmes règles. Puis ils les rangent dans les tables `ministere` et
   `question`. Une question déjà là est mise à jour, jamais copiée deux fois.
   Chaque nom de ministère reçoit son périmètre, lu dans `perimetres.csv`.
5. **La base vers l'entraînement.** `entrainer.py` lit le titre, le texte et
   le périmètre des questions écrites qui ont reçu une réponse. Le texte perd
   sa formule d'ouverture (`preparer_texte.py`).
6. **L'entraînement vers les fichiers du modèle.** Le modèle est écrit dans
   `modele/modele.joblib`, ses scores dans `modele/scores.json`. La chaîne du
   modèle, sur GitHub, refait les étapes 1 à 6. Elle garde ces deux
   fichiers 30 jours (`docs/chaine-du-modele.md`).
7. **Les fichiers vers l'API du modèle.** L'API charge le modèle une fois, au
   démarrage. Le dossier lui est prêté en lecture seule. Chaque vendredi,
   `comparer_aux_reponses.py` lit aussi ce modèle et la base, pour comparer ses
   propositions aux réponses arrivées depuis. Il n'écrit que des nombres, dans
   le journal et dans `modele/comparaison.json`, que l'API publie.
8. **La base vers l'API de données.** L'API lit les questions avec des
   requêtes SQL écrites à la main (`docs/requetes-sql.md`).
9. **L'API de données vers un programme client.** Le client présente un
   jeton, puis reçoit les questions en JSON (`docs/api.md`). Le texte ne
   vient qu'avec une question demandée seule.
10. **La personne vers l'application.** Dans son navigateur, le collaborateur
    crée son compte, une seule fois, sur la page « Créer un compte » : son
    email et son mot de passe, tapé deux fois. Puis il se connecte avec son
    email et son mot de passe. Puis il écrit le titre
    d'une question, et son texte s'il l'a, et il clique sur le ministère qu'il
    retient. Sur la page « Interroger les
    réponses », il écrit une question libre. Format : formulaires HTML.
11. **L'application vers ses tables.** À l'inscription, l'application range
    dans `utilisateur` l'email, l'empreinte bcrypt du mot de passe et le rôle
    `utilisateur`, toujours celui-là. À la connexion, elle vérifie le compte dans
    `utilisateur`. Le mot de passe ne voyage que pour être calculé en
    empreinte, ou comparé à elle. Après une proposition, elle range le titre, le premier
    périmètre et son score dans `prediction`. Le texte n'est pas gardé. Quand la
    personne retient un ministère, elle ajoute ce choix à la même ligne. À
    chaque page, elle lit aussi le rôle du compte, `utilisateur` ou
    `administrateur`. Un administrateur lit la liste des comptes (email et
    rôle) sur la page « Administration », et y crée, change ou supprime des
    comptes : ces changements vont dans `utilisateur`.
12. **L'application et l'API du modèle.** L'application demande un jeton.
    Puis elle envoie le titre et le texte à `POST /predire`. Elle reçoit trois
    périmètres avec leur score et les mots de la question qui ont compté,
    chacun avec son poids. Format : JSON.
13. **L'application vers la personne.** La page affiche les trois
    propositions et les dix dernières questions de la personne. La page
    « Interroger les réponses » affiche la réponse et ses sources. Format : HTML.
14. **Le prototype vers l'API du modèle.** Le prototype Streamlit, pour
    l'équipe, envoie un titre et un texte de la même façon.
15. **Les trois services vers Prometheus.** Toutes les 15 secondes,
    Prometheus lit la page `/metrics` de chaque service. Il y trouve le nombre
    d'appels, les erreurs, le temps de réponse, le score du modèle, sa
    comparaison aux vraies réponses, les choix des personnes et les ministères
    sans périmètre. Aucune donnée personnelle n'y passe
    (`docs/surveillance.md`).
16. **Prometheus vers Grafana.** Grafana demande les séries à Prometheus, en
    PromQL. Il les affiche dans le tableau de bord « ParlIA · surveillance ».
    Prometheus vérifie aussi les cinq alertes.
17. **La base vers l'application, pour répondre à une question.** L'application
    lit le vecteur de chaque question qui a une réponse, dans
    `embedding_question`. Puis elle lit les cinq questions les plus proches au
    plus, avec leur réponse, dans `question` et `reponse`.
18. **L'application et le service d'IA de Mistral.** L'application envoie la
    question tapée, pour recevoir son vecteur. Si des questions sont assez
    proches, elle envoie de nouveau la question, avec un extrait de chacune et
    de sa réponse. Elle reçoit un texte. La clé `MISTRAL_API_KEY` part dans
    l'en-tête. Rien n'est gardé dans la base. Format : JSON.

## Les données personnelles dans ces flux

| Flux | Donnée personnelle | Ce qu'on en fait |
|---|---|---|
| 2 et 3 | Le nom de l'auteur, son groupe politique | Non gardés ; la copie de la base du Sénat et ses fichiers sont effacés à la fin de chaque mise à jour (`docs/rgpd.md`, procédure 4) |
| 3 à 5, 9 | Le nom de l'auteur, au début du texte | Gardé en base tel que publié ; rendu tel quel par l'API de données, avec une question demandée seule ; retiré avant le modèle |
| 10 et 11 | L'email, le mot de passe, le titre, le ministère retenu | Email gardé ; mot de passe haché ; titre et ministère retenu gardés 12 mois |
| 12 | Le titre et le texte | Envoyés à l'API du modèle, jamais écrits dans un journal |
| 18 | La question tapée, si la personne y écrit quelque chose sur elle ; les personnes citées dans les extraits | Envoyés à Mistral, dans l'Union européenne et l'AELE ; ParlIA ne garde ni la question ni la réponse (`docs/rgpd.md`, traitement 7) |

Le registre complet et les procédures de tri sont dans `docs/rgpd.md`.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
