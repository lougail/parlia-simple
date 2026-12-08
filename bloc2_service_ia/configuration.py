"""Bloc 2 — La configuration du service d'IA : où l'appeler, quel modèle, quelle consigne, quel prix.

Tous les réglages du service sont ici, à un seul endroit, pour qu'on puisse les
lire et les expliquer d'un coup d'œil (critère C8.2 : le service est configuré
pour répondre au besoin et aux contraintes du projet).

Le besoin : proposer un des 24 portefeuilles de perimetres.csv pour une question
écrite. Les contraintes, et le réglage qui y répond :

- traiter les questions en Europe : le point d'accès européen api.eu.mistral.ai ;
- toujours la même réponse pour la même question : température 0, et le mode de
  réflexion coupé (reasoning_effort « none ») ;
- une réponse qu'un programme sait lire, et jamais hors de la liste : un schéma
  JSON strict, dont la seule valeur permise est un des 24 portefeuilles ;
- un modèle figé : mistral-small-2603, et non « mistral-small-latest », qui
  peut changer de version sans prévenir.

Les sources, lues le 8 décembre 2026 sur docs.mistral.ai : la fiche du modèle
(models/mistral-small-4-0-26-03), l'inférence régionale (inference/regional-inference),
les sorties structurées (inference/conversations/structured-output/custom) et la
réflexion (inference/conversations/reasoning).
"""

import csv
from pathlib import Path

DOSSIER = Path(__file__).parent
RACINE = DOSSIER.parent  # la racine du projet

# Le point d'accès européen de Mistral : la requête est traitée dans l'Union
# européenne (et les pays de l'AELE). L'adresse générale, api.mistral.ai, ne
# s'engage sur aucun lieu.
ADRESSE = "https://api.eu.mistral.ai/v1/chat/completions"

# La liste des modèles servis par ce point d'accès : verifier_l_acces.py s'en sert
# pour vérifier la clé, et que le modèle est bien servi en Europe.
ADRESSE_DES_MODELES = "https://api.eu.mistral.ai/v1/models"

# Mistral Small 4, version 26.03, sous son nom figé.
MODELE = "mistral-small-2603"

# 0 : le modèle prend toujours le mot le plus probable. La même question reçoit
# (presque toujours) la même réponse.
TEMPERATURE = 0

# Mistral Small 4 peut « réfléchir » avant de répondre, en écrivant des jetons
# qu'on paie. Pour choisir dans une liste, on coupe cette réflexion.
REFLEXION = "none"

# La réponse attendue tient en quelques jetons : {"portefeuille": "..."}.
JETONS_MAX_EN_SORTIE = 50

# Au-delà de 30 secondes sans réponse, on abandonne cette question.
DELAI_MAX_EN_SECONDES = 30

# Après un refus pour trop de requêtes (429), on attend, puis on réessaie une fois.
ATTENTE_APRES_429_EN_SECONDES = 10

# La consigne : un fichier texte versionné. Si un mot change, on crée
# consigne-v2.txt et on refait la mesure : chaque proposition garde le nom du
# fichier qui l'a produite.
FICHIER_CONSIGNE = DOSSIER / "consigne-v1.txt"
VERSION_CONSIGNE = FICHIER_CONSIGNE.stem  # « consigne-v1 »

# Le prix public de Mistral Small 4, en dollars par million de jetons (fiche du
# modèle : 0,15 $ en entrée et 0,60 $ en sortie), plus 10 % pour le point
# d'accès européen (page « Regional inference »).
PRIX_ENTREE_PAR_MILLION = 0.15 * 1.1
PRIX_SORTIE_PAR_MILLION = 0.60 * 1.1

# La liste fermée des portefeuilles : la même que celle du modèle maison (bloc 1).
FICHIER_PERIMETRES = RACINE / "bloc1_donnees" / "perimetres.csv"


def lire_les_portefeuilles(chemin: Path = FICHIER_PERIMETRES) -> list[str]:
    """Les portefeuilles de perimetres.csv, sans doublon, dans l'ordre alphabétique."""
    with chemin.open(encoding="utf-8") as fichier:
        lignes = csv.DictReader(fichier, delimiter=";")
        return sorted({ligne["perimetre"] for ligne in lignes})


def lire_la_consigne(chemin: Path = FICHIER_CONSIGNE) -> str:
    """Le texte de la consigne, envoyé au service avant chaque question."""
    return chemin.read_text(encoding="utf-8").strip()


def format_de_reponse(portefeuilles: list[str]) -> dict:
    """Le schéma JSON imposé à la réponse : un seul champ, dont la valeur est dans la liste.

    « strict » demande au service de suivre le schéma à la lettre. On vérifie
    quand même chaque réponse : un service peut se tromper, ou changer.
    """
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "portefeuille",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {"portefeuille": {"type": "string", "enum": portefeuilles}},
                "required": ["portefeuille"],
                "additionalProperties": False,
            },
        },
    }


def cout_estime(jetons_entree: int, jetons_sortie: int) -> float:
    """Le coût en dollars, d'après les jetons comptés par Mistral et le prix public."""
    return (
        jetons_entree * PRIX_ENTREE_PAR_MILLION + jetons_sortie * PRIX_SORTIE_PAR_MILLION
    ) / 1_000_000
