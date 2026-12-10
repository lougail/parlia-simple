"""Le blocage des connexions : cinq mots de passe faux d'affilée, quinze minutes d'attente.

Pourquoi : sans lui, un programme peut essayer des milliers de mots de passe
sur POST /token (les deux API) ou sur POST /connexion (l'application), jusqu'à
tomber sur le bon. L'OWASP, la référence en sécurité web, demande de
limiter ces essais (docs/securite-owasp.md, API2 et A07).

Ce qui est compté : les essais d'un couple, l'adresse de l'appelant et
l'identifiant qu'il essaie (le nom du compte de service, ou l'email). Avec
l'adresse dans le couple, un intrus ne bloque que lui-même : ses mots de passe
faux n'empêchent ni la vraie personne ni l'application, qui appellent depuis
une autre adresse, de se connecter.

La règle, pour un couple :
1. chaque essai est compté avant que le mot de passe soit vérifié ;
2. un mot de passe juste remet le compteur à zéro ;
3. après cinq essais faux d'affilée, le couple est bloqué 15 minutes : tout
   essai est refusé sans être vérifié, même avec le bon mot de passe ;
4. 15 minutes après le dernier essai compté, tout est oublié.

Pourquoi compter avant de vérifier : vérifier un mot de passe prend du temps
(bcrypt). Si on comptait après, cent essais envoyés au même instant
passeraient tous le contrôle avant que le premier échec soit compté.

Le compteur vit dans la mémoire du service : pas de table, pas de dépendance
en plus, et l'API du modèle n'a pas besoin de l'adresse de la base. La limite
assumée : il repart de zéro quand le service redémarre, et chaque service a
le sien.

La mémoire ne garde ni l'adresse ni l'identifiant, mais l'empreinte SHA-256
du couple : aucun email n'y reste, et un identifiant très long n'y prend pas
plus de place. Elle garde 10 000 couples au plus. Quand elle est pleine,
elle oublie d'abord les essais périmés, puis le plus ancien essai non
bloqué. Elle n'oublie jamais un blocage en cours : sinon un intrus ferait
oublier le sien en essayant 10 000 identifiants inventés. Si elle ne tient
que des blocages en cours, le nouveau couple est refusé (429).
"""

import hashlib
import logging
import math
import threading
from datetime import UTC, datetime, timedelta

log = logging.getLogger("blocage")

ECHECS_AVANT_BLOCAGE = 5
DUREE_DU_BLOCAGE = timedelta(minutes=15)
COUPLES_AU_PLUS = 10_000

# Pour chaque empreinte de couple : le nombre d'essais comptés, et l'heure du dernier.
essais: dict[str, tuple[int, datetime]] = {}

# FastAPI sert plusieurs requêtes en même temps, chacune dans son fil d'exécution.
# Le verrou n'en laisse passer qu'une à la fois dans le compteur.
verrou = threading.Lock()


def maintenant() -> datetime:
    """L'heure qu'il est. Une fonction à part : les tests la remplacent pour avancer l'heure."""
    return datetime.now(UTC)


def empreinte(adresse: str, identifiant: str) -> str:
    """Transforme le couple en 64 caractères, d'où on ne peut relire ni l'adresse ni l'identifiant."""
    # Une adresse ne contient pas de retour à la ligne : deux couples ne se confondent pas.
    return hashlib.sha256(f"{adresse}\n{identifiant}".encode()).hexdigest()


def compter_un_essai(adresse: str, identifiant: str) -> int:
    """Compte un essai de plus pour ce couple, avant la vérification du mot de passe.

    Rend 0 quand l'essai peut continuer. Quand le couple est bloqué, ou quand
    la mémoire ne tient que des blocages en cours et que le couple est
    nouveau, l'essai n'est pas compté, et la fonction rend le nombre de
    secondes à attendre.
    Le contrôle et le comptage se font sous le même verrou : entre les deux,
    aucune autre requête ne peut passer.
    """
    cle = empreinte(adresse, identifiant)
    with verrou:
        heure = maintenant()
        # D'abord, oublier les essais de plus de 15 minutes.
        for cle_connue, (_, essai_connu) in list(essais.items()):
            if heure - essai_connu >= DUREE_DU_BLOCAGE:
                del essais[cle_connue]
        nombre, dernier_essai = essais.get(cle, (0, heure))
        if nombre >= ECHECS_AVANT_BLOCAGE:
            reste = (dernier_essai + DUREE_DU_BLOCAGE - heure).total_seconds()
            return math.ceil(reste)  # arrondi à la seconde du dessus : jamais 0 pendant le blocage
        if cle not in essais and len(essais) >= COUPLES_AU_PLUS:
            # La mémoire est pleine, même sans les essais périmés : on oublie le plus
            # ancien essai qui n'est pas bloqué. Un blocage en cours n'est jamais oublié.
            non_bloques = [c for c, (n, _) in essais.items() if n < ECHECS_AVANT_BLOCAGE]
            if non_bloques:
                del essais[min(non_bloques, key=lambda c: essais[c][1])]
            else:
                # Que des blocages en cours : le nouveau couple attend la fin du plus ancien.
                plus_ancien = min(essai_connu for _, essai_connu in essais.values())
                log.warning("Essai refusé : la mémoire du blocage est pleine")
                return math.ceil((plus_ancien + DUREE_DU_BLOCAGE - heure).total_seconds())
        essais[cle] = (nombre + 1, heure)
    return 0


def noter_un_echec(adresse: str, identifiant: str) -> None:
    """Après un mot de passe faux : au cinquième essai, le journal dit que le blocage commence.

    Des essais vérifiés au même instant peuvent écrire cette ligne chacun.
    """
    with verrou:
        nombre = essais.get(empreinte(adresse, identifiant), (0, None))[0]
    if nombre == ECHECS_AVANT_BLOCAGE:
        # Ni l'adresse, ni l'identifiant, ni leur empreinte : seulement le fait qu'un blocage commence.
        log.warning(
            "Identifiant bloqué pour %s minutes après %s échecs d'affilée",
            int(DUREE_DU_BLOCAGE.total_seconds() // 60),
            ECHECS_AVANT_BLOCAGE,
        )


def noter_un_succes(adresse: str, identifiant: str) -> None:
    """Après un mot de passe juste : remet le compteur de ce couple, et de lui seul, à zéro."""
    with verrou:
        essais.pop(empreinte(adresse, identifiant), None)
