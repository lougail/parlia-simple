"""Bloc 2 — La configuration du service d'IA : où l'appeler, quel modèle, quelle consigne, quel prix.

Tous les réglages du service sont ici, à un seul endroit, pour qu'on puisse les
lire et les expliquer d'un coup d'œil (critère C8.2 : le service est configuré
pour répondre au besoin et aux contraintes du projet).

Le besoin : proposer un des 24 périmètres de perimetres.csv pour une question
écrite. Les contraintes, et le réglage qui y répond :

- traiter les questions en Europe : le point d'accès européen api.eu.mistral.ai ;
- toujours la même réponse pour la même question : température 0, et le mode de
  réflexion coupé (reasoning_effort « none ») ;
- une réponse qu'un programme sait lire, et jamais hors de la liste : un schéma
  JSON strict, dont la seule valeur permise est un des 24 périmètres ;
- un modèle figé : mistral-small-2603, et non « mistral-small-latest », qui
  peut changer de version sans prévenir.

Un second besoin, en fin de fichier : répondre à une question à partir des
réponses déjà publiées par les ministres (repondre.py). Ses réglages disent
combien de sources envoyer, à partir de quel score une question est assez
proche, et où couper les extraits.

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

# La réponse attendue tient en quelques jetons : {"perimetre": "..."}.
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

# --- Les embeddings : le sens d'un texte, en 1 024 nombres (repondre.py) ---
#
# Mistral transforme un texte en vecteur : une liste de 1 024 nombres. Deux
# textes de sens proche ont des vecteurs proches, même sans mot commun. Sources,
# lues le 10 décembre 2026 : la page « Text Embeddings »
# (docs.mistral.ai/inference/embeddings/text-embeddings), la fiche du modèle
# (docs.mistral.ai/models/mistral-embed-23-12) et la référence de l'API
# (docs.mistral.ai/api/endpoint/embeddings).

# Le même point d'accès européen que pour les réponses. La documentation ne dit
# pas quels modèles chaque région sert : verifier_l_acces.py vérifie que celui-ci
# est dans la liste avant le premier calcul.
ADRESSE_DES_EMBEDDINGS = "https://api.eu.mistral.ai/v1/embeddings"

# Mistral Embed, version 23.12, sous son nom figé (fiche du modèle).
MODELE_D_EMBEDDINGS = "mistral-embed-2312"

# « The mistral-embed model generates embedding vectors of dimension 1024 »
# (page « Text Embeddings »). Chaque nombre est rangé sur 4 octets (float32).
DIMENSION = 1024

# La fiche du modèle annonce 8 000 jetons par texte. Le guide de Mistral sur
# Pinecone (docs.mistral.ai/resources/cookbooks/third_party-pinecone) donne une
# limite de 16 384 jetons par requête ; la référence de l'API n'en donne pas.
# Un texte coupé à 1 500 caractères fait de l'ordre de 400 à 500 jetons, à trois
# ou quatre caractères par jeton (estimation, pas encore mesurée) : 16 textes
# par lot restent sous cette limite.
TAILLE_D_UN_LOT = 16
LONGUEUR_MAX_DU_TEXTE_POUR_LE_VECTEUR = 1500

# 0,10 $ par million de jetons en entrée (fiche du modèle), plus 10 % pour le
# point d'accès européen (page « Regional inference »).
PRIX_EMBEDDINGS_PAR_MILLION = 0.10 * 1.1

# Le prix public de Mistral Small 4, en dollars par million de jetons (fiche du
# modèle : 0,15 $ en entrée et 0,60 $ en sortie), plus 10 % pour le point
# d'accès européen (page « Regional inference »).
PRIX_ENTREE_PAR_MILLION = 0.15 * 1.1
PRIX_SORTIE_PAR_MILLION = 0.60 * 1.1

# La liste fermée des périmètres : la même que celle du modèle maison (bloc 1).
FICHIER_PERIMETRES = RACINE / "bloc1_donnees" / "perimetres.csv"


def lire_les_perimetres(chemin: Path = FICHIER_PERIMETRES) -> list[str]:
    """Les périmètres de perimetres.csv, sans doublon, dans l'ordre alphabétique."""
    with chemin.open(encoding="utf-8") as fichier:
        lignes = csv.DictReader(fichier, delimiter=";")
        return sorted({ligne["perimetre"] for ligne in lignes})


def lire_la_consigne(chemin: Path = FICHIER_CONSIGNE) -> str:
    """Le texte de la consigne, envoyé au service avant chaque question."""
    return chemin.read_text(encoding="utf-8").strip()


def format_de_reponse(perimetres: list[str]) -> dict:
    """Le schéma JSON imposé à la réponse : un seul champ, dont la valeur est dans la liste.

    « strict » demande au service de suivre le schéma à la lettre. On vérifie
    quand même chaque réponse : un service peut se tromper, ou changer.
    """
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "perimetre",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {"perimetre": {"type": "string", "enum": perimetres}},
                "required": ["perimetre"],
                "additionalProperties": False,
            },
        },
    }


def cout_estime(jetons_entree: int, jetons_sortie: int, modele: str = MODELE) -> float:
    """Le coût en dollars, d'après les jetons comptés par Mistral et le prix public du modèle."""
    # Deux modèles servent : MODELE (les réponses) et MODELE_D_EMBEDDINGS (les vecteurs).
    if modele == MODELE_D_EMBEDDINGS:  # un vecteur se paie à l'entrée seulement
        return jetons_entree * PRIX_EMBEDDINGS_PAR_MILLION / 1_000_000
    return (
        jetons_entree * PRIX_ENTREE_PAR_MILLION + jetons_sortie * PRIX_SORTIE_PAR_MILLION
    ) / 1_000_000


# --- Répondre à une question à partir des réponses déjà publiées (repondre.py) ---

# La consigne de cette commande, à part de celle des périmètres : elle demande
# une réponse en texte, tirée seulement des extraits envoyés.
FICHIER_CONSIGNE_REPONSE = DOSSIER / "consigne-reponse-v1.txt"
VERSION_CONSIGNE_REPONSE = FICHIER_CONSIGNE_REPONSE.stem  # « consigne-reponse-v1 »

# Une réponse de quelques paragraphes, avec ses références : 600 jetons suffisent,
# et bornent le prix d'un appel.
JETONS_MAX_POUR_UNE_REPONSE = 600

# On envoie les 5 questions les plus proches : assez pour croiser plusieurs
# réponses, assez peu pour que le service les lise toutes.
NOMBRE_DE_SOURCES = 5

# En dessous de cette similarité, une question n'est pas assez proche, et on ne
# l'envoie pas. La similarité va de -1 à 1 : 1 pour deux textes de même sens.
# Mesuré le 11 décembre 2026 sur seize questions tapées
# (docs/executions/2026-12-11-recherche-par-embeddings-essais-reels.md) :
# - hors sujet (recette, wifi, football…), la meilleure similarité va de 0,745 à 0,797 ;
# - dans le sujet, les cinquante sources trouvées vont de 0,814 à 0,904.
# 0,81 tombe entre les deux. Il est placé du côté bas exprès : une question
# hors sujet gardée à tort coûte un appel, et Mistral répond qu'il n'a rien
# trouvé ; une vraie question refusée à tort perd sa réponse.
SEUIL_DE_PROXIMITE = 0.81

# Chaque extrait (une question, ou une réponse) est coupé à 1 500 caractères.
# Le message envoyé ne dépasse donc pas 17 000 caractères environ ; sur les
# essais réels, il fait de 3 400 à 3 700 jetons. L'erratum d'une réponse est
# placé avant son texte, pour ne jamais être coupé.
LONGUEUR_MAX_D_UN_EXTRAIT = 1500

# La question tapée est coupée à la même longueur, pour la même raison.
LONGUEUR_MAX_DE_LA_QUESTION = 1500
