"""Le blocage des connexions : cinq mots de passe faux d'affilée, quinze minutes d'attente.

Pourquoi : sans lui, un programme peut essayer des milliers de mots de passe
sur POST /token (les deux API) ou sur POST /connexion (l'application), jusqu'à
tomber sur le bon. L'OWASP demande de limiter ces essais
(docs/securite-owasp.md, API2 et A07).

La règle, pour un identifiant (le nom du compte de service, ou l'email) :
1. chaque échec est compté ;
2. au cinquième échec d'affilée, l'identifiant est bloqué 15 minutes : tout
   essai est refusé, même avec le bon mot de passe ;
3. une connexion réussie avant le cinquième échec remet le compteur à zéro ;
4. 15 minutes après le dernier échec, il ne compte plus.

Seuls les échecs comptent. Un client qui donne le bon mot de passe à chaque
appel, comme l'application quand elle demande un jeton à l'API du modèle, ne
peut donc pas se bloquer lui-même. Le revers : chacun de ses succès remet le
compteur du compte de service à zéro (docs/securite-owasp.md, les limites).

Le compteur vit dans la mémoire du service : pas de table, pas de dépendance
en plus, et l'API du modèle n'a pas besoin de l'adresse de la base. La limite
assumée : il repart de zéro quand le service redémarre, et chaque service a
le sien.

La mémoire ne garde pas l'identifiant, mais son empreinte SHA-256 : aucun
email n'y reste, et un identifiant très long n'y prend pas plus de place.
Une empreinte de plus de 15 minutes quitte la mémoire à l'échec suivant.
"""

import hashlib
import logging
import math
import threading
from datetime import UTC, datetime, timedelta

log = logging.getLogger("blocage")

ECHECS_AVANT_BLOCAGE = 5
DUREE_DU_BLOCAGE = timedelta(minutes=15)

# Pour chaque empreinte d'identifiant : le nombre d'échecs d'affilée, et l'heure du dernier.
echecs: dict[str, tuple[int, datetime]] = {}

# FastAPI sert plusieurs requêtes en même temps, chacune dans son fil d'exécution.
# Le verrou n'en laisse passer qu'une à la fois dans le compteur.
verrou = threading.Lock()


def maintenant() -> datetime:
    """L'heure qu'il est. Une fonction à part : les tests la remplacent pour avancer l'heure."""
    return datetime.now(UTC)


def empreinte(identifiant: str) -> str:
    """Transforme l'identifiant en 64 caractères, d'où on ne peut pas le relire."""
    return hashlib.sha256(identifiant.encode()).hexdigest()


def secondes_a_attendre(identifiant: str) -> int:
    """Rend 0 si l'identifiant peut essayer, sinon le nombre de secondes de blocage qui restent."""
    with verrou:
        suivi = echecs.get(empreinte(identifiant))
    if suivi is None:
        return 0
    nombre, dernier_echec = suivi
    reste = (dernier_echec + DUREE_DU_BLOCAGE - maintenant()).total_seconds()
    if nombre < ECHECS_AVANT_BLOCAGE or reste <= 0:
        return 0
    return math.ceil(reste)  # arrondi à la seconde du dessus : jamais 0 pendant le blocage


def noter_un_echec(identifiant: str) -> None:
    """Compte un échec de plus. Au cinquième, le journal dit que l'identifiant est bloqué."""
    heure = maintenant()
    cle = empreinte(identifiant)
    with verrou:
        # D'abord, oublier les échecs de plus de 15 minutes : la mémoire ne grossit pas sans fin.
        for cle_connue, (_, dernier_echec) in list(echecs.items()):
            if heure - dernier_echec >= DUREE_DU_BLOCAGE:
                del echecs[cle_connue]
        nombre = echecs.get(cle, (0, heure))[0] + 1
        echecs[cle] = (nombre, heure)
    if nombre == ECHECS_AVANT_BLOCAGE:
        # Ni l'identifiant ni son empreinte : seulement le fait qu'un blocage commence.
        log.warning(
            "Identifiant bloqué pour %s minutes après %s échecs d'affilée",
            int(DUREE_DU_BLOCAGE.total_seconds() // 60),
            ECHECS_AVANT_BLOCAGE,
        )


def noter_un_succes(identifiant: str) -> None:
    """Remet le compteur de l'identifiant à zéro."""
    with verrou:
        echecs.pop(empreinte(identifiant), None)
