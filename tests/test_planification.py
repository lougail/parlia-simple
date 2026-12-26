"""La collecte du vendredi : l'ordre des étapes, l'arrêt en cas d'échec, le jour prévu.

De faux programmes remplacent docker, uv, caffeinate et osascript : le test
ne télécharge rien et ne touche à aucune base.
"""

import os
import plistlib
import subprocess  # nosec B404
from pathlib import Path

DOSSIER = Path(__file__).parent.parent / "planification"


def lancer(tmp_path: Path, uv_echoue_sur: str = "rien") -> tuple[int, str]:
    """Lance le script avec de faux programmes. Rend son code de sortie et la liste des appels."""
    appels = tmp_path / "appels.txt"
    programmes = {
        "docker": f'echo "docker $*" >> {appels}',
        "caffeinate": 'shift; exec "$@"',  # retire « -i », puis lance la suite
        "uv": f'echo "uv $*" >> {appels}; case "$*" in *{uv_echoue_sur}) exit 1;; esac',
        "osascript": f'echo "notification" >> {appels}',
    }
    for nom, commande in programmes.items():
        fichier = tmp_path / nom
        fichier.write_text(f"#!/bin/sh\n{commande}\n")
        fichier.chmod(0o755)
    resultat = subprocess.run(  # nosec B603
        [str(DOSSIER / "collecte.sh")],
        env={"PATH": f"{tmp_path}:{os.environ['PATH']}"},
        capture_output=True,
        check=False,
    )
    return resultat.returncode, appels.read_text()


def test_les_etapes_de_la_collecte_partent_dans_l_ordre(tmp_path):
    code, appels = lancer(tmp_path)
    assert code == 0
    lignes = appels.splitlines()
    assert lignes[0].startswith("docker compose up")
    assert lignes[1].endswith("bloc1_donnees.mettre_a_jour_base_senat")
    assert lignes[2].endswith("bloc1_donnees.collecte")
    assert lignes[3].endswith("bloc3_application.tri_des_donnees")
    assert lignes[4].endswith("bloc2_modele.comparer_aux_reponses")
    assert lignes[5].endswith("bloc2_service_ia.calculer_les_embeddings")
    assert len(lignes) == 6


def test_un_echec_arrete_la_collecte_et_previent(tmp_path):
    code, appels = lancer(tmp_path, uv_echoue_sur="mettre_a_jour_base_senat")
    assert code == 1
    assert "bloc1_donnees.collecte\n" not in appels
    assert appels.endswith("notification\n")


def test_un_echec_du_fichier_previent_aussi(tmp_path):
    code, appels = lancer(tmp_path, uv_echoue_sur="bloc1_donnees.collecte")
    assert code == 1
    assert "tri_des_donnees" not in appels
    assert appels.endswith("notification\n")


def test_une_panne_de_mistral_previent_mais_les_donnees_sont_deja_rangees(tmp_path):
    code, appels = lancer(tmp_path, uv_echoue_sur="calculer_les_embeddings")
    assert code == 1
    assert "bloc1_donnees.collecte\n" in appels
    assert appels.endswith("notification\n")


def test_la_collecte_est_prevue_le_vendredi_matin():
    programmation = plistlib.loads((DOSSIER / "collecte.plist").read_bytes())
    assert programmation["StartCalendarInterval"] == {"Weekday": 5, "Hour": 7, "Minute": 30}
    assert programmation["ProgramArguments"] == ["__DOSSIER__/planification/collecte.sh"]
