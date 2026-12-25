# Les maquettes des écrans

J'ai dessiné les écrans de l'application avant de recoder ses pages, le
11 décembre 2026. Une fois le code relu, j'ai repris les maquettes pour
qu'elles montrent exactement ce qui est construit. Le 23 décembre, j'y ai
ajouté les mots qui ont le plus compté et leur poids, sous chaque ministère, et la page
« Interroger les réponses », avec son lien dans le menu. Le 25 décembre, j'y
ai ajouté les boutons qui gardent le ministère retenu. Une maquette est ici une page HTML sans serveur : le
contenu est écrit à la main, rien ne s'envoie, et les adresses e-mail sont
inventées. Les questions, les ministères et les scores montrés sont réels.
La réponse des ministres aussi : elle vient d'un essai du 11 décembre
(`docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md`).

Les maquettes et les vraies pages utilisent la même feuille de style,
`bloc3_application/static/style.css`. C'est ce qui garantit que les pages
respectent les maquettes : une couleur ou une taille changée dans ce
fichier change les deux.

Pour ouvrir une maquette, il suffit d'ouvrir son fichier `.html` dans un
navigateur, depuis une copie du dépôt. Les images ci-dessous montrent le
résultat sans rien installer.

## Les sept écrans

L'application a six pages. L'accueil est dessiné deux fois : à la
première visite, puis après une question.

| Écran | Maquette | Gabarit de la vraie page |
|---|---|---|
| Connexion | [connexion.html](connexion.html) | `templates/connexion.html` |
| Créer un compte | [inscription.html](inscription.html) | `templates/inscription.html` |
| Accueil, première visite | [adresser-vide.html](adresser-vide.html) | `templates/accueil.html` |
| Accueil, après une question | [adresser.html](adresser.html) | `templates/accueil.html` |
| Interroger les réponses, après une question | [reponses.html](reponses.html) | `templates/reponses.html` |
| Administration | [administration.html](administration.html) | `templates/administration.html` |
| Accès refusé | [acces-refuse.html](acces-refuse.html) | `templates/interdit.html` |

### Connexion

![Maquette de la connexion : à gauche un grand bandeau rouge avec le nom ParlIA et une phrase de présentation, à droite deux champs et un bouton](apercu-connexion.png)

### Créer un compte

![Maquette de la création de compte : le même bandeau rouge, et à droite trois champs avec leur aide, un bouton et une phrase sur ce que l'application garde](apercu-inscription.png)

### Accueil, première visite

![Maquette de l'accueil à la première visite : le menu dans un bandeau rouge à gauche, le formulaire de la question, et trois titres à essayer](apercu-adresser-vide.png)

### Accueil, après une question

![Maquette de l'accueil après une question : le formulaire à gauche, les trois ministères proposés à droite avec une barre par score, les mots qui ont le plus compté et leur poids pour les deux premiers, un bouton pour retenir chacun, et l'historique dessous](apercu-adresser.png)

Sur un téléphone, les trois zones passent l'une sous l'autre :

![Maquette de l'accueil sur un écran de 390 pixels de large : le bandeau en haut, puis le formulaire, les propositions et l'historique en une seule colonne](apercu-adresser-telephone.png)

### Interroger les réponses

![Maquette de la page Interroger les réponses après une question : le formulaire à gauche avec une phrase sur l'envoi à Mistral AI, à droite la réponse puis la liste des cinq sources avec leurs dates et leur lien vers le site du Sénat](apercu-reponses.png)

### Administration

![Maquette de l'administration : le tableau des comptes avec leur rôle, un bouton pour changer le rôle et un bouton pour supprimer, puis le formulaire de création d'un compte](apercu-administration.png)

### Accès refusé

![Maquette de la page d'accès refusé : un titre, une phrase qui dit pourquoi, et un lien de retour à l'accueil](apercu-acces-refuse.png)

## Les couleurs

Chaque couleur est une variable, déclarée une seule fois en tête de
`style.css`.

| Couleur | Code | Où elle sert |
|---|---|---|
| Rouge velours | `#7a1733` | Le bandeau et les boutons : c'est le rouge des fauteuils du Sénat |
| Rouge velours foncé | `#5c0f25` | Les mêmes, au survol |
| Encre | `#1c2536` | Le texte |
| Gris | `#4a5568` | Le texte secondaire |
| Brume | `#f2f4f7` | Le fond de la page |
| Trait | `#d5dae3` | Les bordures |
| Bleu | `#1d4ed8` | Le contour de l'élément atteint au clavier |
| Rouge d'alerte | `#991b1b` | Un message d'erreur, le bouton « Supprimer » |
| Vert | `#166534` | Un message qui confirme |

Entre un texte et son fond, le contraste est d'au moins 4,5 pour 1. Le
calcul est dans `docs/executions/2026-12-11-nouveau-visuel.md`.

## Les polices et les tailles

Aucune police n'est téléchargée. Les titres prennent une police à
empattements déjà installée : Charter sur un Mac, Cambria sous Windows, ou
à défaut Georgia. Le texte prend la police du système.

| Élément | Taille |
|---|---|
| Le texte | 1,0625 rem, soit 17 pixels |
| Le titre d'une page | 2,25 rem |
| Le titre d'un panneau | 1,4 rem |
| Le nom ParlIA dans le bandeau | 2 rem, et 3,5 rem sur la connexion |
| Une aide sous un champ | 0,95 rem |

Sous 60 rem de large, soit 960 pixels, la page passe en une seule colonne.
