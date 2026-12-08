"""Bloc 2 — Proposer un portefeuille pour des questions encore sans réponse, à faire valider.

Lancement :  uv run --env-file .env python -m bloc2_service_ia.etiqueter --nombre 10

Le service d'IA propose un portefeuille pour les N questions écrites sans
réponse les plus récentes, qui n'ont pas encore de proposition. Chaque
proposition est rangée dans la table proposition_service_ia, au statut « à
valider ». Une personne la valide ou la refuse ensuite : valider.py.

Un refus ou une réponse hors liste n'est jamais rangé comme une proposition :
il est compté dans le bilan, et la question sera reproposée au passage suivant.

Les propositions validées ne servent pas, pour l'instant, à entraîner le
modèle maison : la mesure « avec ou sans ces étiquettes » est écartée (D50).
"""

import argparse
import logging
import sys

from bloc2_service_ia import configuration
from bloc2_service_ia.client_mistral import (
    ErreurServiceIA,
    ServiceInutilisable,
    bilan,
    proposer_un_portefeuille,
)
from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("etiqueter")

# Les questions écrites sans réponse et sans proposition, les plus récentes d'abord.
REQUETE_QUESTIONS_A_ETIQUETER = """
    SELECT q.reference, q.titre, q.texte
    FROM question AS q
    WHERE q.nature = 'QE'
      AND q.ministere_reponse_id IS NULL
      AND NOT EXISTS (SELECT 1 FROM proposition_service_ia AS p WHERE p.reference = q.reference)
    ORDER BY q.date_publication DESC NULLS LAST, q.reference
    LIMIT %s
"""

# Le statut « à valider » et la date sont mis par la base (valeurs par défaut).
REQUETE_RANGER = """
    INSERT INTO proposition_service_ia (reference, portefeuille, modele, version_consigne)
    VALUES (%s, %s, %s, %s)
"""


def lire_les_questions_a_etiqueter(nombre: int) -> list[tuple[str, str, str | None]]:
    """Les N questions à étiqueter : référence, titre, texte."""
    with connexion() as conn:
        return conn.execute(REQUETE_QUESTIONS_A_ETIQUETER, (nombre,)).fetchall()


def ranger_la_proposition(reference: str, portefeuille: str) -> None:
    """Range une proposition au statut « à valider », avec le modèle et la consigne utilisés."""
    with connexion() as conn:
        conn.execute(
            REQUETE_RANGER,
            (reference, portefeuille, configuration.MODELE, configuration.VERSION_CONSIGNE),
        )


def etiqueter(nombre: int) -> dict:
    """Propose un portefeuille pour N questions, range les étiquettes, et rend le bilan."""
    reponses, erreurs = [], 0
    for reference, titre, texte in lire_les_questions_a_etiqueter(nombre):
        try:
            reponse = proposer_un_portefeuille(titre, texte, commande="etiqueter")
        except ServiceInutilisable:
            raise
        except ErreurServiceIA as erreur:
            log.warning("%s : %s", reference, erreur)
            erreurs += 1
            continue
        reponses.append(reponse)
        if reponse.portefeuille is not None:  # seule une étiquette de la liste est rangée
            ranger_la_proposition(reference, reponse.portefeuille)
        else:
            log.warning("%s : %s, rien n'est rangé", reference, reponse.statut)
    return bilan(reponses, erreurs)


def main() -> None:
    """Lit le nombre de questions, étiquette, et écrit le bilan du passage."""
    configurer_le_journal()
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--nombre", type=int, default=10)
    arguments = options.parse_args()
    try:
        resultat = etiqueter(arguments.nombre)
    except ServiceInutilisable as erreur:
        log.error("%s", erreur)
        sys.exit(1)
    log.info("Bilan du passage : %s", resultat)


if __name__ == "__main__":
    main()
