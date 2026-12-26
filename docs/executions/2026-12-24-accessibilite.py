"""Essai d'accessibilité des pages de l'application, dans un vrai navigateur.

Pour chaque page, le script :
1. lance axe-core, un outil qui cherche les défauts d'accessibilité ;
2. appuie sur la touche Tab du début à la fin de la page, et regarde si
   chaque élément atteint montre un contour ;
3. réduit la fenêtre à 720 pixels (un zoom de 200 % sur 1 440) puis à 320, et
   regarde si la page déborde sur le côté.

Il se connecte et pose une question au clavier seul, sans souris.

Avant : l'application tourne avec deux comptes d'essai, un utilisateur et un
administrateur, et le fichier `axe.min.js` est téléchargé (`npm i axe-core`).

    export ADRESSE=http://localhost:8002 AXE=node_modules/axe-core/axe.min.js
    export UTILISATEUR=... ADMINISTRATEUR=... MOT_DE_PASSE=...
    uv run --with playwright python docs/executions/2026-12-24-accessibilite.py

Il pose une vraie question : à lancer sur une copie d'essai. Il finit en erreur
si un contrôle échoue.
"""

import os
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ADRESSE = os.environ["ADRESSE"]
AXE = Path(os.environ["AXE"]).read_text(encoding="utf-8")
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]

ELEMENT_ACTIF = """() => {
  const e = document.activeElement;
  if (!e || e === document.body) return null;
  const s = getComputedStyle(e);
  const invisible = s.outlineStyle === 'none' || parseFloat(s.outlineWidth) === 0
    || s.outlineColor === 'transparent' || s.outlineColor.endsWith(', 0)');
  return [e.innerText.trim(), invisible ? 'aucun' : s.outlineWidth];
}"""


def parcourir_au_clavier(page: Page) -> list[list[str]]:
    """Appuie sur Tab jusqu'au retour au début, et rend les éléments atteints."""
    page.evaluate("document.activeElement.blur()")
    atteints: list[list[str]] = []
    for _ in range(60):
        page.keyboard.press("Tab")
        element = page.evaluate(ELEMENT_ACTIF)
        if element is None or (atteints and element[0] == "Aller au contenu"):
            return atteints
        atteints.append(element)
    sys.exit("Plus de 60 éléments : le parcours au clavier n'est pas fini.")


def aller_au_champ(page: Page, nom: str) -> None:
    """Appuie sur Tab jusqu'au champ demandé."""
    for _ in range(30):
        if page.evaluate("document.activeElement.name") == nom:
            return
        page.keyboard.press("Tab")
    sys.exit(f"Le champ {nom} ne s'atteint pas au clavier.")


def valider(page: Page) -> None:
    """Appuie sur Entrée, et attend la page suivante."""
    with page.expect_navigation():
        page.keyboard.press("Enter")


def se_connecter(page: Page, email: str) -> None:
    """Se connecte au clavier seul."""
    page.goto(f"{ADRESSE}/connexion")
    aller_au_champ(page, "email")
    page.keyboard.type(email)
    page.keyboard.press("Tab")
    page.keyboard.type(os.environ["MOT_DE_PASSE"])
    valider(page)


def controler(page: Page, nom: str) -> bool:
    """Fait les trois contrôles sur la page ouverte, et dit s'ils sont tenus."""
    page.evaluate(AXE)
    resultat = page.evaluate(
        "regles => axe.run(document, {runOnly: regles})"
        ".then(r => [r.passes.length, r.violations.map(v => v.id)])",
        REGLES,
    )
    atteints = parcourir_au_clavier(page)
    sans_contour = [texte for texte, contour in atteints if contour == "aucun"]
    largeurs = []
    for largeur in (720, 320):
        page.set_viewport_size({"width": largeur, "height": 900})
        largeurs.append(page.evaluate("document.documentElement.scrollWidth"))
    page.set_viewport_size({"width": 1440, "height": 900})
    print(
        f"{nom:26} axe : {resultat[0]} règles tenues, défauts {resultat[1]} | "
        f"clavier : {len(atteints)} éléments, sans contour {sans_contour} | "
        f"largeur : {largeurs[0]} sur 720, {largeurs[1]} sur 320"
    )
    return not resultat[1] and not sans_contour and largeurs == [720, 320]


def main() -> None:
    """Contrôle les six pages, avec la page d'accueil avant et après une question."""
    with sync_playwright() as outil:
        tenus = []
        navigateur = outil.chromium.launch(channel="chrome")
        print("Chrome", navigateur.version)
        page = navigateur.new_page(viewport={"width": 1440, "height": 900})
        for chemin in ("connexion", "inscription"):
            page.goto(f"{ADRESSE}/{chemin}")
            tenus.append(controler(page, chemin))

        se_connecter(page, os.environ["UTILISATEUR"])
        tenus.append(controler(page, "accueil"))
        page.goto(ADRESSE)
        aller_au_champ(page, "titre")
        page.keyboard.type("Lutte contre la prolifération du frelon asiatique")
        page.keyboard.press("Tab")
        page.keyboard.press("Tab")
        valider(page)
        tenus.append(controler(page, "accueil, propositions"))
        page.goto(f"{ADRESSE}/reponses")
        tenus.append(controler(page, "réponses"))
        page.goto(f"{ADRESSE}/administration")
        tenus.append(controler(page, "accès refusé"))

        page = navigateur.new_page(viewport={"width": 1440, "height": 900})
        se_connecter(page, os.environ["ADMINISTRATEUR"])
        page.goto(f"{ADRESSE}/administration")
        tenus.append(controler(page, "administration"))
        navigateur.close()
    if not all(tenus):
        sys.exit("Un contrôle au moins a échoué.")


if __name__ == "__main__":
    main()
