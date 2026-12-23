"""La limite de la page « Interroger les réponses » : 20 questions par heure et par compte.

Pourquoi : chaque question part chez Mistral et se paie. Sans limite, un compte
pourrait en envoyer des milliers, même sans le vouloir (docs/securite-owasp.md, API4).

La règle, pour un compte : une question est comptée avant de partir chez Mistral.
Quand 20 questions ont été comptées dans l'heure qui précède, la suivante est
refusée. Une question refusée n'est pas comptée. Une question comptée le reste
même si Mistral tombe en panne : l'appel a pu être payé.

Comme pour le blocage des connexions (commun/blocage.py), le compteur vit dans la
mémoire du service : pas de table, pas de dépendance en plus. La limite assumée :
il repart de zéro quand le service redémarre.
"""

import threading
from datetime import UTC, datetime, timedelta

# Vingt questions suffisent pour chercher une réponse, même en reformulant plusieurs fois.
# À 0,0008 $ la question au plus (docs/service-ia.md), un compte coûte moins de 2 centimes
# de dollar par heure.
QUESTIONS_PAR_HEURE = 20
UNE_HEURE = timedelta(hours=1)

# Une ligne par question comptée : le numéro du compte, et l'heure.
questions: list[tuple[int, datetime]] = []

# FastAPI sert plusieurs requêtes en même temps : le verrou n'en laisse compter qu'une à la fois.
verrou = threading.Lock()


def maintenant() -> datetime:
    """L'heure qu'il est. Une fonction à part : les tests la remplacent pour avancer l'heure."""
    return datetime.now(UTC)


def compter_une_question(compte: int) -> bool:
    """Compte une question de plus pour ce compte. Rend False si elle est refusée."""
    with verrou:
        heure = maintenant()
        # D'abord, oublier les questions de plus d'une heure, de tous les comptes.
        questions[:] = [(c, posee) for c, posee in questions if heure - posee < UNE_HEURE]
        if sum(c == compte for c, _ in questions) >= QUESTIONS_PAR_HEURE:
            return False
        questions.append((compte, heure))
        return True
