"""Tests de la connexion à la base : l'adresse vient de l'environnement, avec un délai."""

import pytest

from commun import base_de_donnees


def test_la_connexion_lit_l_adresse_et_abandonne_apres_3_secondes(monkeypatch):
    appels = []
    monkeypatch.setenv("DATABASE_URL", "postgresql://essai")
    monkeypatch.setattr(
        base_de_donnees.psycopg, "connect", lambda url, **reglages: appels.append((url, reglages))
    )
    base_de_donnees.connexion()
    assert appels == [("postgresql://essai", {"connect_timeout": 3})]


def test_la_connexion_sans_adresse_echoue(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(KeyError):
        base_de_donnees.connexion()
