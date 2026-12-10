"""Bloc 2 — Préparer le texte d'une question avant de le donner au modèle.

Le texte publié par le Sénat commence presque toujours par une formule :

    « M. Jean Dupont attire l'attention de M. le ministre de l'intérieur sur … »

Elle nomme deux choses que le modèle ne doit pas lire :
- l'auteur : le modèle apprendrait les habitudes d'un sénateur, pas le sujet
  de la question ;
- le ministre choisi au dépôt : le modèle apprendrait à le recopier. Or, en
  service, ce choix n'est pas encore fait : c'est lui que l'outil aide à faire.

La règle, simple : on cherche la civilité de l'auteur (« M. », « Mme »…) dans
le début du texte, puis le premier mot qui ouvre le sujet (« sur », « au
sujet », « si », « que »…), et on retire tout ce qui est avant. Sur les
47 555 questions écrites depuis 2017 de la base du 9 décembre 2026, elle
raccourcit 99,2 % des textes, et la formule reste entière dans 0,78 %
(docs/executions/2026-12-09-base-du-jour.md).

Limite mesurée : « que » est aussi un pronom relatif. Quand rien n'ouvre le
sujet avant lui, un « que » placé après un nom (« le nombre de réservistes
que compte… ») coupe le sujet trop loin : environ 28 textes sur 47 555,
relevés à la main parmi les 623 que « que » coupe autrement. « alors que »,
« ainsi que » et « tandis que » (33 textes) n'ouvrent pas le sujet.

La base, elle, garde le texte tel que le Sénat l'a publié.

La même fonction prépare le texte à l'entraînement (entrainer.py) et à la
prédiction (api_modele.py) : le modèle voit toujours un texte préparé de la
même façon.
"""

import re

# La civilité de l'auteur, cherchée dans les 300 premiers caractères : quelques
# textes commencent par une phrase (« Sa question écrite du … n'ayant pas obtenu
# de réponse, M. X … »). (?<![\w.]) : le « M. » de « P.M.E. » n'est pas une civilité.
CIVILITE = re.compile(r"(?<![\w.])(?:M\.|Mme|MM\.|Mmes) ")
DEBUT_MAX_DE_LA_CIVILITE = 300

# Le mot qui ferme la formule et ouvre le sujet, cherché dans les 400 caractères
# après la civilité (la formule en fait une centaine, d'après la mesure).
# « que » et « qu' » : « M. X expose à M. le ministre de Y que les communes… ».
# Sans eux, la formule resterait dans 1,5 % des textes, ou la coupe tomberait sur un
# « sur » plus loin, au milieu du sujet (docs/executions/2026-12-09-base-du-jour.md).
# Sauf « alors que », « ainsi que », « tandis que » : ils sont au milieu d'une
# phrase, pas à la fin de la formule (« … des AESH, alors que la rentrée
# approche » perdrait tout son sujet).
OUVERTURE_DU_SUJET = re.compile(
    r"\s(?:sur|au sujet|à propos|concernant|quant|s'agissant|si|s'il|s’il|"
    r"les termes|suite à|à la suite)\b"
    r"|(?<!\balors)(?<!\bainsi)(?<!\btandis)\s(?:que|qu'|qu’)\b"
)
LONGUEUR_MAX_DE_LA_FORMULE = 400


def retirer_la_formule(texte: str | None) -> str:
    """Rend le texte sans la formule d'ouverture, ou le texte entier si elle n'est pas trouvée."""
    if not texte:
        return ""
    texte = texte.strip()
    civilite = CIVILITE.search(texte, 0, DEBUT_MAX_DE_LA_CIVILITE)
    if civilite is None:
        return texte
    sujet = OUVERTURE_DU_SUJET.search(
        texte, civilite.end(), civilite.end() + LONGUEUR_MAX_DE_LA_FORMULE
    )
    if sujet is None:
        return texte
    return texte[sujet.end() :].strip()


def preparer(titre: str, texte: str | None = None) -> str:
    """Le document que lit le modèle : le titre, puis le texte sans sa formule."""
    return f"{titre} {retirer_la_formule(texte)}".strip()
