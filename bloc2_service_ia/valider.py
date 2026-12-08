"""Bloc 2 — Valider ou refuser, une à une, les propositions du service d'IA.

Lancement :  uv run --env-file .env python -m bloc2_service_ia.valider

Pour chaque proposition « à valider », la commande affiche la référence, le
titre de la question et le portefeuille proposé, puis attend une lettre :
v pour valider, r pour refuser, Entrée pour passer, q pour quitter.
La décision est rangée tout de suite dans la table proposition_service_ia.

Le journal ne garde que la référence et la décision, pas le titre.
"""

import logging
from collections.abc import Callable

from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("valider")

REQUETE_A_VALIDER = """
    SELECT p.id, p.reference, q.titre, p.portefeuille
    FROM proposition_service_ia AS p
    JOIN question AS q ON q.reference = p.reference
    WHERE p.statut = 'à valider'
    ORDER BY p.id
"""

REQUETE_DECIDER = """
    UPDATE proposition_service_ia SET statut = %s, decide_le = now() WHERE id = %s
"""

# La lettre tapée, et le statut qu'elle donne.
DECISIONS = {"v": "validée", "r": "refusée"}


def lire_les_propositions_a_valider() -> list[tuple[int, str, str, str]]:
    """Les propositions au statut « à valider » : identifiant, référence, titre, portefeuille."""
    with connexion() as conn:
        return conn.execute(REQUETE_A_VALIDER).fetchall()


def enregistrer_la_decision(identifiant: int, statut: str) -> None:
    """Range « validée » ou « refusée » pour une proposition, avec l'heure de la décision."""
    if statut not in DECISIONS.values():
        raise ValueError(f"Statut inconnu : {statut}")
    with connexion() as conn:
        conn.execute(REQUETE_DECIDER, (statut, identifiant))


def valider(demander: Callable[[str], str] = input) -> dict[str, int]:
    """Pose la question pour chaque proposition, et compte les décisions.

    demander est la fonction qui lit la réponse au clavier : input, ou une
    fausse fonction dans les tests.
    """
    comptes = {"validée": 0, "refusée": 0, "passée": 0}
    for identifiant, reference, titre, portefeuille in lire_les_propositions_a_valider():
        lettre = demander(
            f"\n{reference} · {titre}\nProposition : {portefeuille}\n"
            "v = valider, r = refuser, Entrée = passer, q = quitter : "
        )
        lettre = lettre.strip().lower()
        if lettre == "q":
            break
        if lettre in DECISIONS:
            enregistrer_la_decision(identifiant, DECISIONS[lettre])
            comptes[DECISIONS[lettre]] += 1
            log.info("%s : %s", reference, DECISIONS[lettre])
        else:
            comptes["passée"] += 1
    return comptes


def main() -> None:
    """Lance la validation au clavier, puis écrit le compte des décisions."""
    configurer_le_journal()
    log.info("Décisions : %s", valider())


if __name__ == "__main__":
    main()
