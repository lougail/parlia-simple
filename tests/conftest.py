"""Les réglages communs à tous les tests.

Les variables d'environnement sont des valeurs d'essai : aucun vrai secret ici.
"""

import pandas as pd
import pytest


@pytest.fixture(autouse=True)
def variables_d_essai(monkeypatch):
    """Donne à chaque test un secret et un compte de service d'essai."""
    monkeypatch.setenv("JWT_SECRET", "secret-de-test-assez-long-pour-hs256-0123456789")
    monkeypatch.setenv("API_UTILISATEUR", "testeur")
    monkeypatch.setenv("API_MOT_DE_PASSE", "mot-de-passe-de-test")


@pytest.fixture
def petits_exemples() -> pd.DataFrame:
    """Trente-six documents inventés, répartis sur trois périmètres."""
    titres = {
        "Intérieur": [
            "sécurité police gendarmerie commune",
            "police municipale effectifs",
            "gendarmerie brigade fermeture",
            "sécurité routière police",
        ],
        "Culture": [
            "musée patrimoine restauration",
            "théâtre spectacle vivant subvention",
            "patrimoine église rénovation",
            "musée bibliothèque horaires",
        ],
        "Transports": [
            "ligne train TER suppression",
            "route nationale travaux",
            "train gare fermeture ligne",
            "transport autocar scolaire route",
        ],
    }
    lignes = []
    for perimetre, exemples in titres.items():
        for _ in range(3):  # chaque titre recopié trois fois : assez pour apprendre
            lignes += [{"document": t, "perimetre": perimetre} for t in exemples]
    return pd.DataFrame(lignes)
