"""Bloc 1 — Mettre à jour la base complète du Sénat, en une commande.

Lancement :  uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat
Il faut que la base du projet tourne :  docker compose up -d db

Le Sénat met à jour chaque jour sa base des questions. Il la publie sous la
forme d'un dump : la copie complète d'une base PostgreSQL, écrite dans un
fichier. Ce fichier est dans une archive zip (environ 285 Mo, 998 Mo
décompressé). Cette commande fait tout, du téléchargement à l'effacement : la
copie lue par la collecte est toujours celle du jour.

Six étapes, dans l'ordre :
1. télécharger l'archive dans un dossier temporaire. Son adresse est demandée
   à l'API de data.gouv.fr, comme celle du fichier CSV. La variable
   URL_DUMP_SENAT permet d'en donner une autre ;
2. en sortir le fichier questions.sql ;
3. recréer la base à part « senat_source » (nom lu dans SENAT_SOURCE_URL) ;
4. y restaurer le dump avec psql, dans le conteneur « db » du Docker Compose :
   psql n'a pas besoin d'être installé sur l'ordinateur ;
5. lancer la collecte existante (collecte_base_senat.py) ;
6. effacer la base senat_source et les fichiers téléchargés, même si une étape
   a échoué : ils contiennent le nom et le groupe politique des sénateurs
   (procédure de tri n° 4, docs/rgpd.md).

Si l'API, le téléchargement, l'archive ou la restauration échoue, la collecte
ne tourne pas : la base du projet n'est pas touchée. La commande écrit pourquoi
dans le journal et sort avec le code 1.
"""

import logging
import os
import shutil

# subprocess lance seulement psql dans le conteneur, avec une liste d'arguments, sans shell.
import subprocess  # nosec B404
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

import psycopg
import requests
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from bloc1_donnees.collecte import trouver_url_du_fichier
from bloc1_donnees.collecte_base_senat import collecter
from commun.journal import configurer_le_journal

log = logging.getLogger("mettre_a_jour_base_senat")

NOM_DE_L_ARCHIVE = "questions.zip"
NOM_DU_DUMP = "questions.sql"
TAILLE_D_UN_MORCEAU = 1024 * 1024  # le fichier s'écrit sur le disque par morceaux de 1 Mo
ERREURS_ATTENDUES = 2  # les droits donnés au rôle « postgres », absent de la base du projet
PREFIXE_DE_LA_COPIE = "senat_source"  # seule une base à ce nom peut être effacée


class MiseAJourImpossible(Exception):
    """Une étape a échoué avant la collecte : le message dit laquelle, en clair."""


def telecharger_l_archive(url: str, dossier: Path) -> Path:
    """Étape 1 : télécharge l'archive dans le dossier, sans la garder en mémoire."""
    archive = dossier / NOM_DE_L_ARCHIVE
    try:
        with requests.get(url, stream=True, timeout=60) as reponse:
            reponse.raise_for_status()  # une réponse 404 ou 500 devient une erreur
            with archive.open("wb") as fichier:
                for morceau in reponse.iter_content(chunk_size=TAILLE_D_UN_MORCEAU):
                    fichier.write(morceau)
    except (requests.RequestException, OSError) as erreur:
        raise MiseAJourImpossible(f"Téléchargement impossible de {url} : {erreur}") from erreur
    log.info("Archive téléchargée : %s Mo", archive.stat().st_size // 1_000_000)
    return archive


def extraire_le_dump(archive: Path, dossier: Path) -> Path:
    """Étape 2 : sort questions.sql de l'archive. Les autres fichiers ne sont pas extraits."""
    dump = dossier / NOM_DU_DUMP
    try:
        with zipfile.ZipFile(archive) as contenu:
            if NOM_DU_DUMP not in contenu.namelist():
                raise MiseAJourImpossible(f"L'archive ne contient pas {NOM_DU_DUMP}")
            # On écrit nous-mêmes le fichier à un chemin fixé : un nom piégé dans
            # l'archive (« ../../ailleurs ») ne peut rien écrire hors du dossier.
            with contenu.open(NOM_DU_DUMP) as source, dump.open("wb") as cible:
                shutil.copyfileobj(source, cible)
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError) as erreur:
        raise MiseAJourImpossible(f"Archive abîmée ou illisible : {erreur}") from erreur
    log.info("Dump extrait : %s Mo", dump.stat().st_size // 1_000_000)
    return dump


def preparer_la_base_source(url_parlia: str, nom_base: str) -> None:
    """Étape 3 : efface une ancienne copie, puis crée une base senat_source vide.

    Le dump donne ses tables à un rôle « opendata » : on le crée s'il manque.
    CREATE DATABASE ne peut pas tourner dans une transaction : autocommit.
    """
    with psycopg.connect(url_parlia, autocommit=True) as conn:
        base = sql.Identifier(nom_base)
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(base))
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'opendata'").fetchone() is None:
            conn.execute("CREATE ROLE opendata")
        conn.execute(sql.SQL("CREATE DATABASE {}").format(base))


def commande_de_restauration(utilisateur: str, nom_base: str) -> list[str]:
    """La commande psql, lancée dans le conteneur « db » du Docker Compose du projet.

    -T : pas de terminal, le dump arrive par l'entrée standard ; -q : psql ne
    recopie pas chaque ordre exécuté.
    """
    return [
        "docker",
        "compose",
        "exec",
        "-T",
        "db",
        "psql",
        "-U",
        utilisateur,
        "-d",
        nom_base,
        "-q",
    ]


def restaurer(dump: Path, utilisateur: str, nom_base: str) -> None:
    """Étape 4 : envoie le dump à psql. Le journal ne recopie pas ce que psql écrit.

    Ses messages d'erreur peuvent citer une ligne du dump, donc le nom d'un
    sénateur : on n'en compte que le nombre. Deux erreurs sont attendues,
    des droits donnés à un rôle « postgres » absent, sans effet sur les données.
    """
    try:
        with dump.open("rb") as entree:
            resultat = subprocess.run(  # nosec B603
                commande_de_restauration(utilisateur, nom_base),
                stdin=entree,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                check=False,
            )
    except OSError as erreur:  # docker n'est pas installé, ou le dump a disparu
        raise MiseAJourImpossible(f"Restauration impossible : {erreur}") from erreur
    erreurs = resultat.stderr.decode("utf-8", "replace").count("ERROR")
    if resultat.returncode != 0:
        raise MiseAJourImpossible(
            f"Restauration impossible : psql sort avec le code {resultat.returncode} "
            "(la base « db » tourne-t-elle ? docker compose up -d db)"
        )
    if erreurs > ERREURS_ATTENDUES:
        # Le nombre seul : le texte des erreurs peut citer un sénateur.
        log.warning(
            "psql a rendu %s erreurs, %s attendues : la copie est peut-être incomplète",
            erreurs,
            ERREURS_ATTENDUES,
        )
    log.info("Dump restauré (%s erreur(s) de psql, 2 attendues sur le rôle postgres)", erreurs)


def compter_les_questions(url_source: str) -> int:
    """Vérifie la restauration : la table des questions existe et n'est pas vide."""
    try:
        with psycopg.connect(url_source) as conn:
            ligne = conn.execute("SELECT count(*) FROM questions.tam_questions").fetchone()
    except psycopg.Error as erreur:
        raise MiseAJourImpossible(
            f"Restauration incomplète : table des questions illisible ({type(erreur).__name__})"
        ) from erreur
    nombre = ligne[0] if ligne else 0
    if nombre == 0:
        raise MiseAJourImpossible("Restauration incomplète : la table des questions est vide")
    return nombre


def effacer_la_base_source(url_parlia: str, nom_base: str) -> None:
    """Étape 6 : efface la copie de la base du Sénat (procédure de tri n° 4).

    Si l'effacement échoue (la base redémarre, par exemple), le journal dit que
    la copie est peut-être restée et comment l'effacer, puis l'erreur repart.
    """
    try:
        with psycopg.connect(url_parlia, autocommit=True) as conn:
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(nom_base))
            )
    except psycopg.Error:
        log.error(
            "La base %s n'est PAS effacée : lancer à la main DROP DATABASE %s WITH (FORCE) "
            "(procédure de tri n° 4, docs/rgpd.md)",
            nom_base,
            nom_base,
        )
        raise
    log.info("Base %s effacée", nom_base)


def mettre_a_jour(url_dump: str, url_parlia: str, url_source: str) -> int:
    """Les six étapes. Rend le nombre de questions rangées dans la base du projet."""
    source = conninfo_to_dict(url_source)
    nom_base = str(source.get("dbname") or "")
    if not nom_base.startswith(PREFIXE_DE_LA_COPIE) or nom_base == conninfo_to_dict(url_parlia).get(
        "dbname"
    ):
        # Garde-fou : la base effacée au début et à la fin ne peut être qu'une
        # copie du Sénat, jamais celle du projet, ni « postgres » ou une autre.
        raise MiseAJourImpossible(
            f"SENAT_SOURCE_URL doit nommer une base à part, dont le nom commence par "
            f"{PREFIXE_DE_LA_COPIE}"
        )
    utilisateur = str(source.get("user") or "parlia")
    # Le dossier temporaire et tout ce qu'il contient s'effacent à la sortie du bloc.
    with tempfile.TemporaryDirectory(prefix="parlia-senat-") as nom_du_dossier:
        dossier = Path(nom_du_dossier)
        log.info("Téléchargement de %s", url_dump)
        archive = telecharger_l_archive(url_dump, dossier)
        dump = extraire_le_dump(archive, dossier)
        archive.unlink()  # la place sur le disque se libère tout de suite
        try:
            preparer_la_base_source(url_parlia, nom_base)
            restaurer(dump, utilisateur, nom_base)
            dump.unlink()
            log.info("%s questions dans la base du Sénat", compter_les_questions(url_source))
            total = collecter(url_source)
        finally:
            effacer_la_base_source(url_parlia, nom_base)
    log.info("Fichiers téléchargés effacés")
    return total


def main() -> None:
    """Lance la mise à jour, et sort avec le code 1 si une étape échoue."""
    configurer_le_journal()
    for variable in ["SENAT_SOURCE_URL", "DATABASE_URL"]:
        if not os.environ.get(variable):
            log.error("La variable %s manque : voir le README, « Créer le fichier .env »", variable)
            sys.exit(1)
    try:
        url_dump = os.environ.get("URL_DUMP_SENAT") or trouver_url_du_fichier(NOM_DE_L_ARCHIVE)
    except (requests.RequestException, ValueError) as erreur:
        # L'API de data.gouv.fr ne répond pas, ou l'archive n'est plus dans sa liste.
        log.error("Adresse de l'archive introuvable : %s", erreur)
        sys.exit(1)
    try:
        total = mettre_a_jour(url_dump, os.environ["DATABASE_URL"], os.environ["SENAT_SOURCE_URL"])
    except MiseAJourImpossible as erreur:
        log.error("%s. La base du projet n'a pas été touchée.", erreur)
        sys.exit(1)
    except psycopg.Error as erreur:
        # Le type seul : le message peut contenir un morceau de l'adresse, donc du mot de passe.
        log.error(
            "Erreur de la base (%s) : vérifier DATABASE_URL et SENAT_SOURCE_URL",
            type(erreur).__name__,
        )
        sys.exit(1)
    log.info("Terminé : %s questions de la base du Sénat rangées dans ParlIA", total)


if __name__ == "__main__":
    main()
