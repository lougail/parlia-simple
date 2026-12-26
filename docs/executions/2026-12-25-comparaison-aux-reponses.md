# Le modèle comparé aux vraies réponses, le 25 décembre 2026

Le modèle en place a été entraîné le 9 décembre. Depuis, le gouvernement a
répondu à d'autres questions. Cet essai demande au modèle ses trois
propositions pour ces questions, et les compare au ministère qui a répondu.

## 1. Les questions comparées

La collecte du 25 décembre a fait passer la base de 32 285 à 32 442 questions
écrites avec une réponse, soit 157 de plus. Voici les dates de réponse les plus
récentes de la base :

| Réponse datée du | Questions | Connue le 9 décembre |
|---|---:|---|
| 10 décembre | 52 | Oui |
| 17 décembre | 90 | Non |
| 24 décembre | 44 | Non |
| 31 décembre | 23 | Non |

Les trois dernières lignes font 157. Les 52 réponses du 10 décembre étaient
donc déjà dans la base le 9 : le Sénat donne les réponses quelques jours avant
leur date de parution. Le modèle a pu les apprendre. Le script laisse donc
passer une semaine après l'entraînement, et ne compare que les suivantes.

## 2. Le résultat

L'essai tourne sur une copie jetable des tables `ministere`, `question` et
`reponse`, avec le modèle en place :

```bash
uv run python -m bloc2_modele.comparer_aux_reponses 2026-12-09
```

```
INFO comparer_aux_reponses Questions : 157 ; bon ministère en premier 114 (73 %), dans les trois 150 (96 %)
INFO comparer_aux_reponses Dont réadressées : 32 ; bon ministère en premier 16 (50 %), dans les trois 30 (94 %)
```

| | Questions | En premier | Dans les trois |
|---|---:|---:|---:|
| Toutes | 157 | 114 (73 %) | 150 (96 %) |
| Réadressées : un autre ministère que celui du dépôt a répondu | 32 | 16 (50 %) | 30 (94 %) |

**Ce que ça dit.** Le modèle fait à peu près comme sur le test des douze
derniers mois (71 et 94 sur 100). Rien ne montre qu'il se dégrade. Pour les
questions réadressées, le ministère qui a fini par répondre était dans les
trois propositions 30 fois sur 32. C'est un petit nombre : sur les douze
derniers mois, avec 370 questions, c'est 88,6 fois sur 100
(`notebooks/02-entrainer-et-comparer.ipynb`, section 14).

**Ce que ça ne dit pas.** 157 questions, c'est peu : quelques points d'écart
peuvent venir du hasard. L'essai donne au modèle le titre et le texte : avec le
titre seul, il ferait moins bien (README, « Bloc 2 »). Et le sénateur, lui, avait
choisi le bon ministère 125 fois sur 157 (80 % ; les 157 ont toutes un ministère
de dépôt connu), plus souvent que le premier choix du modèle. C'est pour cela que
l'application montre trois propositions et laisse choisir.

## 3. Les cas limites

| Commande | Résultat |
|---|---|
| Avec la date `2026-12-25` | « Aucune réponse nouvelle depuis cet entraînement : rien à comparer » |
| Avec la date `demain` | La date est refusée, code de sortie 2 |

Les autres cas (modèle absent, date absente, ministère de dépôt inconnu) sont
dans `tests/test_comparer_aux_reponses.py`.

## 4. Les tests

Avec une base jetable : 639 tests réussis, 98 % de couverture, 27 lignes non
couvertes sur 1 759. Les 10 tests de plus sont ceux de cette comparaison.
