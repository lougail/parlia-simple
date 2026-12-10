"""Bloc 3 — Les comptes de l'application : créer, lister, changer de rôle, supprimer.

Un compte a l'un de deux rôles :
- « utilisateur » : il pose des questions et voit son historique ;
- « administrateur » : il fait la même chose, et gère les comptes sur la page
  « Administration » de l'application.

Créer un compte :           uv run --env-file .env python -m bloc3_application.comptes prenom.nom@exemple.fr
Créer un administrateur :   uv run --env-file .env python -m bloc3_application.comptes prenom.nom@exemple.fr --admin
Le premier administrateur naît ainsi, au terminal. Les suivants peuvent naître
sur la page « Administration ». Une personne peut aussi créer elle-même son
compte sur la page « Créer un compte » de l'application : toujours un
« utilisateur ».

Le mot de passe est demandé au clavier, sans s'afficher, et n'est jamais enregistré :
la base ne garde que son hachage bcrypt.

Le journal note chaque compte créé, chaque rôle changé et chaque compte
supprimé, par le numéro du compte : jamais son email ni son mot de passe.
"""

import argparse
import getpass
import logging
import sys

import bcrypt
import psycopg

from commun.base_de_donnees import connexion
from commun.journal import configurer_le_journal

log = logging.getLogger("comptes")

LONGUEUR_MINIMUM = 12
LONGUEUR_MAXIMUM = 72  # bcrypt ne lit pas plus de 72 octets
EMAIL_AU_PLUS = 254  # la longueur la plus grande d'une adresse email
ROLES = ("utilisateur", "administrateur")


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


def verifier_le_role(role: str) -> None:
    """Refuse un rôle qui n'est ni « utilisateur » ni « administrateur »."""
    if role not in ROLES:
        raise ValueError("Le rôle doit être « utilisateur » ou « administrateur ».")


class EmailDejaPris(ValueError):
    """L'email a déjà un compte.

    C'est une ValueError comme les autres refus : la page d'administration
    montre son message tel quel. La page d'inscription, elle, la reconnaît et
    donne un message général, qui ne dit pas que l'email a déjà un compte.
    """


def creer_un_compte(email: str, mot_de_passe: str, role: str = "utilisateur") -> int:
    """Enregistre un nouveau compte dans la base, et rend son numéro.

    Un email sans « @ » ou trop long, un mot de passe trop court ou trop long,
    un rôle inconnu : ValueError, avec un message clair. Un email qui a déjà
    un compte : EmailDejaPris, une sorte de ValueError.
    """
    # Le caractère nul, que PostgreSQL refuse dans un texte, compte comme un email invalide.
    if "@" not in email or "\x00" in email:
        raise ValueError("L'email doit contenir « @ ».")
    if len(email) > EMAIL_AU_PLUS:
        raise ValueError(f"L'email doit faire au plus {EMAIL_AU_PLUS} caractères.")
    if len(mot_de_passe) < LONGUEUR_MINIMUM:
        raise ValueError(f"Le mot de passe doit faire au moins {LONGUEUR_MINIMUM} caractères.")
    if len(mot_de_passe.encode()) > LONGUEUR_MAXIMUM:
        raise ValueError(f"Le mot de passe doit faire au plus {LONGUEUR_MAXIMUM} octets.")
    verifier_le_role(role)
    # bcrypt calcule l'empreinte avant l'envoi à la base : il tourne aussi quand
    # l'email est déjà pris. Les deux cas prennent donc à peu près le même temps.
    try:
        with connexion() as conn:
            identifiant = conn.execute(
                "INSERT INTO utilisateur (email, mot_de_passe_hache, role)"
                " VALUES (%s, %s, %s) RETURNING id",
                (email.strip().lower(), hacher(mot_de_passe), role),
            ).fetchone()[0]
    except psycopg.errors.UniqueViolation:
        raise EmailDejaPris("Cet email a déjà un compte.") from None
    log.info("Compte %s créé, rôle %s", identifiant, role)
    return identifiant


def trouver_un_compte(email: str) -> tuple[int, str] | None:
    """Rend (id, empreinte) du compte, ou None s'il n'existe pas."""
    with connexion() as conn:
        return conn.execute(
            "SELECT id, mot_de_passe_hache FROM utilisateur WHERE email = %s", (email.lower(),)
        ).fetchone()


def lire_le_role(email: str) -> tuple[int, str] | None:
    """Rend (id, rôle) du compte, ou None s'il n'existe pas."""
    with connexion() as conn:
        return conn.execute(
            "SELECT id, role FROM utilisateur WHERE email = %s", (email.lower(),)
        ).fetchone()


def lister_les_comptes() -> list[tuple[int, str, str]]:
    """Tous les comptes, rangés par email : (id, email, rôle)."""
    with connexion() as conn:
        return conn.execute("SELECT id, email, role FROM utilisateur ORDER BY email").fetchall()


def verrouiller_les_administrateurs(conn: psycopg.Connection) -> list[int]:
    """Rend les numéros des administrateurs, et verrouille leurs lignes.

    Le verrou dure jusqu'à la fin de la transaction : si deux administrateurs
    se retirent leur rôle au même instant, le second attend le premier, puis
    voit qu'il est le dernier. Il reste donc toujours un administrateur.
    """
    lignes = conn.execute(
        "SELECT id FROM utilisateur WHERE role = 'administrateur' FOR UPDATE"
    ).fetchall()
    return [ligne[0] for ligne in lignes]


def changer_le_role(identifiant: int, role: str) -> None:
    """Donne un nouveau rôle au compte.

    Un rôle inconnu, ou le dernier administrateur qui perdrait son rôle :
    ValueError. Un compte qui n'existe pas : LookupError.
    """
    verifier_le_role(role)
    with connexion() as conn:
        administrateurs = verrouiller_les_administrateurs(conn)
        if role != "administrateur" and administrateurs == [identifiant]:
            raise ValueError("Le dernier administrateur ne peut pas perdre son rôle.")
        ligne = conn.execute(
            "UPDATE utilisateur SET role = %s WHERE id = %s RETURNING id", (role, identifiant)
        ).fetchone()
        if ligne is None:
            raise LookupError("Ce compte n'existe pas.")
    log.info("Rôle du compte %s changé en %s", identifiant, role)


def supprimer_un_compte(identifiant: int, demandeur: int) -> None:
    """Supprime le compte, et son historique avec lui (ON DELETE CASCADE).

    « demandeur » est le numéro de l'administrateur qui demande. Supprimer son
    propre compte, ou le dernier administrateur : ValueError. Un compte qui
    n'existe pas : LookupError.
    """
    if identifiant == demandeur:
        raise ValueError("Un administrateur ne peut pas supprimer son propre compte.")
    with connexion() as conn:
        if verrouiller_les_administrateurs(conn) == [identifiant]:
            raise ValueError("Le dernier administrateur ne peut pas être supprimé.")
        ligne = conn.execute(
            "DELETE FROM utilisateur WHERE id = %s RETURNING id", (identifiant,)
        ).fetchone()
        if ligne is None:
            raise LookupError("Ce compte n'existe pas.")
    log.info("Compte %s supprimé", identifiant)


def main() -> None:
    """Crée un compte depuis le terminal ; avec --admin, un administrateur."""
    configurer_le_journal()  # pour que la création soit notée dans le journal
    parseur = argparse.ArgumentParser(description="Crée un compte de l'application.")
    parseur.add_argument("email")
    parseur.add_argument("--admin", action="store_true", help="crée un administrateur")
    arguments = parseur.parse_args()
    role = "administrateur" if arguments.admin else "utilisateur"
    mot_de_passe = getpass.getpass("Mot de passe (12 caractères au moins) : ")
    try:
        creer_un_compte(arguments.email, mot_de_passe, role)
    except ValueError as refus:
        sys.exit(str(refus))
    print(f"Compte créé : {arguments.email} ({role})")  # message pour la personne au terminal


if __name__ == "__main__":
    main()
