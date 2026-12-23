"""Essai du 23 décembre 2026 : la page « Interroger les réponses des ministres ».

Sans serveur, sans base et sans Mistral : l'application tourne dans ce programme,
et repondre() est remplacée. La réponse et les sources affichées sont recopiées
d'un vrai essai, celui du 11 décembre ; le script vérifie qu'elles y sont mot pour mot.
Lancement :  PYTHONPATH=. uv run python docs/executions/2026-12-23-page-des-reponses.py
"""

import os
import secrets
from contextlib import nullcontext
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

# Un secret tiré au hasard : il ne sert qu'à cet essai.
os.environ["JWT_SECRET"] = secrets.token_hex(32)

from bloc2_service_ia import repondre as commande_repondre
from bloc2_service_ia.client_mistral import ErreurServiceIA
from bloc2_service_ia.repondre import REPONSE_SANS_SOURCE, Resultat, Source
from bloc3_application import app as application

QUESTION = "Fermeture des maternités en zone rurale"
HORS_SUJET = "Quelle est la recette de la tarte aux pommes ?"
REPONSE = """Voici les éléments de réponse du Gouvernement concernant la fermeture des maternités en zone rurale, extraits des échanges au Sénat :

- En 2019, le ministère a indiqué vouloir renforcer l'accompagnement des femmes enceintes en zone rurale via des centres périnataux de proximité et améliorer l'accès aux transports ou à l'hébergement pour les accouchements [SEQ190309589].
- En 2023, le Gouvernement a précisé que le rapport de l'Académie de médecine sur la fermeture de petites maternités n'engageait pas sa politique, et qu'il privilégiait la sécurité et la proximité sans objectif de fermeture systématique [SEQ230305832].
- En 2023, pour la maternité de Péronne, le ministère a évoqué des fermetures ponctuelles liées à des tensions de personnel, tout en assurant un suivi des grossesses et une orientation des patientes [SEQ230607131].
- En 2025, concernant Guingamp, le ministère a souligné les mesures pour revaloriser les métiers de santé et améliorer la formation, mais sans réponse spécifique sur la réouverture de la maternité [SEQ250504540].

Aucun extrait ne mentionne de mesures concrètes récentes pour éviter la fermeture des maternités en zone rurale ou des chiffres actualisés sur leur nombre."""
# La référence, le titre, la date de la question, celle de la réponse, la similarité.
SOURCES = [
    (
        "SEQ190309589",
        "Conséquences des fermetures de maternités",
        date(2019, 3, 21),
        date(2019, 8, 22),
        0.841,
    ),
    (
        "SEQ230305832",
        "Avenir des petites maternités",
        date(2023, 3, 16),
        date(2023, 5, 18),
        0.823,
    ),
    (
        "SEQ230607131",
        "Inquiétude concernant la fermeture de la maternité de Péronne et d'autres maternités en France",
        date(2023, 6, 8),
        date(2023, 7, 6),
        0.822,
    ),
    (
        "SEQ250504540",
        "Suspension prolongée des accouchements à la maternité de Guingamp et inégalités d'accès aux soins en milieu rural",
        date(2025, 5, 8),
        date(2026, 3, 19),
        0.821,
    ),
    (
        "SEQ250203074",
        "Fermeture de classes dans la ruralité",
        date(2025, 2, 6),
        date(2025, 10, 30),
        0.821,
    ),
]

# La réponse et chaque source sont bien celles du vrai essai.
vrai_essai = (
    Path(__file__).parent / "2026-12-11-recherche-par-embeddings-essais-reels.md"
).read_text(encoding="utf-8")
assert REPONSE in vrai_essai
for reference, titre, posee, repondue, _ in SOURCES:
    ligne = f"- {reference} · {titre} · question du {posee}, réponse du {repondue}\n"
    assert ligne in vrai_essai, reference


def fausse_reponse(question: str) -> Resultat:
    """Remplace repondre() : la réponse du 11 décembre, ou « je ne sais pas » hors sujet."""
    if question != QUESTION:
        return Resultat(REPONSE_SANS_SOURCE, [])
    # Les adresses des pages du Sénat manquaient déjà le 11 décembre : elles restent vides.
    return Resultat(
        REPONSE,
        [Source(r, t, posee, None, None, repondue, "", s) for r, t, posee, repondue, s in SOURCES],
    )


def service_en_panne(question: str) -> Resultat:
    """Remplace repondre() : Mistral ne répond pas."""
    raise ErreurServiceIA("Service d'IA injoignable : ConnectTimeout")


class Lecteur(HTMLParser):
    """Compte les éléments HTML, relève le texte affiché dans <main> et les liens vers le Sénat."""

    def __init__(self) -> None:
        super().__init__()
        self.elements, self.scripts, self.dans_main, self.textes = 0, 0, False, []
        self.liens_du_senat = []

    def handle_starttag(self, tag, attrs):
        self.elements += 1
        self.scripts += tag == "script"
        self.dans_main = self.dans_main or tag == "main"
        adresse = dict(attrs).get("href") or ""
        if tag == "a" and adresse.startswith("https://www.senat.fr/"):
            self.liens_du_senat.append(adresse)

    def handle_endtag(self, tag):
        self.dans_main = self.dans_main and tag != "main"

    def handle_data(self, data):
        if self.dans_main and data.strip():
            self.textes += [" ".join(ligne.split()) for ligne in data.splitlines() if ligne.strip()]


def montrer(titre: str, reponse) -> None:
    """Affiche le code, le poids et le texte d'une page."""
    lecteur = Lecteur()
    lecteur.feed(reponse.text)
    print(f"\n=== {titre}")
    print(
        f"HTTP {reponse.status_code}, {len(reponse.content)} octets, "
        f"{lecteur.elements} éléments, {lecteur.scripts} script"
    )
    print("\n".join(lecteur.textes))


# Le compte vient de la base : il est remplacé ici.
application.compte_connecte = lambda request: (1, "camille.martin@exemple.fr", "utilisateur")
# La même adresse que pour la mesure du 11 décembre : elle est écrite dans la page, donc elle pèse.
client = TestClient(application.app, base_url="http://127.0.0.1:8042")

montrer("GET /reponses", client.get("/reponses"))
application.repondre = fausse_reponse
montrer(f"POST /reponses · {QUESTION}", client.post("/reponses", data={"question": QUESTION}))
montrer(f"POST /reponses · {HORS_SUJET}", client.post("/reponses", data={"question": HORS_SUJET}))
application.repondre = service_en_panne
montrer("POST /reponses · Mistral en panne", client.post("/reponses", data={"question": QUESTION}))

# La limite : dix-sept questions de plus font vingt. La suivante est refusée.
application.repondre = fausse_reponse
codes = [client.post("/reponses", data={"question": QUESTION}).status_code for _ in range(17)]
print(f"\nLes 17 questions suivantes : {codes.count(200)} fois HTTP 200")


def mistral_ne_doit_pas_etre_appele(question: str) -> Resultat:
    """Remplace repondre() : le script s'arrête en erreur si la question refusée part quand même."""
    raise AssertionError("repondre() a été appelée")


application.repondre = mistral_ne_doit_pas_etre_appele
montrer("POST /reponses · la 21e question", client.post("/reponses", data={"question": QUESTION}))
print(f"\nstyle.css : {len(client.get('/static/style.css').content)} octets")

# Le lien de chaque source (partie 10). La base est simulée : elle rend les cinq questions
# sans adresse, comme la vraie. lire_les_sources() est la vraie fonction.
lignes = [(r, t, posee, None, "", repondue, "") for r, t, posee, repondue, _ in SOURCES]
curseur = SimpleNamespace(fetchall=lambda: lignes)
base = SimpleNamespace(execute=lambda requete, parametres: curseur)
commande_repondre.connexion = lambda: nullcontext(base)
sources = commande_repondre.lire_les_sources({r: s for r, _, _, _, s in SOURCES})
application.repondre = lambda question: Resultat(REPONSE, sources)
# Un autre compte : le premier a atteint sa limite.
application.compte_connecte = lambda request: (2, "alex.petit@exemple.fr", "utilisateur")
reponse = client.post("/reponses", data={"question": QUESTION})
lecteur = Lecteur()
lecteur.feed(reponse.text)
print("\n=== POST /reponses · le lien des sources")
print(f"HTTP {reponse.status_code}, {len(reponse.content)} octets, {lecteur.elements} éléments")
print("\n".join(texte for texte in lecteur.textes if texte.startswith("Lire SEQ")))
print("\n".join(lecteur.liens_du_senat))
