# Essai du 23 décembre 2026 · Les mots qui ont le plus compté

Pour chaque ministère proposé, l'API du modèle rend maintenant les mots de la
question qui ont le plus compté, cinq au plus. L'application les affiche sous
le ministère. Le document qui explique le calcul : `docs/api.md`.

## 1. Cinq essais sur le vrai modèle

Le modèle est celui du projet, `modele/modele.joblib` (24 périmètres). Le
script suit les étapes de l'application : son client demande un
jeton, puis appelle `POST /predire`. Tout tourne dans un seul programme, avec
le client de test de FastAPI, sans réseau. Le journal des services est écarté.

```
$ PYTHONPATH=. uv run python docs/executions/2026-12-23-mots-qui-ont-compte.py 2>/dev/null
Fermeture de classes dans les écoles rurales (avec son texte)
  {"perimetre": "Éducation nationale", "score": 0.852, "mots": ["classes", "élèves", "scolaire", "de classes", "des élèves"]}
  {"perimetre": "Territoires et décentralisation", "score": 0.018, "mots": ["communes", "maires", "rurales", "les maires", "communes rurales"]}
  {"perimetre": "Transports", "score": 0.016, "mots": ["transport", "de transport", "fermeture", "la", "temps de"]}

Fermeture de classes dans les écoles rurales (titre seul)
  {"perimetre": "Éducation nationale", "score": 0.607, "mots": ["classes", "écoles", "les écoles", "de classes", "fermeture"]}
  {"perimetre": "Intérieur", "score": 0.044, "mots": ["écoles", "dans les", "dans"]}
  {"perimetre": "Territoires et décentralisation", "score": 0.039, "mots": ["rurales", "dans les"]}

Désertification médicale dans les territoires ruraux (titre seul)
  {"perimetre": "Territoires et décentralisation", "score": 0.284, "mots": ["ruraux", "territoires", "territoires ruraux", "les territoires", "dans les"]}
  {"perimetre": "Santé, familles et autonomie", "score": 0.124, "mots": ["médicale", "désertification médicale", "désertification", "médicale dans", "dans les"]}
  {"perimetre": "Intérieur", "score": 0.085, "mots": ["dans les", "ruraux", "territoires ruraux", "médicale dans", "dans"]}

Lutte contre la prolifération du frelon asiatique (avec son texte)
  {"perimetre": "Transition écologique", "score": 0.507, "mots": ["frelon", "frelon asiatique", "asiatique", "destruction", "prolifération"]}
  {"perimetre": "Agriculture et alimentation", "score": 0.069, "mots": ["apiculteurs", "aides", "frelon", "les apiculteurs", "asiatique"]}
  {"perimetre": "Territoires et décentralisation", "score": 0.059, "mots": ["communes", "les communes", "nids", "détruit", "quelles aides"]}

Xyzzy qwertz (titre seul)
  {"perimetre": "Intérieur", "score": 0.115, "mots": []}
  {"perimetre": "Territoires et décentralisation", "score": 0.106, "mots": []}
  {"perimetre": "Justice", "score": 0.07, "mots": []}
```

**Ce que j'en lis.**

- Pour la question des écoles, les mots de l'Éducation nationale parlent bien
  d'école : « classes », « élèves », « scolaire ». Ceux des Transports
  viennent de la phrase sur les temps de transport.
- « de classes » ou « des élèves » sont des paires de mots : le modèle lit les
  mots seuls et les paires.
- Des mots très courants apparaissent parfois, comme « la » ou « dans les »,
  surtout pour un ministère au score bas. Leur note TF-IDF est faible, mais
  leur coefficient pour ce ministère est plus fort que celui de la plupart des
  autres mots de la question. Pour les Transports, « la » a une note de 0,062
  et un coefficient de 0,60 ; « fermeture de » a une note de 0,215, mais un
  coefficient de 0,11. Je montre ces mots tels quels.
- Quand le modèle ne connaît aucun mot, les listes sont vides. Il donne
  quand même trois ministères, avec un score bas.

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
          <p class="aide">Les mots qui ont le plus compté : classes, élèves, scolaire, de classes, des élèves</p>
        </li>
```

Les mots sont du texte, dans un paragraphe : un lecteur d'écran peut les lire
après le score. Leur gris (`#4a5568`) sur le fond blanc est celui des aides de la page.
Quand la liste est vide, le paragraphe n'existe pas
(`test_la_page_montre_les_mots_qui_ont_compte`).

## 3. Les tests

Avec une base jetable postgres:18-alpine, sur le port 5547 :

```
$ DATABASE_URL=postgresql://parlia:parlia@localhost:5547/parlia uv run pytest --cov --cov-fail-under=80 -q
TOTAL                                          1573     28    98%
Required test coverage of 80% reached. Total coverage: 98.22%
543 passed, 2 warnings in 30.49s
```

Sans base :

```
$ uv run pytest -q
503 passed, 40 skipped, 2 warnings in 22.84s
```

## Ce que l'essai ne couvre pas

La page n'a pas été écoutée avec un lecteur d'écran. L'essai ne passe pas par
les conteneurs Docker : après la mise à jour, il faut reconstruire l'image
pour que l'API et l'application aient le nouveau code.
