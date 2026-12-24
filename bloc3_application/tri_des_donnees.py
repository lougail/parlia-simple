"""Bloc 3 — Le tri des données personnelles de l'application (RGPD).

Deux gestes, décrits dans docs/rgpd.md :

1. chaque vendredi, après la collecte (planification/collecte.sh), effacer
   l'historique des prédictions de plus de 12 mois :
       uv run --env-file .env python -m bloc3_application.tri_des_donnees
2. sur demande de la personne, ou à son départ, effacer son compte. Son
   historique part avec lui (ON DELETE CASCADE, schema_application.sql) :
       uv run --env-file .env python -m bloc3_application.tri_des_donnees --compte nom@exemple.fr

Pourquoi 12 mois : l'historique sert à retrouver une question posée récemment.
Au-delà d'un an, il ne sert plus, et le RGPD demande de ne pas garder une donnée
plus longtemps que son usage. Le journal dit combien de lignes sont parties,
jamais l'email de la personne.
"""

import logging
import sys

from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("tri_des_donnees")

DUREE_EN_MOIS = 12


def effacer_l_historique_ancien(mois: int = DUREE_EN_MOIS) -> int:
    """Efface les prédictions de plus de « mois » mois. Rend le nombre de lignes effacées."""
    if mois < 1:
        raise ValueError("La durée de conservation doit faire au moins un mois")
    with connexion() as conn:
        curseur = conn.execute(
            "DELETE FROM prediction WHERE cree_le < now() - make_interval(months => %s)",
            (mois,),
        )
        return curseur.rowcount


def effacer_un_compte(email: str) -> bool:
    """Efface le compte et tout son historique. Rend False si le compte n'existe pas."""
    with connexion() as conn:
        curseur = conn.execute("DELETE FROM utilisateur WHERE email = %s", (email.lower(),))
        return curseur.rowcount == 1


def main() -> None:
    """Sans argument : le tri de l'historique. Avec « --compte <email> » : effacer ce compte."""
    configurer_le_journal()
    arguments = sys.argv[1:]
    if not arguments:
        log.info("Tri de l'historique : %s prédiction(s) effacée(s)", effacer_l_historique_ancien())
    elif len(arguments) == 2 and arguments[0] == "--compte":
        if effacer_un_compte(arguments[1]):
            log.info("Compte effacé, avec son historique")
        else:
            log.warning("Aucun compte à cet email : rien n'est effacé")
    else:
        sys.exit("Usage : python -m bloc3_application.tri_des_donnees [--compte <email>]")


if __name__ == "__main__":
    main()
