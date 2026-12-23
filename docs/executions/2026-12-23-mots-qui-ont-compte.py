"""Essai du 23 décembre 2026 : six questions au vrai modèle, puis la page de l'application.

Sans serveur ni base : l'application et l'API du modèle tournent dans ce programme.
Lancement :  PYTHONPATH=. uv run python docs/executions/2026-12-23-mots-qui-ont-compte.py
"""

import json
import logging
import os
import secrets

from fastapi.testclient import TestClient

# Un secret et un mot de passe tirés au hasard : ils ne servent qu'à cet essai.
os.environ["JWT_SECRET"] = secrets.token_hex(32)
os.environ["API_UTILISATEUR"] = "essai"
os.environ["API_MOT_DE_PASSE"] = secrets.token_hex(8)

from bloc2_modele import api_modele
from bloc3_application import app as application
from commun import client_api_modele

logging.disable(logging.INFO)

ECOLES = (
    "Dans plusieurs communes rurales, la carte scolaire prévoit la fermeture de classes à la "
    "rentrée prochaine. Les maires s'inquiètent des temps de transport des élèves et demandent "
    "quelles mesures le Gouvernement entend prendre pour maintenir ces classes."
)
FRELON = (
    "Le frelon asiatique détruit des ruches et menace les apiculteurs. Les communes financent "
    "seules la destruction des nids. Quelles aides le Gouvernement prévoit-il ?"
)
QUESTIONS = [
    ("Fermeture de classes dans les écoles rurales", ECOLES),
    ("Fermeture de classes dans les écoles rurales", None),
    ("Désertification médicale dans les territoires ruraux", None),
    ("Lutte contre la prolifération du frelon asiatique", FRELON),
    ("Lutte contre la prolifération du frelon asiatique", None),
    ("Xyzzy qwertz", None),
]

api = TestClient(api_modele.app)


def post_vers_l_api(url, timeout, **contenu):
    """Le client de l'application appelle l'API du modèle dans le même programme."""
    return api.post(url.removeprefix(client_api_modele.url_api()), **contenu)


client_api_modele.requests.post = post_vers_l_api
for titre, texte in QUESTIONS:
    print(f"\n{titre} ({'avec son texte' if texte else 'titre seul'})")
    for proposition in client_api_modele.proposer_des_ministeres(titre, texte):
        print("  " + json.dumps(proposition, ensure_ascii=False))

# La page : le compte et l'historique viennent de la base, ils sont remplacés ici.
application.compte_connecte = lambda request: (1, "camille.martin@exemple.fr", "utilisateur")
application.lire_l_historique = lambda email: []
application.enregistrer_la_prediction = lambda email, titre, proposition: None
page = TestClient(application.app).post("/", data={"titre": QUESTIONS[0][0], "texte": ECOLES}).text
print("\nLa page, première proposition")
print(page[page.index('<ol class="propositions">') : page.index("</li>") + 5])
