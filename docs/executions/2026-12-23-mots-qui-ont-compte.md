# Essai du 23 décembre 2026 · Les mots qui ont le plus compté

Pour chaque ministère proposé, l'API du modèle rend maintenant les mots de la
question qui ont le plus compté, trois au plus, avec leur poids. Un mot qui pèse
moins de 0,10 n'est pas rendu. L'application affiche les mots et leur poids sous
le ministère. Le document qui explique le calcul : `docs/api.md`.

## 1. Six essais sur le vrai modèle

Le modèle est celui du projet, `modele/modele.joblib` (24 périmètres). Le
script suit les étapes de l'application : son client demande un
jeton, puis appelle `POST /predire`. Tout tourne dans un seul programme, avec
le client de test de FastAPI, sans réseau. Le journal des services est écarté.

```
$ PYTHONPATH=. uv run python docs/executions/2026-12-23-mots-qui-ont-compte.py 2>/dev/null
Fermeture de classes dans les écoles rurales (avec son texte)
  {"perimetre": "Éducation nationale", "score": 0.852, "mots": [{"mot": "classes", "poids": 1.08}, {"mot": "élèves", "poids": 0.68}, {"mot": "scolaire", "poids": 0.59}]}
  {"perimetre": "Territoires et décentralisation", "score": 0.018, "mots": [{"mot": "communes", "poids": 0.35}, {"mot": "maires", "poids": 0.22}, {"mot": "rurales", "poids": 0.21}]}
  {"perimetre": "Transports", "score": 0.016, "mots": [{"mot": "transport", "poids": 0.59}, {"mot": "de transport", "poids": 0.38}]}

Fermeture de classes dans les écoles rurales (titre seul)
  {"perimetre": "Éducation nationale", "score": 0.607, "mots": [{"mot": "classes", "poids": 1.0}, {"mot": "écoles", "poids": 0.83}, {"mot": "les écoles", "poids": 0.5}]}
  {"perimetre": "Intérieur", "score": 0.044, "mots": [{"mot": "écoles", "poids": 0.14}]}
  {"perimetre": "Territoires et décentralisation", "score": 0.039, "mots": [{"mot": "rurales", "poids": 0.29}]}

Désertification médicale dans les territoires ruraux (titre seul)
  {"perimetre": "Territoires et décentralisation", "score": 0.284, "mots": [{"mot": "ruraux", "poids": 0.48}, {"mot": "territoires", "poids": 0.37}, {"mot": "territoires ruraux", "poids": 0.31}]}
  {"perimetre": "Santé, familles et autonomie", "score": 0.124, "mots": [{"mot": "médicale", "poids": 0.88}, {"mot": "désertification médicale", "poids": 0.25}, {"mot": "désertification", "poids": 0.2}]}
  {"perimetre": "Intérieur", "score": 0.085, "mots": [{"mot": "dans les", "poids": 0.1}]}

Lutte contre la prolifération du frelon asiatique (avec son texte)
  {"perimetre": "Transition écologique", "score": 0.507, "mots": [{"mot": "frelon", "poids": 0.43}, {"mot": "frelon asiatique", "poids": 0.41}, {"mot": "asiatique", "poids": 0.4}]}
  {"perimetre": "Agriculture et alimentation", "score": 0.069, "mots": [{"mot": "apiculteurs", "poids": 0.2}, {"mot": "aides", "poids": 0.11}]}
  {"perimetre": "Territoires et décentralisation", "score": 0.059, "mots": [{"mot": "communes", "poids": 0.35}, {"mot": "les communes", "poids": 0.17}]}

Lutte contre la prolifération du frelon asiatique (titre seul)
  {"perimetre": "Transition écologique", "score": 0.595, "mots": [{"mot": "frelon", "poids": 0.54}, {"mot": "frelon asiatique", "poids": 0.52}, {"mot": "asiatique", "poids": 0.5}]}
  {"perimetre": "Agriculture et alimentation", "score": 0.046, "mots": [{"mot": "prolifération", "poids": 0.12}, {"mot": "frelon", "poids": 0.11}]}
  {"perimetre": "Intérieur", "score": 0.042, "mots": []}

Xyzzy qwertz (titre seul)
  {"perimetre": "Intérieur", "score": 0.115, "mots": []}
  {"perimetre": "Territoires et décentralisation", "score": 0.106, "mots": []}
  {"perimetre": "Justice", "score": 0.07, "mots": []}
```

**Ce que j'en lis.**

- Pour la question des écoles, les mots de l'Éducation nationale parlent bien
  d'école : « classes », « élèves », « scolaire ». Ceux des Transports
  viennent de la phrase sur les temps de transport.
- « de transport » ou « les écoles » sont des paires de mots : le modèle lit les
  mots seuls et les paires.
- Le poids n'est pas un pourcentage : il peut dépasser 1, comme « classes »
  (1,08).
- Le seuil de 0,10 cache les mots qui ne pèsent presque rien. Avec le titre seul
  sur les écoles, « dans les » et « dans » font un peu monter l'Intérieur, mais
  ils pèsent moins de 0,10 : il ne reste que « écoles » (0,14).
- Le seuil regarde le poids, pas le sens du mot. Un mot très courant peut donc
  rester : pour la désertification médicale, « dans les » pèse 0,10 pour
  l'Intérieur, juste assez pour être montré.
- Une liste peut être vide. Avec le titre seul sur le frelon, aucun mot n'atteint
  0,10 pour l'Intérieur. Quand le modèle ne connaît aucun mot, les trois listes
  sont vides. Il donne quand même trois ministères, avec un score bas.

## 2. Ce que la page affiche

La fin de la même sortie, sans ses lignes vides : la première proposition,
dans la page de l'application. Le compte et l'historique, qui viennent de la
base, sont remplacés par des valeurs d'essai.

```html
<ol class="propositions">
        <li>
          <span class="rang">1</span>
          <span class="perimetre">Éducation nationale</span>
          <span class="score">85 %</span>
          <meter min="0" max="100" value="85" aria-hidden="true"></meter>
          <p class="aide">Les mots qui ont le plus compté :
            classes (1,08), élèves (0,68), scolaire (0,59)</p>
        </li>
```

Les mots sont du texte, dans un paragraphe : un lecteur d'écran peut les lire
après le score. Leur gris (`#4a5568`) sur le fond blanc est celui des aides de la page.
Quand la liste est vide, le paragraphe n'existe pas
(`test_la_page_montre_les_mots_qui_ont_compte`).

## 3. Les tests

Avec la base jetable de GitHub (postgres:18-alpine), dans le lancement
51304523453 de la chaîne :

```
$ uv run pytest --cov --cov-fail-under=80
TOTAL                                          1573     28    98%
Required test coverage of 80% reached. Total coverage: 98.22%
======================= 544 passed, 2 warnings in 29.97s =======================
```

Sans base, sur mon poste :

```
$ uv run pytest -q
504 passed, 40 skipped, 2 warnings in 19.86s
```

## Ce que l'essai ne couvre pas

La page n'a pas été écoutée avec un lecteur d'écran. L'essai ne passe pas par
les conteneurs Docker : après la mise à jour, il faut reconstruire l'image
pour que l'API et l'application aient le nouveau code.
