"""Bloc 2 — Vérifier l'accès au service d'IA : la clé est acceptée, et le modèle est servi en Europe.

Lancement :  uv run --env-file .env python -m bloc2_service_ia.verifier_l_acces

La commande demande au point d'accès européen la liste de ses modèles, avec la
clé. Elle ne coûte rien : aucune question n'est envoyée. Elle répond :
- « Accès vérifié » si la clé est acceptée et si mistral-small-2603 et le
  modèle d'embeddings mistral-embed-2312 sont dans la liste (la documentation
  de Mistral prévient que les modèles servis varient d'une région à l'autre) ;
- sinon, l'erreur, et le code de sortie 1.

C'est la première commande à lancer après avoir créé ou changé la clé (C8.1).
"""

import logging
import os
import sys

import requests

from bloc2_service_ia import configuration
from bloc2_service_ia.client_mistral import ErreurServiceIA, verifier_le_code
from commun.journal import configurer_le_journal

log = logging.getLogger("verifier_l_acces")


def lire_les_modeles(cle: str) -> list[str]:
    """Tous les noms des modèles servis par le point d'accès européen, pour cette clé."""
    try:
        reponse = requests.get(
            configuration.ADRESSE_DES_MODELES,
            headers={"Authorization": f"Bearer {cle}"},
            timeout=configuration.DELAI_MAX_EN_SECONDES,
        )
    except requests.RequestException as erreur:
        raise ErreurServiceIA(f"Service d'IA injoignable : {type(erreur).__name__}") from erreur
    verifier_le_code(reponse.status_code)
    # Chaque modèle a un nom (« id ») et parfois d'autres noms (« aliases ») :
    # « mistral-small-latest » peut désigner mistral-small-2603. On garde tous les noms.
    try:
        noms = []
        for modele in reponse.json()["data"]:
            noms.append(modele["id"])
            noms.extend(modele.get("aliases") or [])
        return noms
    except (ValueError, KeyError, TypeError, AttributeError) as erreur:
        raise ErreurServiceIA("Service d'IA : liste des modèles illisible") from erreur


def verifier_l_acces() -> None:
    """Lève ErreurServiceIA si la clé manque, est refusée, ou si le modèle n'est pas servi."""
    cle = os.environ.get("MISTRAL_API_KEY", "")
    if not cle:
        raise ErreurServiceIA("La variable MISTRAL_API_KEY est vide : voir docs/service-ia.md")
    modeles = lire_les_modeles(cle)
    for modele in [configuration.MODELE, configuration.MODELE_D_EMBEDDINGS]:
        if modele not in modeles:
            raise ErreurServiceIA(
                f"{modele} n'est pas servi par {configuration.ADRESSE_DES_MODELES}"
            )
    log.info(
        "Accès vérifié : clé acceptée, %s et %s servis par %s (%s modèles)",
        configuration.MODELE,
        configuration.MODELE_D_EMBEDDINGS,
        configuration.ADRESSE_DES_MODELES,
        len(modeles),
    )


def main() -> None:
    """Vérifie l'accès ; en cas d'échec, écrit l'erreur et sort avec le code 1."""
    configurer_le_journal()
    try:
        verifier_l_acces()
    except ErreurServiceIA as erreur:
        log.error("%s", erreur)
        sys.exit(1)


if __name__ == "__main__":
    main()
