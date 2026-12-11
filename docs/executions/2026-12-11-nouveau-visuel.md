# Essai du 11 décembre 2026 · Le nouveau visuel de l'application

Ce que l'essai montre : les cinq pages de l'application s'affichent avec leur
nouveau style, sur un grand écran et sur un téléphone ; l'accueil montre
trois titres à essayer, puis les trois ministères avec une barre par score ;
un clic sur un titre de l'historique repose la question ; la page la plus
lourde pèse environ 16 Ko, sans image, sans police téléchargée et sans
JavaScript ; le journal ne contient aucun titre de question. Le code :
`bloc3_application/static/style.css`, les gabarits de
`bloc3_application/templates/` et `bloc3_application/app.py`
(`contexte_de_l_accueil`, `EXEMPLES`). Le document qui interprète les
mesures : `docs/ecoconception.md`.

La pile jetable :

- une base postgres:18-alpine dans un conteneur à part (`essai-visuel`, port
  `127.0.0.1:5442`), vide, avec les deux schémas joués
  (`bloc1_donnees/schema.sql`, puis `bloc3_application/schema_application.sql`),
  effacée après l'essai ;
- l'API du modèle, lancée depuis la branche sur le port 8043, avec le vrai
  modèle entraîné sur mon poste (`CHEMIN_MODELE`) ;
- l'application, lancée depuis la branche avec
  `uv run uvicorn bloc3_application.app:app --host 127.0.0.1 --port 8042`,
  son journal écrit dans `application.log`.

Deux comptes d'essai, aux adresses inventées : `admin@exemple.fr`
(administrateur) et `camille.martin@exemple.fr` (utilisateur). Leurs mots de
passe sont tirés au hasard (`openssl rand -hex 12`) et restent dans
l'environnement.

## 1. Les tests et les contrôles

```
$ uv run pytest -q -m "not integration"
497 passed, 40 deselected, 2 warnings in 17.46s
$ uv run ruff check .
All checks passed!
$ uv run ruff format --check .
102 files already formatted
$ uv run bandit -q -r bloc3_application
```

`bandit` n'affiche rien : il ne trouve aucun problème. Les 40 tests écartés
demandent une base : la chaîne GitHub les lance sur la pull request.

## 2. Le parcours, dans un navigateur

Un navigateur Chromium piloté par un script ouvre les pages dans cet ordre,
à 1 440 pixels de large, et capture chacune :

1. la connexion, puis « Créer un compte », sans être connecté : le script
   se déconnecte d'abord, et relève l'adresse de chaque page
   (`/connexion`, `/inscription`) pour être sûr de ne pas avoir été
   renvoyé vers l'accueil ;
2. l'accueil de `camille.martin@exemple.fr` à sa première visite : trois
   titres à essayer, « Aucune question pour l'instant. » ;
3. un clic sur le premier titre, « Lutte contre la prolifération du frelon
   asiatique » : Transition écologique 60 %, Agriculture et alimentation 5 %,
   Intérieur 4 % ;
4. une deuxième question tapée, « Désertification médicale dans les
   territoires ruraux » : Territoires et décentralisation 28 %, Santé,
   familles et autonomie 12 %, Intérieur 8 % ; l'historique a deux lignes ;
5. la même page à 1 024 pixels de large : les deux colonnes tiennent,
   l'historique prend toute la largeur dessous ;
6. la même page à 390 pixels de large, la largeur d'un téléphone : le
   résultat suit le formulaire, l'historique vient après ;
7. `/administration` avec ce compte : la page « Accès refusé », à 1 440
   puis à 390 pixels ;
8. `/administration` avec `admin@exemple.fr` : les deux comptes et le
   formulaire de création, à 1 440 puis à 390 pixels. À 390 pixels, le
   tableau des comptes défile dans son cadre et la page ne dépasse pas :

```
administration à 390 px : largeur du contenu 390, largeur de la fenêtre 390
```

## 3. Le poids des pages

La mesure est la même que le 8 décembre
(`docs/executions/2026-12-08-poids-des-pages.md`) : `curl` donne le code HTTP
et le nombre d'octets, puis un petit script Python (`html.parser`) compte les
éléments HTML, les balises `<script>` et les fichiers que la page demande.

```
GET /connexion : HTTP 200, 1227 octets, 23 éléments, 0 script, fichiers liés : http://127.0.0.1:8042/static/style.css
GET /inscription : HTTP 200, 1979 octets, 28 éléments, 0 script, fichiers liés : http://127.0.0.1:8042/static/style.css
GET / (connecté, deux questions dans l'historique) : HTTP 200, 5096 octets, 81 éléments, 0 script, fichiers liés : http://127.0.0.1:8042/static/style.css
POST / (trois propositions affichées) : HTTP 200, 5125 octets, 85 éléments, 0 script, fichiers liés : http://127.0.0.1:8042/static/style.css
GET /administration (compte utilisateur) : HTTP 403, 1221 octets, 26 éléments, 0 script, fichiers liés : http://127.0.0.1:8042/static/style.css
GET /administration (administrateur, deux comptes) : HTTP 200, 4442 octets, 77 éléments, 0 script, fichiers liés : http://127.0.0.1:8042/static/style.css
GET /static/style.css : HTTP 200, 10828 octets
GET /static/style.css, deuxième visite (If-None-Match) : HTTP 304, 0 octets
GET /static/style.css avec Accept-Encoding: gzip : 10828 octets reçus
Appels à un autre site dans style.css (url, @import, http) : 0
```

Le serveur ne compresse pas : avec ou sans `gzip`, le CSS fait 10 828 octets.
Compressé, il en ferait 3 389 :

```
$ gzip -c bloc3_application/static/style.css | wc -c
    3389
```

La page de connexion dans le navigateur, lue avec
`performance.getEntriesByType('navigation')` et `('resource')`, et
`document.fonts.size` pour les polices :

```
{ "elementsDOM": 23, "page": { "transfert": 1527, "contenu": 1227, "chargeEnMs": 15 }, "ressources": [ { "nom": "/static/style.css", "transfert": 11128, "statut": 200 } ], "policesChargees": 0}
```

## 4. Le journal ne garde aucun titre

Dans une première version, un clic sur un titre ouvrait l'adresse
`/?titre=...`. Le serveur écrit chaque adresse dans son journal : le titre
d'une question s'y retrouvait, alors que le journal ne doit jamais en garder.
Je l'ai vu en relisant `application.log`. Un titre part maintenant dans un
petit formulaire, par `POST /`, comme la saisie.

Après le parcours de la partie 2 et les mesures de la partie 3, sur un
journal neuf :

```
$ grep -c "" application.log
43
$ grep -c '"POST / HTTP/1.1" 200' application.log
3
$ grep -c -i "frelon\|sertification\|titre=" application.log
0
```

Trois questions ont été posées, et aucune ligne du journal ne contient un mot
de leur titre.

## 5. Les contrastes

Le RGAA demande un contraste d'au moins 4,5 pour 1 entre un texte et son
fond, et d'au moins 3 pour 1 pour un élément d'interface (une bordure, une
barre). Je calcule chaque couple de couleurs de `style.css` avec la formule
du WCAG :

```python
def luminance(couleur):
    couleur = couleur.lstrip("#")
    valeurs = []
    for i in (0, 2, 4):
        c = int(couleur[i : i + 2], 16) / 255
        valeurs.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * valeurs[0] + 0.7152 * valeurs[1] + 0.0722 * valeurs[2]


def contraste(a, b):
    clair, sombre = sorted((luminance(a), luminance(b)), reverse=True)
    return (clair + 0.05) / (sombre + 0.05)
```

Le résultat, avec les deux couleurs de chaque couple :

```
blanc sur le bandeau (#ffffff sur #7a1733) : 10.5 pour 1
rose pâle sur le bandeau (#f3dfe5 sur #7a1733) : 8.3 pour 1
blanc sur le bandeau au survol (#ffffff sur #5c0f25) : 13.5 pour 1
texte sur le fond de page (#1c2536 sur #f2f4f7) : 13.9 pour 1
texte secondaire sur le fond de page (#4a5568 sur #f2f4f7) : 6.8 pour 1
texte secondaire sur blanc (#4a5568 sur #ffffff) : 7.5 pour 1
lien rouge sur blanc (#7a1733 sur #ffffff) : 10.5 pour 1
lien rouge sur le fond de page (#7a1733 sur #f2f4f7) : 9.5 pour 1
message d'erreur (#991b1b sur #fee2e2) : 6.8 pour 1
message de succès (#166534 sur #dcfce7) : 6.5 pour 1
blanc sur le bouton Supprimer (#ffffff sur #991b1b) : 8.3 pour 1
bordure des champs sur blanc (#6b7280 sur #ffffff) : 4.8 pour 1
barre du score sur son fond (#7a1733 sur #f2f4f7) : 9.5 pour 1
contour du clavier sur le fond de page (#1d4ed8 sur #f2f4f7) : 6.1 pour 1
```

Le plus faible, la bordure des champs, fait 4,8 pour 1.

## Ce que l'essai ne couvre pas

Les pages ne sont regardées que dans Chromium. La barre du score est une
balise `<meter>`, que chaque navigateur colore avec ses propres règles : son
rendu dans Firefox et Safari reste à regarder. Aucun outil d'accessibilité
n'a tourné sur les nouvelles pages : les contrastes sont calculés, la
navigation au clavier et la lecture par un lecteur d'écran ne sont pas
essayées. Sur un téléphone, le tableau des comptes défile de gauche à droite
dans son cadre : je ne l'ai pas essayé au clavier.
