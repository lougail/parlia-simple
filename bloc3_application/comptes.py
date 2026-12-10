"""Bloc 3 — Les comptes de l'application : créer un compte, vérifier un mot de passe.

Créer un compte :  uv run --env-file .env python -m bloc3_application.comptes prenom.nom@exemple.fr
Le mot de passe est demandé au clavier, sans s'afficher, et n'est jamais enregistré :
la base ne garde que son hachage bcrypt.
"""

import getpass
import sys

import bcrypt

from commun.base_de_donnees import connexion

LONGUEUR_MINIMUM = 12
LONGUEUR_MAXIMUM = 72  # bcrypt ne lit pas plus de 72 octets


def hacher(mot_de_passe: str) -> str:
    """Transforme le mot de passe en une empreinte qu'on ne peut pas inverser.

    bcrypt y mêle un sel, des octets tirés au hasard : deux comptes avec le
    même mot de passe n'ont donc pas la même empreinte.
    """
    return bcrypt.hashpw(mot_de_passe.encode(), bcrypt.gensalt()).decode()


# Une empreinte pour rien : quand l'email est inconnu, on vérifie quand même le
# mot de passe contre elle. La réponse prend alors le même temps, et ne révèle
# pas si le compte existe.
EMPREINTE_FACTICE = hacher("mot-de-passe-factice-jamais-utilise")


def mot_de_passe_correct(mot_de_passe: str, empreinte: str) -> bool:
    """Vérifie un mot de passe tapé contre l'empreinte enregistrée."""
    if len(mot_de_passe.encode()) > LONGUEUR_MAXIMUM:
        return False
    return bcrypt.checkpw(mot_de_passe.encode(), empreinte.encode())


def creer_un_compte(email: str, mot_de_passe: str) -> None:
    """Enregistre un nouveau compte dans la base."""
    if len(mot_de_passe) < LONGUEUR_MINIMUM:
        raise ValueError(f"Le mot de passe doit faire au moins {LONGUEUR_MINIMUM} caractères")
    if len(mot_de_passe.encode()) > LONGUEUR_MAXIMUM:
        raise ValueError(f"Le mot de passe doit faire au plus {LONGUEUR_MAXIMUM} octets")
    with connexion() as conn:
        conn.execute(
            "INSERT INTO utilisateur (email, mot_de_passe_hache) VALUES (%s, %s)",
            (email.lower(), hacher(mot_de_passe)),
        )


def trouver_un_compte(email: str) -> tuple[int, str] | None:
    """Rend (id, empreinte) du compte, ou None s'il n'existe pas."""
    with connexion() as conn:
        return conn.execute(
            "SELECT id, mot_de_passe_hache FROM utilisateur WHERE email = %s", (email.lower(),)
        ).fetchone()


def main() -> None:
    """Crée un compte depuis le terminal."""
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m bloc3_application.comptes <email>")
    mot_de_passe = getpass.getpass("Mot de passe (12 caractères au moins) : ")
    creer_un_compte(sys.argv[1], mot_de_passe)
    print(f"Compte créé : {sys.argv[1]}")  # message pour la personne au terminal


if __name__ == "__main__":
    main()
