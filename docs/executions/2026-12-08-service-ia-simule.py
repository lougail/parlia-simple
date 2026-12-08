"""Essai de bout en bout des commandes du service d'IA, contre une API de Mistral simulée.

Lancement, sur une base jetable remplie par la collecte :
    DATABASE_URL=... PYTHONPATH=. uv run python docs/executions/2026-12-08-service-ia-simule.py mesurer
    DATABASE_URL=... PYTHONPATH=. uv run python docs/executions/2026-12-08-service-ia-simule.py etiqueter

Rien ne part chez Mistral : requests.post est remplacé par une fausse API, et
la clé est une valeur d'essai. La fausse API connaît la bonne réponse (le
portefeuille du ministère qui a répondu) et la donne, sauf à dessein : un 429
au premier appel, une réponse hors liste, un refus, une erreur 503, et un
mauvais portefeuille tous les cinq appels. Les chiffres de la mesure ne disent
donc rien du vrai service : l'essai montre seulement que la chaîne tourne.
"""

import json
import os
import sys

from bloc2_service_ia import client_mistral, etiqueter, mesurer


class FausseReponseHTTP:
    """Une réponse HTTP inventée."""

    def __init__(self, statut: int, corps: dict) -> None:
        self.status_code = statut
        self.corps = corps

    def json(self) -> dict:
        return self.corps


class FausseAPI:
    """Imite l'API de Mistral, avec les pannes décrites plus haut."""

    def __init__(self, bonnes: dict[str, str]) -> None:
        self.bonnes = bonnes  # le titre → le bon portefeuille
        self.appels = 0

    def post(self, adresse: str, **options) -> FausseReponseHTTP:
        self.appels += 1
        message = options["json"]["messages"][1]["content"]
        titre = message.split("\n")[0].removeprefix("Titre : ")
        portefeuille = self.bonnes.get(titre, "Intérieur")
        if self.appels % 5 == 0:
            portefeuille = "Travail et solidarités"
        contenu = json.dumps({"portefeuille": portefeuille}, ensure_ascii=False)
        if self.appels == 1:
            return FausseReponseHTTP(429, {})
        if self.appels == 2:
            contenu = json.dumps({"portefeuille": "Ministère de la Magie"}, ensure_ascii=False)
        if self.appels == 3:
            contenu = "Je ne peux pas choisir."
        if self.appels == 7:
            return FausseReponseHTTP(503, {})
        corps = {
            "id": f"simule-{self.appels}",
            "usage": {"prompt_tokens": 1400 + len(message) // 4, "completion_tokens": 12},
            "choices": [{"message": {"content": contenu}}],
        }
        return FausseReponseHTTP(200, corps)


def main() -> None:
    os.environ["MISTRAL_API_KEY"] = "cle-simulee"
    client_mistral.time.sleep = lambda secondes: None  # pas d'attente réelle après le 429
    questions = mesurer.lire_les_questions_repondues()
    api = FausseAPI(dict(zip(questions["titre"], questions["perimetre"])))
    client_mistral.requests.post = api.post
    commande = sys.argv.pop(1)
    if commande == "mesurer":
        mesurer.main()
    else:
        etiqueter.main()


if __name__ == "__main__":
    main()
