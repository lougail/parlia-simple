"""Les réglages communs à tous les tests.

Les variables d'environnement sont des valeurs d'essai : aucun vrai secret ici.
"""

from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from commun import blocage, limite_de_questions


@pytest.fixture(autouse=True)
def variables_d_essai(monkeypatch):
    """Donne à chaque test un secret et un compte de service d'essai."""
    monkeypatch.setenv("JWT_SECRET", "secret-de-test-assez-long-pour-hs256-0123456789")
    monkeypatch.setenv("API_UTILISATEUR", "testeur")
    monkeypatch.setenv("API_MOT_DE_PASSE", "mot-de-passe-de-test")


@pytest.fixture(autouse=True)
def aucun_echec_de_connexion():
    """Vide le compteur d'essais avant chaque test : aucun test ne bloque le suivant."""
    blocage.essais.clear()


@pytest.fixture(autouse=True)
def aucune_question_comptee():
    """Vide le compteur de questions avant chaque test, pour la même raison."""
    limite_de_questions.questions.clear()


class FausseHorloge:
    """Une heure que le test avance à la main, sans attendre."""

    def __init__(self) -> None:
        self.heure = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)

    def avancer(self, minutes: int = 0, secondes: int = 0) -> None:
        self.heure += timedelta(minutes=minutes, seconds=secondes)


@pytest.fixture
def horloge(monkeypatch) -> FausseHorloge:
    """Remplace l'heure des deux compteurs, connexions et questions, par une fausse horloge."""
    fausse = FausseHorloge()
    monkeypatch.setattr(blocage, "maintenant", lambda: fausse.heure)
    monkeypatch.setattr(limite_de_questions, "maintenant", lambda: fausse.heure)
    return fausse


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
