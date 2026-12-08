"""Bloc 2 — Mesurer le service d'IA sur des questions dont on connaît la réponse, et le comparer au modèle maison.

Lancement :  uv run --env-file .env python -m bloc2_service_ia.mesurer

Les étapes :
1. lire dans la base les questions écrites qui ont reçu une réponse, avec le
   portefeuille du ministère qui a répondu : c'est la bonne réponse ;
2. en tirer au hasard quelques-unes par portefeuille (4 par défaut, soit 96
   au plus pour 24 portefeuilles), avec une graine fixée : le même tirage à
   chaque lancement ;
3. entraîner le modèle maison sur toutes les autres questions, avec la même
   recette que entrainer.py : ni le service ni le modèle n'ont vu les
   questions de la mesure ;
4. envoyer chaque question tirée au service d'IA ;
5. calculer, pour les deux : l'exactitude, le F1 macro et le pire portefeuille ;
   pour le service, en plus : les refus, les réponses hors liste, la durée,
   les jetons et le coût estimé.

Une réponse hors liste, un refus ou une erreur comptent comme une erreur dans
l'exactitude : on ne les range jamais comme une étiquette.

Ce qui est écrit, dans resultats/ (ignoré par Git) :
- mesure-<date>.jsonl : la réponse brute du service pour chaque question (D32) ;
- mesure-<date>.md : le résumé chiffré, à recopier dans docs/executions/.
"""

import argparse
import json
import logging
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline

from bloc2_modele.entrainer import creer_le_modele, garder_les_perimetres_frequents
from bloc2_modele.preparer_texte import preparer
from bloc2_service_ia import configuration
from bloc2_service_ia.client_mistral import (
    ErreurServiceIA,
    ServiceInutilisable,
    bilan,
    proposer_un_portefeuille,
)
from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("mesurer_service_ia")

DOSSIER_RESULTATS = configuration.RACINE / "resultats"
AUCUNE_ETIQUETTE = (
    "(aucune étiquette)"  # ce qu'on compte quand le service n'a pas donné de portefeuille
)

# Les mêmes exemples que l'entraînement : questions écrites, avec réponse et portefeuille.
# Le tri par référence rend le tirage identique d'un lancement à l'autre.
REQUETE_QUESTIONS_REPONDUES = """
    SELECT q.reference, q.titre, q.texte, m.perimetre
    FROM question AS q
    JOIN ministere AS m ON m.id = q.ministere_reponse_id
    WHERE q.nature = 'QE' AND m.perimetre IS NOT NULL
    ORDER BY q.reference
"""


def lire_les_questions_repondues() -> pd.DataFrame:
    """Les questions écrites qui ont une réponse : référence, titre, texte et portefeuille."""
    with connexion() as conn:
        lignes = conn.execute(REQUETE_QUESTIONS_REPONDUES).fetchall()
    return pd.DataFrame(lignes, columns=["reference", "titre", "texte", "perimetre"])


def tirer_l_echantillon(
    questions: pd.DataFrame, par_portefeuille: int, graine: int
) -> pd.DataFrame:
    """Mélange les questions avec la graine, puis garde les premières de chaque portefeuille.

    Un portefeuille qui a moins de questions que demandé les donne toutes.
    """
    melangees = questions.sample(frac=1, random_state=graine)
    return melangees.groupby("perimetre").head(par_portefeuille).reset_index(drop=True)


def entrainer_le_modele_maison(questions: pd.DataFrame, echantillon: pd.DataFrame) -> Pipeline:
    """Entraîne le modèle maison sur toutes les questions, sauf celles de l'échantillon."""
    reste = questions[~questions["reference"].isin(echantillon["reference"])]
    exemples = pd.DataFrame(
        {
            "document": [preparer(t, x) for t, x in zip(reste["titre"], reste["texte"])],
            "perimetre": reste["perimetre"],
        }
    )
    exemples = garder_les_perimetres_frequents(exemples)
    modele = creer_le_modele()
    modele.fit(exemples["document"], exemples["perimetre"])
    return modele


def calculer_les_scores(attendus: list[str], proposes: list[str | None]) -> dict:
    """Exactitude, F1 macro et pire portefeuille, sur les portefeuilles attendus.

    Une question sans proposition (refus, hors liste, erreur) compte comme fausse.
    """
    if not attendus:
        return {"exactitude": None, "f1_macro": None, "pire_portefeuille": None, "f1_du_pire": None}
    proposes_lisibles = [p if p is not None else AUCUNE_ETIQUETTE for p in proposes]
    portefeuilles = sorted(set(attendus))
    f1_par_portefeuille = f1_score(
        attendus, proposes_lisibles, labels=portefeuilles, average=None, zero_division=0
    )
    pire = min(range(len(portefeuilles)), key=lambda i: f1_par_portefeuille[i])
    bons = sum(a == p for a, p in zip(attendus, proposes_lisibles))
    return {
        "exactitude": round(bons / len(attendus), 3),
        "f1_macro": round(float(f1_par_portefeuille.mean()), 3),
        "pire_portefeuille": portefeuilles[pire],
        "f1_du_pire": round(float(f1_par_portefeuille[pire]), 3),
    }


def interroger_le_service(echantillon: pd.DataFrame) -> tuple[list[dict], list]:
    """Envoie chaque question au service. Rend une ligne par question, et les réponses reçues.

    Une erreur sur une question est comptée, et on passe à la suivante.
    ServiceInutilisable (clé, crédit, droit, adresse) arrête tout : on la laisse monter.
    """
    lignes, reponses = [], []
    for question in echantillon.itertuples():
        ligne = {"reference": question.reference, "attendu": question.perimetre}
        try:
            reponse = proposer_un_portefeuille(question.titre, question.texte, commande="mesurer")
        except ServiceInutilisable:
            raise
        except ErreurServiceIA as erreur:
            log.warning("%s : %s", question.reference, erreur)
            lignes.append({**ligne, "statut": "erreur", "propose": None, "brut": ""})
            continue
        reponses.append(reponse)
        lignes.append(
            {
                **ligne,
                "statut": reponse.statut,
                "propose": reponse.portefeuille,
                "brut": reponse.brut,
                "jetons_entree": reponse.jetons_entree,
                "jetons_sortie": reponse.jetons_sortie,
                "duree": reponse.duree,
            }
        )
    return lignes, reponses


def resume_en_markdown(resume: dict) -> str:
    """Le résumé chiffré, en Markdown, prêt à recopier dans docs/executions/."""
    service, maison, passage = resume["service"], resume["modele_maison"], resume["passage"]
    questions = (
        f"- Questions : {resume['questions']} ({resume['par_portefeuille']} au plus par "
        f"portefeuille, graine {resume['graine']}), {resume['portefeuilles']} portefeuilles"
    )
    pires = (
        f"| Pire portefeuille (son F1) | {service['pire_portefeuille']} ({service['f1_du_pire']}) "
        f"| {maison['pire_portefeuille']} ({maison['f1_du_pire']}) |"
    )
    statuts = (
        f"- Étiquettes : {passage['etiquettes']}, refus : {passage['refus']}, "
        f"hors liste : {passage['hors_liste']}, erreurs : {passage['appels_en_erreur']}"
    )
    cout = (
        f"- Coût estimé : {passage['cout_estime_dollars']} $ (jetons × prix public, "
        f"{configuration.PRIX_ENTREE_PAR_MILLION:.3f} $ et "
        f"{configuration.PRIX_SORTIE_PAR_MILLION:.3f} $ par million)"
    )
    lignes = [
        f"# Mesure du service d'IA — {resume['date']}",
        "",
        f"- Commande : `{resume['commande']}`",
        f"- Service : {configuration.MODELE}, {configuration.ADRESSE}",
        f"- Consigne : {configuration.VERSION_CONSIGNE}, température {configuration.TEMPERATURE}",
        questions,
        "",
        "| | Service d'IA | Modèle maison |",
        "|---|---:|---:|",
        f"| Exactitude | {service['exactitude']} | {maison['exactitude']} |",
        f"| F1 macro | {service['f1_macro']} | {maison['f1_macro']} |",
        pires,
        "",
        statuts,
        f"- Jetons : {passage['jetons_entree']} en entrée, {passage['jetons_sortie']} en sortie",
        f"- Durée : {passage['duree_totale_s']} s d'appels, {resume['duree_totale_s']} s en tout",
        cout,
        "",
        "Les confusions les plus fréquentes du service (attendu → proposé, nombre) :",
        "",
    ]
    for (attendu, propose), nombre in resume["confusions"]:
        lignes.append(f"- {attendu} → {propose} : {nombre}")
    if not resume["confusions"]:
        lignes.append("- aucune")
    lignes.append("")
    return "\n".join(lignes)


def confusions_frequentes(attendus: list[str], proposes: list[str | None]) -> list:
    """Entre quels portefeuilles le service se trompe le plus (D25) : les cinq paires les plus vues.

    Un refus, une réponse hors liste ou une erreur n'est pas une confusion : ils sont comptés à part.
    """
    paires = Counter((a, p) for a, p in zip(attendus, proposes) if p is not None and a != p)
    return paires.most_common(5)


def ecrire_les_resultats(lignes: list[dict], resume: dict, dossier: Path) -> tuple[Path, Path]:
    """Écrit les réponses brutes (une ligne JSON par question) et le résumé en Markdown."""
    dossier.mkdir(parents=True, exist_ok=True)
    nom = f"mesure-{resume['date'].replace(':', '-')}"
    chemin_brut = dossier / f"{nom}.jsonl"
    chemin_resume = dossier / f"{nom}.md"
    with chemin_brut.open("w", encoding="utf-8") as sortie:
        for ligne in lignes:
            sortie.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    chemin_resume.write_text(resume_en_markdown(resume), encoding="utf-8")
    return chemin_brut, chemin_resume


def mesurer(par_portefeuille: int, graine: int, dossier: Path) -> dict:
    """Les cinq étapes de la mesure. Rend le résumé chiffré."""
    debut = time.perf_counter()
    questions = lire_les_questions_repondues()
    if questions.empty:
        raise ValueError("Aucune question avec réponse dans la base : lancez d'abord la collecte.")
    echantillon = tirer_l_echantillon(questions, par_portefeuille, graine)
    log.info("%s questions tirées sur %s", len(echantillon), len(questions))

    modele = entrainer_le_modele_maison(questions, echantillon)
    documents = [preparer(t, x) for t, x in zip(echantillon["titre"], echantillon["texte"])]
    predictions_maison = list(modele.predict(documents))
    log.info("Modèle maison entraîné sans les questions tirées")

    lignes, reponses = interroger_le_service(echantillon)
    for ligne, prediction in zip(lignes, predictions_maison):
        ligne["modele_maison"] = prediction

    attendus = [ligne["attendu"] for ligne in lignes]
    proposes = [ligne["propose"] for ligne in lignes]
    resume = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "commande": " ".join(["python -m bloc2_service_ia.mesurer", *sys.argv[1:]]),
        "questions": len(lignes),
        "par_portefeuille": par_portefeuille,
        "graine": graine,
        "portefeuilles": len(set(attendus)),
        "service": calculer_les_scores(attendus, proposes),
        "confusions": confusions_frequentes(attendus, proposes),
        "modele_maison": calculer_les_scores(attendus, predictions_maison),
        "passage": bilan(reponses, sum(ligne["statut"] == "erreur" for ligne in lignes)),
        "duree_totale_s": round(time.perf_counter() - debut, 1),
    }
    chemin_brut, chemin_resume = ecrire_les_resultats(lignes, resume, dossier)
    log.info("Réponses brutes : %s ; résumé : %s", chemin_brut, chemin_resume)
    return resume


def main() -> None:
    """Lit les options, lance la mesure, et écrit le résumé dans le journal."""
    configurer_le_journal()
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--par-portefeuille", type=int, default=4)
    options.add_argument("--graine", type=int, default=20261208)
    arguments = options.parse_args()
    try:
        resume = mesurer(arguments.par_portefeuille, arguments.graine, DOSSIER_RESULTATS)
    except (ServiceInutilisable, ValueError) as erreur:
        log.error("%s", erreur)
        sys.exit(1)
    for ligne in resume_en_markdown(resume).splitlines():
        if ligne:
            log.info("%s", ligne)


if __name__ == "__main__":
    main()
