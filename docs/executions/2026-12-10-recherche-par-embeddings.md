# La recherche par embeddings, avec de faux vecteurs — 10 décembre 2026

**Les vecteurs de cet essai sont faux.** Ils sont tirés au hasard, avec la
bonne dimension (1 024 nombres) et normalisés comme ceux de Mistral. Aucun
appel n'est parti chez Mistral : la fonction `demander_des_vecteurs` est
remplacée par un tirage au hasard, dans un script d'essai gardé hors du dépôt
et recopié ci-dessous. L'essai vérifie la chaîne de bout en bout (calcul par
lots, rangement, reprise, lecture, produit, tri, lecture des sources) et
mesure les durées. Il ne dit rien de la qualité de la recherche : avec des
vecteurs au hasard, les sources trouvées n'ont aucun rapport avec la question.

Sur une base PostgreSQL 18 jetable, dans un conteneur à part
(`postgres:18-alpine`, publié sur le port 5548 de cet ordinateur), supprimé à
la fin avec ses données. Le mot de passe de l'essai ne figure pas ici :
`$DATABASE_URL` et `$SENAT_SOURCE_URL` le contiennent, lus dans un fichier
d'environnement hors du dépôt (`essai.env`). La base du Sénat est la même
copie que dans `2026-12-10-recherche-des-questions-proches.md`.

`psql` n'est pas installé sur le poste : les commandes `psql` ci-dessous sont
lancées dans le conteneur, `docker exec rag-vecteurs-pg psql -U parlia -d <base> -c "…"`.

## 1. La base : restaurer, collecter

```
$ time (docker exec -i rag-vecteurs-pg psql -U parlia -d senat_source -q < questions.sql 2>&1 | grep -c ERROR)
2
14,6 s au total
$ psql -d parlia < bloc1_donnees/schema.sql
$ time uv run --env-file essai.env python -m bloc1_donnees.collecte_base_senat
… INFO collecte_base_senat Terminé : 46622 questions de la base du Sénat rangées dans ParlIA
34,6 s au total
$ psql -d parlia -At -c "SELECT (SELECT count(*) FROM question), (SELECT count(*) FROM reponse),
    (SELECT count(*) FROM embedding_question)"
46622|31647|0
```

## 2. La commande, avant tout calcul

Sans vecteur en base, `repondre` le dit et renvoie vers la commande de calcul,
sans appeler Mistral :

```
$ env -u MISTRAL_API_KEY uv run --env-file essai.env python -m bloc2_service_ia.repondre "Fermeture des maternités en zone rurale"
2026-12-10 17:14:52,639 ERROR repondre Aucune question n'a encore de vecteur : lancer d'abord python -m bloc2_service_ia.calculer_les_embeddings
code de sortie : 1
```

## 3. Ce que le calcul enverrait à Mistral

Le script compte la longueur des textes que `calculer_les_embeddings`
enverrait, sans rien envoyer (lancé sur la base sans vecteur) :

```python
"""Longueur des textes que calculer_les_embeddings enverrait à Mistral (aucun envoi)."""

from bloc2_service_ia import calculer_les_embeddings as c

questions = c.lire_les_questions_a_calculer(None)
longueurs = [len(c.texte_pour_le_vecteur(titre, texte)) for _, titre, texte in questions]
total = sum(longueurs)
print(
    f"{len(longueurs)} textes ; {total} caractères en tout ; {total / len(longueurs):.0f} en moyenne ;"
    f" {sum(n >= 1500 for n in longueurs)} coupés à 1 500 ; plus long {max(longueurs)}"
)
```

```
$ PYTHONPATH=. DATABASE_URL=… .venv/bin/python longueurs.py
31647 textes ; 40540876 caractères en tout ; 1281 en moyenne ; 15991 coupés à 1 500 ; plus long 1502
```

Un lot de 16 textes fait donc au plus 16 × 1 502 = 24 032 caractères, de
l'ordre de 6 000 à 8 000 jetons, sous la limite de 16 384 jetons par requête.

## 4. Le calcul et la recherche, avec de faux vecteurs

Le script d'essai :

```python
"""Essai de bout en bout avec de FAUX vecteurs : aucun appel à Mistral.

demander_des_vecteurs est remplacée par une fonction qui tire des vecteurs au
hasard, de la bonne dimension, normalisés comme ceux de Mistral.
"""

import logging
import sys
import time

import numpy as np

from bloc2_service_ia import calculer_les_embeddings, configuration, repondre
from commun.journal import configurer_le_journal

hasard = np.random.default_rng()  # sans graine : des vecteurs différents à chaque lancement


def faux_vecteurs(textes, commande):
    v = hasard.standard_normal((len(textes), configuration.DIMENSION)).astype(np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


calculer_les_embeddings.demander_des_vecteurs = faux_vecteurs
repondre.demander_des_vecteurs = faux_vecteurs
configurer_le_journal()
logging.getLogger("calculer_les_embeddings").setLevel(logging.WARNING)  # pas une ligne par lot

if sys.argv[1] == "calculer":
    nombre = int(sys.argv[2]) if len(sys.argv) > 2 else None
    debut = time.perf_counter()
    total = calculer_les_embeddings.calculer(nombre)
    print(f"{total} faux vecteurs rangés en {time.perf_counter() - debut:.1f} s")
else:
    for essai in range(1, 6):
        debut = time.perf_counter()
        references, vecteurs = repondre.lire_les_vecteurs()
        lecture = time.perf_counter() - debut
        debut = time.perf_counter()
        similarites = vecteurs @ faux_vecteurs(["question"], "essai")[0]
        meilleures = np.argsort(-similarites)[: configuration.NOMBRE_DE_SOURCES]
        calcul = time.perf_counter() - debut
        debut = time.perf_counter()
        sources = repondre.lire_les_sources(
            {references[i]: float(similarites[i]) for i in meilleures}
        )
        sources_s = time.perf_counter() - debut
        print(
            f"essai {essai} : {len(references)} vecteurs {vecteurs.shape}, {vecteurs.nbytes // 1_000_000} Mo ;"
            f" lecture {lecture * 1000:.0f} ms, produit et tri {calcul * 1000:.1f} ms,"
            f" lecture des 5 sources {sources_s * 1000:.1f} ms"
        )
    print("première source :", sources[0].reference, f"similarité {sources[0].score:.3f}")
    debut = time.perf_counter()
    trouvees = repondre.chercher_les_questions_proches("Fermeture des maternités en zone rurale")
    print(
        f"chercher_les_questions_proches, en entier : {len(trouvees)} sources en {(time.perf_counter() - debut) * 1000:.0f} ms"
    )
```

Chaque ligne `$ essai_faux_vecteurs.py …` ci-dessous est lancée depuis le
dépôt par `PYTHONPATH=. DATABASE_URL=… .venv/bin/python essai_faux_vecteurs.py …`,
et le tableau vient de
`psql -d parlia -c "SELECT count(*), count(DISTINCT modele), min(length(vecteur)), max(length(vecteur)), pg_size_pretty(pg_total_relation_size('embedding_question')) FROM embedding_question"`.

Un premier passage court sur 100 questions, puis tout le reste, puis la
commande relancée, qui n'a plus rien à faire. Enfin cinq lectures des
vecteurs, chacune suivie du produit, du tri et de la lecture des cinq
sources, puis `chercher_les_questions_proches` en entier :

```
$ essai_faux_vecteurs.py calculer 100
100 faux vecteurs rangés en 0.1 s
$ essai_faux_vecteurs.py calculer
31547 faux vecteurs rangés en 27.7 s
$ essai_faux_vecteurs.py calculer   (relancé)
0 faux vecteurs rangés en 0.1 s
 count | count | min  | max  | pg_size_pretty 
-------+-------+------+------+----------------
 31647 |     1 | 4096 | 4096 | 171 MB
(1 row)

$ essai_faux_vecteurs.py chercher
2026-12-10 17:16:24,932 INFO repondre Source SEQ230506719 : similarité 0.143
2026-12-10 17:16:24,933 INFO repondre Source SEQ250203494 : similarité 0.139
2026-12-10 17:16:24,933 INFO repondre Source SEQ201118599 : similarité 0.121
2026-12-10 17:16:24,933 INFO repondre Source SEQ170124665 : similarité 0.115
2026-12-10 17:16:24,933 INFO repondre Source SEQ251006323 : similarité 0.112
essai 1 : 31647 vecteurs (31647, 1024), 129 Mo ; lecture 839 ms, produit et tri 11.4 ms, lecture des 5 sources 16.0 ms
essai 2 : 31647 vecteurs (31647, 1024), 129 Mo ; lecture 578 ms, produit et tri 11.8 ms, lecture des 5 sources 12.1 ms
essai 3 : 31647 vecteurs (31647, 1024), 129 Mo ; lecture 586 ms, produit et tri 4.0 ms, lecture des 5 sources 7.0 ms
essai 4 : 31647 vecteurs (31647, 1024), 129 Mo ; lecture 549 ms, produit et tri 3.9 ms, lecture des 5 sources 7.3 ms
essai 5 : 31647 vecteurs (31647, 1024), 129 Mo ; lecture 799 ms, produit et tri 7.2 ms, lecture des 5 sources 7.1 ms
première source : SEQ191113146 similarité 0.131
chercher_les_questions_proches, en entier : 5 sources en 712 ms
```

**Ce qu'on en tire.**

- La reprise marche : après 100 vecteurs, le second passage ne calcule que les
  31 547 restants, et le troisième ne trouve plus rien à faire.
- Chaque vecteur fait bien 4 096 octets : 1 024 nombres de 4 octets. La table
  pèse 171 Mo pour 31 647 vecteurs, index compris.
- Sans Mistral, ranger 31 547 vecteurs prend 27,7 secondes : le temps de la
  base seule. Avec Mistral, il faudra ajouter la durée des 1 978 appels.
- Une recherche lit 129 Mo de vecteurs en 0,55 à 0,84 seconde. Le produit
  matrice-vecteur et le tri prennent de 4 à 12 millisecondes, et la lecture
  des cinq sources de 7 à 16 millisecondes. `chercher_les_questions_proches`
  prend 712 millisecondes en tout. La lecture des vecteurs coûte presque tout
  le temps ; c'est acceptable pour une commande lancée à la main.
- Avec des vecteurs au hasard, les plus grandes similarités sont d'environ
  0,11 à 0,14. Ce nombre ne sert pas à régler le seuil : de vrais vecteurs de
  questions sur des sujets voisins seront bien plus proches.

## 5. Ce qui reste à faire

- Calculer les vrais vecteurs, avec la clé de Mistral, puis régler
  `SEUIL_DE_PROXIMITE` avec les similarités écrites dans le journal par
  `repondre`.
- Vérifier que le point d'accès européen sert bien `mistral-embed-2312`
  (`python -m bloc2_service_ia.verifier_l_acces`).
