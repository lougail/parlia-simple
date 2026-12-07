"""La connexion à PostgreSQL, utilisée par les trois blocs.

L'adresse de la base est lue dans la variable d'environnement DATABASE_URL,
jamais écrite dans le code : elle contient le mot de passe.
"""

import os

import psycopg


def connexion() -> psycopg.Connection:
    """Ouvre une connexion à la base.

    S'utilise avec « with » : à la fin du bloc, les changements sont
    enregistrés (commit), ou annulés si une erreur est arrivée.
    """
    return psycopg.connect(os.environ["DATABASE_URL"])
