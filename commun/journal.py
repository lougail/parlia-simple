"""Le journal des trois services : une ligne par événement, avec l'heure, le niveau et le nom.

Chaque service (l'API de données, l'API du modèle, l'application) appelle
configurer_le_journal() au démarrage. Le journal s'affiche dans le terminal,
ou dans « docker compose logs ».

La règle : le journal dit ce qui se passe (démarrage, modèle chargé, panne de
la base, appel en erreur, connexion refusée, prédiction faite), jamais ce que
la personne a écrit, ni son email, ni un mot de passe, ni un jeton.
"""

import logging

FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def configurer_le_journal() -> None:
    """Écrit les messages à partir du niveau INFO, au format FORMAT."""
    logging.basicConfig(level=logging.INFO, format=FORMAT)
