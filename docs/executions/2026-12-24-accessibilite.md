# Essai du 24 décembre 2026 · Les pages et le tableau de bord, au clavier

Le projet complet tourne dans une copie d'essai : les sept services de
`docker-compose.yml`, lancés depuis le commit `8a8a64d`, une base remplie par la
collecte du jour (4 789 questions), et des comptes d'essai. Tout est effacé à la fin.

## 1. Les six pages de l'application

Un script ouvre chaque page dans Chrome. Il lance axe-core 4.14.1, un outil qui
cherche les défauts d'accessibilité. Il appuie ensuite sur la touche Tab du début
à la fin de la page, et vérifie que chaque élément atteint montre un contour.
Puis il réduit la fenêtre : 720 pixels, ce que donne un zoom de 200 % sur un écran
de 1 440, puis 320 pixels.

La commande est en tête du script, `2026-12-24-accessibilite.py`. Le script finit en
erreur si un contrôle échoue. Sa sortie, sur une base neuve avec trois comptes d'essai :

```
Chrome 159.0.8154.113
connexion                  axe : 28 règles tenues, défauts [] | clavier : 5 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
inscription                axe : 32 règles tenues, défauts [] | clavier : 6 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
accueil                    axe : 35 règles tenues, défauts [] | clavier : 10 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
accueil, propositions      axe : 41 règles tenues, défauts [] | clavier : 8 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
réponses                   axe : 35 règles tenues, défauts [] | clavier : 9 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
accès refusé               axe : 29 règles tenues, défauts [] | clavier : 5 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
administration             axe : 40 règles tenues, défauts [] | clavier : 17 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
```

Un premier passage, sur la base remplie et avec un historique de questions, avait
donné le même résultat : aucun défaut, 13 et 11 éléments atteints sur l'accueil.

Ce que ça montre : aucun défaut trouvé par l'outil, un contour sur chaque élément,
et aucune page qui déborde. La connexion et la question ont été faites au clavier
seul. Dans une fenêtre étroite, les tableaux larges défilent dans leur cadre.

Ce que ça ne montre pas : un outil automatique ne trouve qu'une partie des
défauts. Les pages n'ont pas été écoutées avec un lecteur d'écran, ni essayées
dans Firefox ou Safari.

## 2. Grafana

Grafana 13.3.2, le tableau « ParlIA · surveillance », dans Chrome :

- **au clavier** : la touche Tab atteint les sept panneaux et le menu de chacun ;
- **en tableau de valeurs** : dans le menu d'un panneau, « Inspect », puis « Data »,
  ouvre les valeurs en tableau, au clavier aussi. Le panneau des prédictions y
  donne une ligne par ministère, avec son nombre ;
- **en thème clair et en thème sombre** : le tableau s'affiche dans les deux.

Un défaut trouvé et corrigé : sous les barres du panneau « prédictions par ministère
proposé », les noms se chevauchaient. Les barres sont maintenant couchées, un nom
par ligne (`monitoring/grafana/parlia.json`).

## 3. L'alerte sur un ministère inconnu, sous son nom actuel

Une question d'un ministère inventé est rangée dans la base d'essai :

```
2026-12-24 10:14:34,635 WARNING collecte 1 ministère(s) sans périmètre, à ajouter dans perimetres.csv : Santé, solidarités et territoires
```

Prometheus voit la mesure passer à 1 à 10 h 14 min 55 s. Un peu plus d'une minute après :

```
ServiceArrete inactive
ErreursServeur inactive
ConfianceDuModeleBasse inactive
MinistereSansPerimetre firing
```
