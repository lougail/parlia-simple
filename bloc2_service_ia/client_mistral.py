"""Bloc 2 — Appeler le service d'IA de Mistral pour une question, et lire sa réponse.

Une seule fonction sert aux commandes : proposer_un_portefeuille(titre, texte).
Elle prépare la question, l'envoie avec la clé, et rend une Reponse.

Ce qui part chez Mistral : le titre et le texte de la question, publics, sans la
formule d'ouverture ni le nom de l'auteur (D17). Jamais l'auteur, jamais la clé
dans un journal.

La clé est lue dans la variable d'environnement MISTRAL_API_KEY, jamais écrite
dans le code (C8.1 : le service est accessible, avec authentification).

Les erreurs, et ce qu'on en fait :
- 401, 402, 403, 404, ou une autre erreur 4xx : inutile de continuer, chaque
  question échouerait de la même façon (clé fausse ou expirée, crédit épuisé,
  droit manquant, adresse ou modèle inconnu) : ServiceInutilisable ;
- 429 (trop de requêtes) : on attend, puis on réessaie une fois ;
- 5xx, délai dépassé, réseau coupé, réponse illisible : cette question échoue,
  les suivantes sont tentées : ErreurServiceIA.

Le monitorage (C8.3) : chaque appel écrit une ligne dans le journal et dans
resultats/appels-service-ia.csv, avec la durée, les jetons, le coût et le
statut, sans le texte de la question.
"""

import csv
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime

import requests

from bloc2_modele.preparer_texte import CIVILITE, DEBUT_MAX_DE_LA_CIVILITE, retirer_la_formule
from bloc2_service_ia import configuration

log = logging.getLogger("service_ia")

# Dans le dossier resultats/ du projet, ignoré par Git, quel que soit le dossier courant.
FICHIER_DES_APPELS = configuration.RACINE / "resultats" / "appels-service-ia.csv"

# Les petits mots qui peuvent faire partie d'un nom : « Marie-Pierre de La Gontrie ».
PARTICULES = {"de", "du", "des", "d'", "d’", "la", "le"}


class ErreurServiceIA(Exception):
    """Le service n'a pas donné de réponse pour cette question. Les suivantes peuvent marcher."""


class ServiceInutilisable(ErreurServiceIA):
    """Le service refuse tous les appels (clé, crédit, droit, adresse) : on arrête tout."""


@dataclass
class Reponse:
    """Ce que le service a répondu pour une question.

    statut vaut « étiquette » quand la réponse est un des 24 portefeuilles,
    « hors liste » quand c'est un autre mot, « refus » quand on ne lit aucun
    portefeuille. Seule une étiquette remplit le champ portefeuille. Le statut
    « erreur » ne sert qu'au fichier des appels, pour un appel sans réponse.
    """

    statut: str
    portefeuille: str | None
    brut: str  # le texte rendu par le service, tel quel, gardé pour la mesure (D32)
    jetons_entree: int
    jetons_sortie: int
    duree: float  # en secondes
    identifiant: str  # le numéro de la réponse chez Mistral, pour retrouver un appel


def nom_de_l_auteur(texte: str | None) -> str | None:
    """Le nom écrit après la civilité de la formule (« M. Jean Dupont attire… » → « Jean Dupont »).

    On garde les mots qui commencent par une majuscule, et les particules
    (« de », « La »), jusqu'au premier mot en minuscule (« attire ») ou jusqu'à
    une ponctuation (« M. Jean Dupont, sénateur… »). Si le premier mot est une
    particule (« M. le Premier ministre… »), ce n'est pas un nom : on rend None.
    """
    if not texte:
        return None
    civilite = CIVILITE.search(texte, 0, DEBUT_MAX_DE_LA_CIVILITE)
    if civilite is None:
        return None
    mots: list[str] = []
    for mot in texte[civilite.end() :].split()[:6]:
        propre = mot.strip(",;:.()")
        if not propre:
            break
        if propre[0].isupper() or propre in PARTICULES or propre.startswith(("d'", "d’")):
            mots.append(propre)
        else:
            break
        if propre != mot:  # une virgule ou un point ferme le nom
            break
    if not mots or mots[0] in PARTICULES:
        return None
    while mots[-1] in PARTICULES:
        mots.pop()
    return " ".join(mots)


def retirer_le_nom(texte: str, nom: str | None) -> str:
    """Retire du texte le nom de l'auteur, et « M. Dupont » ou « Madame Dupont »."""
    if not nom:
        return texte
    famille = nom.split()[-1]
    formes = [nom] + [f"{civilite} {famille}" for civilite in ("M.", "Mme", "Monsieur", "Madame")]
    for forme in sorted(formes, key=len, reverse=True):  # la plus longue d'abord
        texte = re.sub(rf"(?<!\w){re.escape(forme)}(?!\w)", "", texte)
    return re.sub(r"\s+", " ", texte).strip()


def preparer_le_message(titre: str, texte: str | None) -> str:
    """Le message envoyé au service : le titre, puis le texte sans formule ni nom de l'auteur.

    Un texte qui redit le nom de son auteur plus loin (« Dès lors, M. X… ») le
    perd aussi. Une question sans texte part avec son titre seul.
    """
    texte_prepare = retirer_le_nom(retirer_la_formule(texte), nom_de_l_auteur(texte))
    titre_prepare = retirer_le_nom(titre.strip(), nom_de_l_auteur(texte))
    return f"Titre : {titre_prepare}\nTexte : {texte_prepare or '(pas de texte)'}"


def construire_la_requete(message: str, consigne: str, portefeuilles: list[str]) -> dict:
    """Le corps de la requête, avec les réglages de configuration.py."""
    return {
        "model": configuration.MODELE,
        "temperature": configuration.TEMPERATURE,
        "reasoning_effort": configuration.REFLEXION,
        "max_tokens": configuration.JETONS_MAX_EN_SORTIE,
        "response_format": configuration.format_de_reponse(portefeuilles),
        "messages": [
            {"role": "system", "content": consigne},
            {"role": "user", "content": message},
        ],
    }


def verifier_le_code(code: int) -> None:
    """Lève l'erreur qui correspond à un code HTTP en échec ; ne fait rien pour 200."""
    if code == 200:
        return
    explications = {
        401: "clé absente, fausse ou expirée : en créer une dans la console de Mistral",
        402: "crédit épuisé : en ajouter dans la console de Mistral",
        403: "la clé n'a pas le droit d'utiliser ce modèle ou ce point d'accès",
        404: "adresse ou modèle introuvable : vérifier configuration.py",
        429: "trop de requêtes, même après une attente",
    }
    message = (
        f"Service d'IA : erreur {code}, {explications.get(code, 'voir la console de Mistral')}"
    )
    if 400 <= code < 500 and code != 429:
        raise ServiceInutilisable(message)
    raise ErreurServiceIA(message)


def poster(corps: dict, cle: str) -> requests.Response:
    """Un envoi de la requête, avec la clé dans l'en-tête et un délai maximum."""
    try:
        return requests.post(
            configuration.ADRESSE,
            json=corps,
            headers={"Authorization": f"Bearer {cle}"},
            timeout=configuration.DELAI_MAX_EN_SECONDES,
        )
    except requests.RequestException as erreur:  # délai dépassé, réseau coupé…
        # Le nom de l'erreur seulement : son message peut recopier la requête.
        raise ErreurServiceIA(f"Service d'IA injoignable : {type(erreur).__name__}") from erreur


def envoyer(corps: dict, cle: str) -> tuple[requests.Response, float]:
    """Envoie la requête ; après un 429, attend puis réessaie une seule fois.

    Rend la réponse et la durée de la dernière tentative, en secondes : l'attente
    après un 429 n'est pas comptée.
    """
    debut = time.perf_counter()
    reponse = poster(corps, cle)
    if reponse.status_code == 429:
        log.warning(
            "Service d'IA : 429, nouvel essai dans %s s",
            configuration.ATTENTE_APRES_429_EN_SECONDES,
        )
        time.sleep(configuration.ATTENTE_APRES_429_EN_SECONDES)
        debut = time.perf_counter()
        reponse = poster(corps, cle)
    duree = time.perf_counter() - debut
    verifier_le_code(reponse.status_code)
    return reponse, duree


def lire_le_json(reponse_http: requests.Response) -> dict:
    """Le corps de la réponse, qui doit être un objet JSON."""
    try:
        donnees = reponse_http.json()
    except ValueError as erreur:
        raise ErreurServiceIA("Service d'IA : la réponse n'est pas du JSON") from erreur
    if not isinstance(donnees, dict):
        raise ErreurServiceIA("Service d'IA : la réponse n'est pas un objet JSON")
    return donnees


def classer(contenu: str, portefeuilles: list[str]) -> tuple[str, str | None]:
    """Range la réponse : étiquette, hors liste, ou refus, avec le portefeuille s'il y en a un."""
    try:
        valeur = json.loads(contenu)["portefeuille"]
    except (ValueError, KeyError, TypeError):  # pas du JSON, ou pas le bon champ
        return "refus", None
    if valeur in portefeuilles:
        return "étiquette", valeur
    return "hors liste", None


def lire_la_reponse(donnees: dict, duree: float, portefeuilles: list[str]) -> Reponse:
    """Transforme le JSON rendu par Mistral en Reponse."""
    usage = donnees.get("usage") or {}
    choix = (donnees.get("choices") or [{}])[0]
    if not isinstance(choix, dict):  # une forme inattendue : on ne lit aucun portefeuille
        choix = {}
    contenu = (choix.get("message") or {}).get("content") or ""
    if not isinstance(contenu, str):  # une liste de morceaux : on la garde telle quelle
        contenu = json.dumps(contenu, ensure_ascii=False)
    statut, portefeuille = classer(contenu, portefeuilles)
    return Reponse(
        statut=statut,
        portefeuille=portefeuille,
        brut=contenu,
        jetons_entree=int(usage.get("prompt_tokens") or 0),
        jetons_sortie=int(usage.get("completion_tokens") or 0),
        duree=round(duree, 3),
        identifiant=str(donnees.get("id") or ""),
    )


def noter_l_appel(commande: str, reponse: Reponse) -> None:
    """Journalise un appel : une ligne dans le journal, une ligne dans le fichier des appels.

    Jamais le texte de la question, ni la clé.
    """
    cout = configuration.cout_estime(reponse.jetons_entree, reponse.jetons_sortie)
    log.info(
        "Appel au service d'IA : %s, %.2f s, %s jetons en entrée, %s en sortie, %.6f $, %s",
        reponse.statut,
        reponse.duree,
        reponse.jetons_entree,
        reponse.jetons_sortie,
        cout,
        reponse.identifiant,
    )
    ligne = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "commande": commande,
        "adresse": configuration.ADRESSE,
        "modele": configuration.MODELE,
        "consigne": configuration.VERSION_CONSIGNE,
        "statut": reponse.statut,
        "duree_s": reponse.duree,
        "jetons_entree": reponse.jetons_entree,
        "jetons_sortie": reponse.jetons_sortie,
        "cout_dollars": f"{cout:.6f}",
        "identifiant": reponse.identifiant,
    }
    nouveau = not FICHIER_DES_APPELS.exists()
    FICHIER_DES_APPELS.parent.mkdir(parents=True, exist_ok=True)
    with FICHIER_DES_APPELS.open("a", encoding="utf-8", newline="") as sortie:
        ecrivain = csv.DictWriter(sortie, fieldnames=list(ligne))
        if nouveau:
            ecrivain.writeheader()
        ecrivain.writerow(ligne)


def proposer_un_portefeuille(titre: str, texte: str | None, commande: str = "essai") -> Reponse:
    """Demande au service un portefeuille pour une question, et journalise l'appel.

    commande dit qui appelle (« mesurer », « etiqueter ») : elle va dans le fichier des appels.
    """
    cle = os.environ.get("MISTRAL_API_KEY", "")
    if not cle:
        raise ServiceInutilisable("La variable MISTRAL_API_KEY est vide : voir docs/service-ia.md")
    portefeuilles = configuration.lire_les_portefeuilles()
    corps = construire_la_requete(
        preparer_le_message(titre, texte), configuration.lire_la_consigne(), portefeuilles
    )
    debut = time.perf_counter()
    try:
        reponse_http, duree = envoyer(corps, cle)
        donnees = lire_le_json(reponse_http)
    except ErreurServiceIA:
        # Un appel en échec laisse aussi sa ligne dans le fichier des appels.
        duree_de_l_echec = round(time.perf_counter() - debut, 3)
        noter_l_appel(commande, Reponse("erreur", None, "", 0, 0, duree_de_l_echec, ""))
        raise
    reponse = lire_la_reponse(donnees, duree, portefeuilles)
    noter_l_appel(commande, reponse)
    return reponse


def bilan(reponses: list[Reponse], erreurs: int) -> dict:
    """Le résumé d'un passage : combien d'appels, de chaque statut, de jetons, de secondes, de dollars."""
    jetons_entree = sum(r.jetons_entree for r in reponses)
    jetons_sortie = sum(r.jetons_sortie for r in reponses)
    return {
        "appels_reussis": len(reponses),
        "appels_en_erreur": erreurs,
        "etiquettes": sum(r.statut == "étiquette" for r in reponses),
        "hors_liste": sum(r.statut == "hors liste" for r in reponses),
        "refus": sum(r.statut == "refus" for r in reponses),
        "jetons_entree": jetons_entree,
        "jetons_sortie": jetons_sortie,
        "duree_totale_s": round(sum(r.duree for r in reponses), 1),
        "cout_estime_dollars": round(configuration.cout_estime(jetons_entree, jetons_sortie), 4),
    }
