"""Tests de la mise à jour de la base du Sénat (bloc 1), sans réseau ni Docker.

Le téléchargement, psql et les bases sont simulés. Le test sur une vraie base
PostgreSQL est dans test_base.py.
"""

import subprocess
import zipfile

import psycopg
import pytest
import requests

from bloc1_donnees import mettre_a_jour_base_senat as maj

URL_PARLIA = "postgresql://parlia:secret@localhost:5432/parlia"
URL_SOURCE = "postgresql://parlia:secret@localhost:5432/senat_source"


class FausseReponse:
    """Imite la réponse de requests.get(..., stream=True)."""

    def __init__(self, contenu: bytes = b"", statut: int = 200) -> None:
        self.contenu = contenu
        self.statut = statut

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        return False

    def raise_for_status(self) -> None:
        if self.statut >= 400:
            raise requests.HTTPError(f"{self.statut} Client Error: Not Found")

    def iter_content(self, chunk_size: int):
        yield self.contenu


def une_archive(dossier, fichiers: dict[str, bytes]) -> bytes:
    """Les octets d'une archive zip qui contient ces fichiers."""
    chemin = dossier / "faite-pour-le-test.zip"
    with zipfile.ZipFile(chemin, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for nom, contenu in fichiers.items():
            archive.writestr(nom, contenu)
    return chemin.read_bytes()


# Étape 1 : le téléchargement


def test_telecharger_ecrit_l_archive(monkeypatch, tmp_path):
    monkeypatch.setattr(maj.requests, "get", lambda url, **options: FausseReponse(b"PK..."))
    archive = maj.telecharger_l_archive("https://exemple.fr/questions.zip", tmp_path)
    assert archive.read_bytes() == b"PK..."


def test_telecharger_quand_le_reseau_est_en_panne(monkeypatch, tmp_path):
    def panne(url, **options):
        raise requests.ConnectionError("Name or service not known")

    monkeypatch.setattr(maj.requests, "get", panne)
    with pytest.raises(maj.MiseAJourImpossible, match="Téléchargement impossible"):
        maj.telecharger_l_archive("https://exemple.fr/questions.zip", tmp_path)


def test_telecharger_une_adresse_qui_rend_404(monkeypatch, tmp_path):
    monkeypatch.setattr(maj.requests, "get", lambda url, **options: FausseReponse(statut=404))
    with pytest.raises(maj.MiseAJourImpossible, match="404"):
        maj.telecharger_l_archive("https://exemple.fr/absent.zip", tmp_path)


# Étape 2 : l'archive


def test_extraire_le_dump(tmp_path):
    archive = tmp_path / "questions.zip"
    archive.write_bytes(une_archive(tmp_path, {"questions.sql": b"SELECT 1;", "lisez-moi": b"x"}))
    dump = maj.extraire_le_dump(archive, tmp_path)
    assert dump.read_bytes() == b"SELECT 1;"
    assert not (tmp_path / "lisez-moi").exists()  # seul le dump est extrait


def test_une_archive_sans_questions_sql(tmp_path):
    archive = tmp_path / "questions.zip"
    archive.write_bytes(une_archive(tmp_path, {"autre.sql": b"SELECT 1;"}))
    with pytest.raises(maj.MiseAJourImpossible, match="ne contient pas questions.sql"):
        maj.extraire_le_dump(archive, tmp_path)


def test_une_archive_qui_n_est_pas_un_zip(tmp_path):
    archive = tmp_path / "questions.zip"
    archive.write_bytes(b"<html>Page d'erreur</html>")
    with pytest.raises(maj.MiseAJourImpossible, match="abîmée"):
        maj.extraire_le_dump(archive, tmp_path)


def test_une_archive_abimee_en_route(tmp_path):
    archive = tmp_path / "questions.zip"
    octets = bytearray(une_archive(tmp_path, {"questions.sql": b"INSERT INTO t VALUES (1);" * 400}))
    octets[60:120] = b"\x00" * 60  # des octets du fichier compressé abîmés
    archive.write_bytes(bytes(octets))
    with pytest.raises(maj.MiseAJourImpossible, match="abîmée"):
        maj.extraire_le_dump(archive, tmp_path)


def test_une_archive_coupee(tmp_path):
    archive = tmp_path / "questions.zip"
    octets = une_archive(tmp_path, {"questions.sql": b"SELECT 1;" * 1000})
    archive.write_bytes(octets[: len(octets) // 2])  # téléchargement interrompu
    with pytest.raises(maj.MiseAJourImpossible, match="abîmée"):
        maj.extraire_le_dump(archive, tmp_path)


# Étape 4 : la restauration


def test_la_commande_de_restauration_passe_par_le_conteneur_db():
    commande = maj.commande_de_restauration("parlia", "senat_source")
    assert commande[:5] == ["docker", "compose", "exec", "-T", "db"]
    assert commande[-3:] == ["-d", "senat_source", "-q"]


def test_restaurer_quand_psql_echoue(monkeypatch, tmp_path):
    dump = tmp_path / "questions.sql"
    dump.write_text("SELECT 1;")
    echec = subprocess.CompletedProcess([], returncode=1, stderr=b"service db is not running")
    monkeypatch.setattr(maj.subprocess, "run", lambda *args, **options: echec)
    with pytest.raises(maj.MiseAJourImpossible, match="code 1"):
        maj.restaurer(dump, "parlia", "senat_source")


def test_restaurer_sans_docker(monkeypatch, tmp_path):
    dump = tmp_path / "questions.sql"
    dump.write_text("SELECT 1;")

    def absent(*args, **options):
        raise FileNotFoundError("docker")

    monkeypatch.setattr(maj.subprocess, "run", absent)
    with pytest.raises(maj.MiseAJourImpossible, match="Restauration impossible"):
        maj.restaurer(dump, "parlia", "senat_source")


def test_restaurer_ne_recopie_pas_les_messages_de_psql(monkeypatch, tmp_path, caplog):
    dump = tmp_path / "questions.sql"
    dump.write_text("SELECT 1;")
    sortie = (
        'ERROR:  role "postgres" does not exist\nERROR:  ligne avec Sénateur Inventé\n'.encode()
    )
    reussite = subprocess.CompletedProcess([], returncode=0, stderr=sortie)
    monkeypatch.setattr(maj.subprocess, "run", lambda *args, **options: reussite)
    with caplog.at_level("INFO"):
        maj.restaurer(dump, "parlia", "senat_source")
    assert "2 erreur(s)" in caplog.text
    assert "Inventé" not in caplog.text  # le contenu du dump n'arrive pas au journal


def test_restaurer_previent_quand_psql_rend_plus_d_erreurs_que_prevu(monkeypatch, tmp_path, caplog):
    dump = tmp_path / "questions.sql"
    dump.write_text("SELECT 1;")
    sortie = "ERROR:  ligne avec Sénateur Inventé\n".encode() * 5
    reussite = subprocess.CompletedProcess([], returncode=0, stderr=sortie)
    monkeypatch.setattr(maj.subprocess, "run", lambda *args, **options: reussite)
    with caplog.at_level("WARNING"):
        maj.restaurer(dump, "parlia", "senat_source")
    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(avertissements) == 1
    assert "5 erreurs" in avertissements[0].getMessage()
    assert "Inventé" not in caplog.text


def test_restaurer_ne_previent_pas_pour_les_deux_erreurs_attendues(monkeypatch, tmp_path, caplog):
    dump = tmp_path / "questions.sql"
    dump.write_text("SELECT 1;")
    sortie = b'ERROR:  role "postgres" does not exist\n' * 2
    reussite = subprocess.CompletedProcess([], returncode=0, stderr=sortie)
    monkeypatch.setattr(maj.subprocess, "run", lambda *args, **options: reussite)
    with caplog.at_level("WARNING"):
        maj.restaurer(dump, "parlia", "senat_source")
    assert not [r for r in caplog.records if r.levelname == "WARNING"]


class FausseBase:
    """Imite psycopg.connect : rend une ligne, ou lève l'erreur donnée."""

    def __init__(self, ligne=None, erreur=None) -> None:
        self.ligne = ligne
        self.erreur = erreur

    def __enter__(self):
        if self.erreur:
            raise self.erreur
        return self

    def __exit__(self, *erreur):
        return False

    def execute(self, requete):
        return self

    def fetchone(self):
        return self.ligne


def test_compter_les_questions_apres_la_restauration(monkeypatch):
    monkeypatch.setattr(maj.psycopg, "connect", lambda url: FausseBase(ligne=(294837,)))
    assert maj.compter_les_questions(URL_SOURCE) == 294837


def test_une_restauration_sans_la_table_des_questions(monkeypatch):
    absente = psycopg.errors.UndefinedTable("relation does not exist")
    monkeypatch.setattr(maj.psycopg, "connect", lambda url: FausseBase(erreur=absente))
    with pytest.raises(maj.MiseAJourImpossible, match="incomplète"):
        maj.compter_les_questions(URL_SOURCE)


def test_une_restauration_avec_une_table_vide(monkeypatch):
    monkeypatch.setattr(maj.psycopg, "connect", lambda url: FausseBase(ligne=(0,)))
    with pytest.raises(maj.MiseAJourImpossible, match="vide"):
        maj.compter_les_questions(URL_SOURCE)


def test_un_effacement_rate_le_dit_et_relance_l_erreur(monkeypatch, caplog):
    panne = psycopg.OperationalError("la base redémarre")
    monkeypatch.setattr(maj.psycopg, "connect", lambda url, autocommit: FausseBase(erreur=panne))
    with caplog.at_level("ERROR"), pytest.raises(psycopg.OperationalError):
        maj.effacer_la_base_source(URL_PARLIA, "senat_source")
    assert "n'est PAS effacée" in caplog.text
    assert "DROP DATABASE senat_source" in caplog.text
    assert "secret" not in caplog.text


def test_un_effacement_reussi_l_ecrit(monkeypatch, caplog):
    monkeypatch.setattr(maj.psycopg, "connect", lambda url, autocommit: FausseBase())
    with caplog.at_level("INFO"):
        maj.effacer_la_base_source(URL_PARLIA, "senat_source")
    assert "Base senat_source effacée" in caplog.text


# L'enchaînement


@pytest.fixture
def etapes(monkeypatch):
    """Remplace chaque étape par une fausse, et note celles qui ont tourné."""
    faites: list[str] = []

    def telecharger(url, dossier):
        faites.append("téléchargement")
        archive = dossier / "questions.zip"
        archive.write_bytes(une_archive(dossier, {"questions.sql": b"SELECT 1;"}))
        return archive

    monkeypatch.setattr(maj, "telecharger_l_archive", telecharger)
    monkeypatch.setattr(maj, "preparer_la_base_source", lambda *a: faites.append("préparation"))
    monkeypatch.setattr(maj, "restaurer", lambda *a: faites.append("restauration"))
    monkeypatch.setattr(maj, "compter_les_questions", lambda url: 3)
    monkeypatch.setattr(maj, "collecter", lambda url: faites.append("collecte") or 2)
    monkeypatch.setattr(maj, "effacer_la_base_source", lambda *a: faites.append("effacement"))
    return faites


def test_mettre_a_jour_enchaine_les_etapes(etapes):
    assert maj.mettre_a_jour("https://exemple.fr/q.zip", URL_PARLIA, URL_SOURCE) == 2
    assert etapes == ["téléchargement", "préparation", "restauration", "collecte", "effacement"]


def test_les_fichiers_telecharges_sont_effaces(etapes, monkeypatch):
    dossiers = []
    vrai = maj.extraire_le_dump

    def extraire(archive, dossier):
        dossiers.append(dossier)
        return vrai(archive, dossier)

    monkeypatch.setattr(maj, "extraire_le_dump", extraire)
    maj.mettre_a_jour("https://exemple.fr/q.zip", URL_PARLIA, URL_SOURCE)
    assert not dossiers[0].exists()


def test_un_telechargement_rate_ne_touche_a_aucune_base(etapes, monkeypatch):
    def panne(url, dossier):
        raise maj.MiseAJourImpossible("Téléchargement impossible")

    monkeypatch.setattr(maj, "telecharger_l_archive", panne)
    with pytest.raises(maj.MiseAJourImpossible):
        maj.mettre_a_jour("https://exemple.fr/q.zip", URL_PARLIA, URL_SOURCE)
    assert etapes == []


def test_une_restauration_ratee_ne_lance_pas_la_collecte_et_efface_la_copie(etapes, monkeypatch):
    def echec(*args):
        raise maj.MiseAJourImpossible("Restauration impossible")

    monkeypatch.setattr(maj, "restaurer", echec)
    with pytest.raises(maj.MiseAJourImpossible):
        maj.mettre_a_jour("https://exemple.fr/q.zip", URL_PARLIA, URL_SOURCE)
    assert etapes == ["téléchargement", "préparation", "effacement"]


def test_la_copie_est_effacee_meme_si_la_collecte_echoue(etapes, monkeypatch):
    def panne(url):
        raise psycopg.OperationalError("connexion perdue")

    monkeypatch.setattr(maj, "collecter", panne)
    with pytest.raises(psycopg.OperationalError):
        maj.mettre_a_jour("https://exemple.fr/q.zip", URL_PARLIA, URL_SOURCE)
    assert etapes[-1] == "effacement"


@pytest.mark.parametrize(
    "url_source",
    [
        URL_PARLIA,
        "postgresql://parlia:secret@localhost:5432/",
        "postgresql://parlia:secret@localhost:5432/postgres",
        "postgresql://parlia:secret@localhost:5432/template1",
        "postgresql://parlia:secret@localhost:5432/grafana",
    ],
)
def test_la_base_du_projet_ne_peut_pas_servir_de_copie(etapes, url_source):
    with pytest.raises(maj.MiseAJourImpossible, match="base à part"):
        maj.mettre_a_jour("https://exemple.fr/q.zip", URL_PARLIA, url_source)
    assert etapes == []


# La commande


def test_main_sans_variable_s_arrete(monkeypatch):
    monkeypatch.delenv("SENAT_SOURCE_URL", raising=False)
    with pytest.raises(SystemExit) as sortie:
        maj.main()
    assert sortie.value.code == 1


def test_main_demande_l_adresse_a_l_api_de_data_gouv(monkeypatch):
    adresses = []
    noms = []

    def fausse_api(nom):
        noms.append(nom)
        return "https://nouveau.senat.fr/questions.zip"

    monkeypatch.setattr(maj, "trouver_url_du_fichier", fausse_api)
    monkeypatch.setenv("SENAT_SOURCE_URL", URL_SOURCE)
    monkeypatch.setenv("DATABASE_URL", URL_PARLIA)
    monkeypatch.delenv("URL_DUMP_SENAT", raising=False)
    monkeypatch.setattr(maj, "mettre_a_jour", lambda url, *a: adresses.append(url) or 1)
    maj.main()
    assert noms == ["questions.zip"]
    assert adresses == ["https://nouveau.senat.fr/questions.zip"]


@pytest.mark.parametrize(
    "erreur",
    [
        requests.ConnectionError("pas de réseau"),
        requests.HTTPError("404 Client Error"),
        ValueError("Le fichier questions.zip n'est plus dans le jeu de données"),
    ],
)
def test_main_sans_adresse_ne_lance_rien(monkeypatch, caplog, erreur):
    def panne(nom):
        raise erreur

    lancees = []
    monkeypatch.setenv("SENAT_SOURCE_URL", URL_SOURCE)
    monkeypatch.setenv("DATABASE_URL", URL_PARLIA)
    monkeypatch.delenv("URL_DUMP_SENAT", raising=False)
    monkeypatch.setattr(maj, "trouver_url_du_fichier", panne)
    monkeypatch.setattr(maj, "mettre_a_jour", lambda *a: lancees.append(a) or 1)
    with pytest.raises(SystemExit) as sortie:
        maj.main()
    assert sortie.value.code == 1
    assert lancees == []
    assert "Adresse de l'archive introuvable" in caplog.text


def test_main_prend_l_adresse_de_la_variable(monkeypatch):
    adresses = []
    monkeypatch.setenv("SENAT_SOURCE_URL", URL_SOURCE)
    monkeypatch.setenv("DATABASE_URL", URL_PARLIA)
    monkeypatch.setenv("URL_DUMP_SENAT", "http://127.0.0.1:8765/questions.zip")
    monkeypatch.setattr(maj, "mettre_a_jour", lambda url, *a: adresses.append(url) or 1)
    maj.main()
    assert adresses == ["http://127.0.0.1:8765/questions.zip"]


def test_main_quand_une_etape_echoue_sort_avec_le_code_1(monkeypatch, caplog):
    def echec(*args):
        raise maj.MiseAJourImpossible("Téléchargement impossible de https://exemple.fr : 404")

    monkeypatch.setenv("SENAT_SOURCE_URL", URL_SOURCE)
    monkeypatch.setenv("DATABASE_URL", URL_PARLIA)
    monkeypatch.setenv("URL_DUMP_SENAT", "https://exemple.fr/questions.zip")
    monkeypatch.setattr(maj, "mettre_a_jour", echec)
    with pytest.raises(SystemExit) as sortie:
        maj.main()
    assert sortie.value.code == 1
    assert "La base du projet n'a pas été touchée" in caplog.text


def test_main_quand_la_base_ne_repond_pas(monkeypatch, caplog):
    def panne(*args):
        raise psycopg.OperationalError('connection to "secret@db" failed')

    monkeypatch.setenv("SENAT_SOURCE_URL", URL_SOURCE)
    monkeypatch.setenv("DATABASE_URL", URL_PARLIA)
    monkeypatch.setenv("URL_DUMP_SENAT", "https://exemple.fr/questions.zip")
    monkeypatch.setattr(maj, "mettre_a_jour", panne)
    with pytest.raises(SystemExit) as sortie:
        maj.main()
    assert sortie.value.code == 1
    assert "secret" not in caplog.text
