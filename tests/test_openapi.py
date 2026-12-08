"""Les schémas OpenAPI gardés dans docs/openapi/ sont ceux que le code produit.

Si une route change, ce test échoue tant que le schéma n'est pas exporté de
nouveau (la commande est dans docs/api.md).
"""

import json
from pathlib import Path

import pytest

from bloc1_donnees.api_donnees import app as api_donnees
from bloc2_modele.api_modele import app as api_modele
from bloc3_application.app import app as application


@pytest.mark.parametrize(
    ("fichier", "app"),
    [("api-donnees", api_donnees), ("api-modele", api_modele), ("application", application)],
)
def test_le_schema_garde_est_celui_du_code(fichier, app):
    chemin = Path(__file__).parent.parent / "docs" / "openapi" / f"{fichier}.json"
    garde = json.loads(chemin.read_text(encoding="utf-8"))
    assert garde == app.openapi()
