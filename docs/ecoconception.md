# L'écoconception de ParlIA

L'écoconception, c'est rendre le même service avec moins de ressources : moins
d'octets envoyés, moins de calculs, moins de machines. Cette page donne ce qui
a été mesuré pour de vrai, les choix sobres du projet, et ce qui pourrait être
mieux. Les mesures sont dans `docs/executions/2026-12-11-nouveau-visuel.md`
et, pour la première, dans `docs/executions/2026-12-08-poids-des-pages.md`.

Le repère suivi : les bonnes pratiques d'écoconception web du collectif
Green IT (le numérique responsable), et les trois mesures de l'EcoIndex.

## Les mots utilisés dans cette page

| Mot | Ce qu'il veut dire |
|---|---|
| HTML | Le contenu d'une page web |
| CSS | La mise en forme d'une page web, ici dans un fichier à part |
| JavaScript | Un programme qui tourne dans le navigateur |
| Requête | Une demande du navigateur au serveur, pour un fichier. Chaque fichier d'une page coûte une requête |
| Octet, Ko | L'unité de poids d'un fichier. 1 Ko vaut environ 1 000 octets |
| Élément HTML | Une balise de la page : un titre, un paragraphe, un bouton |
| EcoIndex | Une note d'écoconception calculée à partir de trois mesures : le poids de la page, le nombre de requêtes et le nombre d'éléments HTML |
| Réponse 304, 404 | Ce que le serveur répond. 304 : « le fichier n'a pas changé, garde ta copie ». 404 : « ce fichier n'existe pas » |
| En-tête | Une information envoyée avec une requête ou une réponse, en plus du contenu |
| TF-IDF | Une façon de changer un texte en nombres : chaque mot reçoit un poids |
| Régression logistique | Un modèle simple qui calcule, à partir de ces poids, la probabilité de chaque ministère |
| Image Docker | Un paquet qui contient un programme et tout ce qu'il lui faut pour tourner |

## Ce qui a été mesuré

Le 11 décembre 2026, après le nouveau style des pages, sur l'application
lancée en local, avec `curl` et dans un navigateur Chromium
(`docs/executions/2026-12-11-nouveau-visuel.md`). La première mesure, du
8 décembre, est gardée dans `docs/executions/2026-12-08-poids-des-pages.md`.

| Page | Poids du HTML | Éléments HTML | JavaScript | Fichiers demandés en plus |
|---|---:|---:|---:|---|
| Connexion, `GET /connexion` | 1 227 octets | 23 | aucun | `style.css` |
| Créer un compte, `GET /inscription` | 1 979 octets | 28 | aucun | `style.css` |
| Accueil connecté, `GET /` (deux questions dans l'historique) | 5 096 octets | 81 | aucun | `style.css` |
| Résultat, `POST /` (trois propositions) | 5 125 octets | 85 | aucun | `style.css` |
| Administration, deux comptes | 4 442 octets | 77 | aucun | `style.css` |
| Accès refusé (403) | 1 221 octets | 26 | aucun | `style.css` |
| La feuille de style, `style.css` | 10 828 octets | — | — | — |

Le 23 décembre 2026, j'ai mesuré la page « Interroger les réponses » de la même
façon, avec le client de test de FastAPI à la place de `curl`
(`docs/executions/2026-12-23-page-des-reponses.md`) :

| Page | Poids du HTML | Éléments HTML | JavaScript | Fichiers demandés en plus |
|---|---:|---:|---:|---|
| Interroger les réponses, `GET /reponses` | 3 408 octets | 49 | aucun | `style.css` |
| Une réponse et ses cinq sources avec leurs liens, `POST /reponses` | 5 998 octets | 61 | aucun | `style.css` |
| « Je ne sais pas », `POST /reponses` | 2 512 octets | 36 | aucun | `style.css` |
| La feuille de style, `style.css`, ce jour-là | 11 162 octets | — | — | — |

**Ce qu'on en lit.**

- **Une page entière pèse environ 16 Ko.** Le 11 décembre, la page de résultat,
  la plus lourde, fait 5,1 Ko de HTML plus 10,8 Ko de CSS. Le 8 décembre, avec
  l'ancien style, elle en faisait 5. Le nouveau style a coûté 8 Ko de CSS,
  et rien d'autre : ni image, ni police, ni JavaScript.
- **Deux requêtes par page** : le HTML et le CSS. Le navigateur en ajoute une
  troisième, `/favicon.ico` (l'icône de l'onglet), qui répond 404.
- **Le CSS ne se retélécharge pas.** À la deuxième visite, le navigateur
  demande s'il a changé (en-tête `If-None-Match`). Le serveur répond 304,
  avec 0 octet.
- **85 éléments HTML au plus** par page. Depuis le 23 décembre, la page de
  résultat montre les mots qui ont le plus compté, avec leur poids : un
  paragraphe de plus par ministère, soit trois éléments au plus, et quelques
  centaines d'octets. Le menu de
  chaque page connectée a aussi un lien de plus. Je n'ai pas refait la mesure
  complète.
- **Aucune police chargée** : le navigateur en compte zéro sur la page de
  connexion. Elle transfère 12,7 Ko en tout, en-têtes compris (1 527 octets
  pour la page, 11 128 pour le CSS), et s'affiche en 15 millisecondes.

**La limite de la mesure.** L'EcoIndex en ligne ne peut pas analyser une page
lancée sur un poste (`localhost`). Sa note n'est donc pas calculée. Ses trois
mesures, elles, le sont.

## Les choix sobres

### L'application

- **Pas de JavaScript.** Les pages sont écrites côté serveur, avec Jinja2.
  Les formulaires sont de simples formulaires HTML. Il n'y a rien à
  télécharger ni à exécuter dans le navigateur.
- **Un seul fichier CSS, de 11 Ko** (`bloc3_application/static/style.css`).
- **Pas de police à télécharger.** Le texte prend la police du système
  (`system-ui`). Les titres prennent une police à empattements déjà
  installée : Charter sur un Mac, Cambria sous Windows, ou à défaut Georgia.
- **La barre de score est une balise HTML**, `<meter>` : le navigateur la
  dessine, sans image ni JavaScript.
- **Pas d'image, pas de bibliothèque d'interface, pas de traceur.**
- **Quatre pages pour un utilisateur** : « Créer un compte », qui ne sert
  qu'une fois, la connexion, l'accueil, et « Interroger les réponses ». Un
  administrateur en a une cinquième, la page « Administration ». L'accueil montre le
  formulaire, les propositions et l'historique, sans rechargement de plus.
- **L'historique se limite aux dix dernières questions** (`app.py`,
  `lire_l_historique`). La page ne grossit donc pas avec le temps.

Ces choix servent aussi l'accessibilité : une page simple se lit bien au
clavier et avec un lecteur d'écran.

### Le modèle

- **Un modèle linéaire** : TF-IDF puis une régression logistique
  (`bloc2_modele/entrainer.py`). Il s'entraîne sur un processeur ordinaire,
  sans carte graphique. L'entraînement a pris 46 secondes sur les
  32 285 questions depuis 2017, le 9 décembre 2026
  (`docs/executions/2026-12-09-base-du-jour.md`).
- **Une prédiction répond en 2 à 5 millisecondes** (cinq appels mesurés
  sur le modèle d'essai),
  sans appel à un service extérieur.
- **Un fichier de 86 Mo**, à l'échelle d'un ordinateur ordinaire. Il tient en
  mémoire dans une machine de 4 Go.
- **Le modèle est chargé une fois**, au démarrage de l'API, pas à chaque appel.

### Les données et les machines

- **On ne garde que ce qui sert.** Moins de données, c'est moins de stockage :
  - sept colonnes sur vingt et une du fichier CSV ;
  - la copie de la base du Sénat est effacée après la collecte ;
  - l'historique part après 12 mois (`docs/rgpd.md`).
- **Une seule image Docker** pour les quatre services Python, sur une base
  `python:3.13-slim`. La base de données tourne sur `postgres:18-alpine`, une
  image légère.
- **Prometheus lit les mesures toutes les 15 secondes.** C'est assez pour voir
  une panne, sans charger les services.

### Les prestataires

Le projet tourne sur mon poste et, en préproduction, sur une machine Azure,
avec Docker Compose. Les services
extérieurs sont peu nombreux, et choisis parce qu'ils sont déjà là.

| Service | Usage | Pourquoi c'est sobre |
|---|---|---|
| data.gouv.fr et data.senat.fr | Les données, publiques | On lit à la source le vendredi sur le poste, et le lundi sur GitHub. Les fichiers téléchargés sont effacés |
| GitHub Actions | Les deux chaînes : vérifier, publier, réentraîner | Les tests tournent sur une pull request, après une fusion et le lundi. Le modèle est refait le lundi, après une fusion qui le touche, ou à la main. La machine est prêtée le temps du travail, puis rendue |
| ghcr.io | Le registre de l'image | Lié au dépôt : pas de service ni de compte de plus |
| Azure | La machine de préproduction | Une seule petite machine (2 cœurs, 4 Go), qui s'éteint seule chaque soir à 23 heures et que j'arrête entre deux usages. Elle n'entraîne pas le modèle : elle le reçoit |

L'installation de la préproduction est dans
`docs/executions/2026-12-11-preproduction-azure.md`.

## Les prestataires

Le projet s'appuie sur trois prestataires. Pour chacun, voici ce qu'il publie
sur sa démarche écoresponsable, lu le 14 décembre 2026 sur sa propre page.
Aucun ne donne de chiffre pour mon usage précis : ce sont des moyennes ou des
engagements, que je ne peux pas vérifier moi-même.

| Prestataire | Ce qu'il fait pour le projet | Où ça tourne | Ce qu'il publie |
|---|---|---|---|
| GitHub | Le dépôt, la chaîne de tests et de publication, le registre de l'image | Je ne choisis pas la région. Les machines Linux de la chaîne tournent chez Microsoft Azure ou chez Amazon Web Services | Neutre en carbone depuis juillet 2019. Deux objectifs annoncés en 2021 : toute l'énergie d'origine renouvelable en 2025, et plus de carbone retiré qu'émis en 2030 |
| Microsoft Azure | La machine de préproduction | Région France Central, à Paris, que j'ai choisie | Sur l'exercice 2025, Microsoft dit avoir couvert toute sa consommation d'électricité de l'année par des achats d'énergie renouvelable. Ses centres d'Europe, du Moyen-Orient et d'Afrique ont une efficacité énergétique (PUE) de 1,16 et consomment 0,03 litre d'eau par kWh. Je n'ai pas trouvé de chiffre pour la région France Central seule |
| Mistral AI | Le service d'IA : les vecteurs, et les réponses de la page « Interroger les réponses » et de la commande `repondre` | Le point d'accès européen, `api.eu.mistral.ai` | Une analyse de cycle de vie de son modèle Mistral Large 2, menée avec Carbone 4 et l'ADEME et publiée le 22 juillet 2025 : 1,14 g de CO2 équivalent et 45 mL d'eau pour une réponse de 400 jetons. Rien n'est publié pour Mistral Small 4 ni pour le modèle des vecteurs. L'étude dit que l'impact suit à peu près la taille du modèle |

Les pages lues :

- GitHub : `github.blog/news-insights/company-news/environmental-sustainability-github/`
  (22 avril 2021), et `docs.github.com/en/actions/concepts/runners/github-hosted-runners`
  pour l'hébergement des machines de la chaîne ;
- Microsoft : `datacenters.microsoft.com/sustainability/efficiency/` pour le
  PUE et l'eau, et son rapport environnemental 2026, qui porte sur l'exercice
  2025 ;
- Mistral AI : `mistral.ai/news/our-contribution-to-a-global-environmental-standard-for-ai/`.

Ce que le projet fait de son côté pour moins solliciter ces prestataires :

- la machine de préproduction est éteinte entre deux usages, et un arrêt
  automatique la coupe chaque soir à 23 h
  (`docs/executions/2026-12-11-preproduction-azure.md`) ;
- le service d'IA est le petit modèle de Mistral, pas le plus grand ;
- le vecteur d'une question se calcule une seule fois : après une collecte,
  la commande ne calcule que les questions nouvelles ;
- hors sujet, `repondre` s'arrête après la recherche et ne demande pas de
  réponse à Mistral.

## Ce qui pourrait être mieux

- **Les vecteurs sont relus à chaque question** posée sur la page
  « Interroger les réponses » : 32 285 vecteurs de 4 096 octets, soit environ
  132 Mo lus dans la base. Les garder en mémoire éviterait cette lecture, mais
  il faudrait les recharger après chaque collecte.
- **L'icône de l'onglet.** Une ligne `<link rel="icon" href="data:,">` dans
  les deux gabarits de base (`templates/base.html` et
  `templates/base_entree.html`) supprimerait la requête `/favicon.ico` en
  404, soit une requête sur trois.
- **L'image Docker pèse 750 Mo**, dont 556 Mo de dépendances Python.
  Streamlit, qui ne sert qu'au prototype, apporte pyarrow (151 Mo) aux quatre
  services. Une image à part pour le prototype allégerait les trois autres
  d'environ 185 Mo.
- **Le CSS est revérifié à chaque visite** (réponse 304). Un en-tête
  `Cache-Control` avec une durée éviterait même cette requête.
- **Pas de compression.** Les réponses ne sont pas compressées (gzip).
  Depuis le nouveau style, le gain ne serait plus négligeable : compressée,
  la feuille de style passerait de 10,8 Ko à 3,4 Ko. C'est la première
  amélioration à faire.
- **La chaîne du modèle réentraîne chaque lundi** : 285 Mo à télécharger et
  moins de dix minutes de calcul. Une fois par mois suffirait pour le modèle
  lui-même ; chaque semaine, on vérifie que tout le chemin marche encore.

## Accessibilité du document

Ce document comporte un seul titre de premier niveau et une hiérarchie de titres sans saut de niveau. Chaque figure a une alternative textuelle et, pour les schémas, une description en texte. Les tableaux ont une ligne d'en-tête et aucune cellule fusionnée. Les liens sont explicites hors contexte. Aucune information n'est portée par la couleur seule. Les sigles sont expliqués à leur première apparition. Pour être remis, il s'exporte en PDF balisé (PDF/UA), langue déclarée en français et titre renseigné. Recommandations suivies : Atalan, guides AcceDe pour les documents bureautiques et PDF accessibles ; association Valentin Haüy, recommandations pour la rédaction de documents accessibles.
