# Le service d'IA (Mistral Small 4) — 8 décembre 2026

Deux parties. La première est faite : les trois commandes tournent de bout en
bout sur de vraies questions, contre une API de Mistral **simulée**. La seconde
attend la mesure réelle, que Louis lance avec sa clé.

## 1. L'essai contre une API simulée

- Branche `service-ia`, partie de `main` au commit `30a9331`, passage du 8 décembre
  à 11 h 40, après la relecture.
- Base jetable : `postgres:18-alpine` sur `127.0.0.1:5444`, schéma de
  `bloc1_donnees/schema.sql`, remplie par la collecte du fichier CSV du Sénat
  (`python -m bloc1_donnees.collecte`, le 8 décembre à 11 h 28 : 5 230 questions,
  dont 4 132 écrites, 1 983 avec réponse et 2 149 sans). Ce fichier ne donne que
  le titre des questions, pas leur texte.
- La fausse API est dans `docs/executions/2026-12-08-service-ia-simule.py`. Elle
  donne la bonne réponse, sauf à dessein : un 429 au premier appel, une réponse
  hors liste, un refus, une erreur 503, et un mauvais portefeuille (« Travail et
  solidarités ») tous les cinq appels. **Les chiffres du service ci-dessous ne
  disent donc rien du vrai service.** Ceux du modèle maison sont réels, sur ces
  titres seuls.

### La mesure

```
DATABASE_URL=postgresql://parlia:parlia@localhost:5444/parlia PYTHONPATH=. uv run python docs/executions/2026-12-08-service-ia-simule.py mesurer
```

Le journal, sans les 92 lignes « Appel au service d'IA » (91 réponses et l'erreur 503) :

```
2026-12-08 11:40:28,145 INFO mesurer_service_ia 92 questions tirées sur 1983
2026-12-08 11:40:28,387 INFO mesurer_service_ia Modèle maison entraîné sans les questions tirées
2026-12-08 11:40:28,388 WARNING service_ia Service d'IA : 429, nouvel essai dans 10 s
2026-12-08 11:40:28,390 WARNING mesurer_service_ia SEQ260107434 : Service d'IA : erreur 503, voir la console de Mistral
2026-12-08 11:40:28,419 INFO mesurer_service_ia Réponses brutes : /private/tmp/parlia-simple-service-ia/resultats/mesure-2026-12-08T11-40-28.jsonl ; résumé : /private/tmp/parlia-simple-service-ia/resultats/mesure-2026-12-08T11-40-28.md
```

Trois des lignes « Appel au service d'IA », telles qu'écrites (ni titre, ni texte, ni clé) :

```
2026-12-08 11:40:28,388 INFO service_ia Appel au service d'IA : hors liste, 0.00 s, 1441 jetons en entrée, 12 en sortie, 0.000246 $, simule-2
2026-12-08 11:40:28,389 INFO service_ia Appel au service d'IA : refus, 0.00 s, 1430 jetons en entrée, 12 en sortie, 0.000244 $, simule-3
2026-12-08 11:40:28,389 INFO service_ia Appel au service d'IA : étiquette, 0.00 s, 1419 jetons en entrée, 12 en sortie, 0.000242 $, simule-4
```

Le résumé écrit dans `resultats/mesure-2026-12-08T11-40-28.md` (92 questions et
non 96 : Outre-mer et Fonction publique n'ont que 2 questions écrites avec réponse
dans ce fichier) :

```
- Commande : `python -m bloc2_service_ia.mesurer`
- Service : mistral-small-2603, https://api.eu.mistral.ai/v1/chat/completions
- Consigne : consigne-v1, température 0
- Questions : 92 (4 au plus par portefeuille, graine 20261208), 24 portefeuilles

| | Service d'IA | Modèle maison |
|---|---:|---:|
| Exactitude | 0.772 | 0.5 |
| F1 macro | 0.827 | 0.457 |
| Pire portefeuille (son F1) | Travail et solidarités (0.32) | Fonction publique (0.0) |

- Étiquettes : 89, refus : 1, hors liste : 1, erreurs : 1
- Jetons : 130050 en entrée, 1092 en sortie
- Durée : 0.0 s d'appels, 0.3 s en tout
- Coût estimé : 0.0222 $ (jetons × prix public, 0.165 $ et 0.660 $ par million)

Les confusions les plus fréquentes du service (attendu → proposé, nombre) :

- Transition écologique → Travail et solidarités : 2
- Premier ministre → Travail et solidarités : 2
- Logement et ville → Travail et solidarités : 2
- Intérieur → Travail et solidarités : 1
- Comptes publics → Travail et solidarités : 1
```

Ce que l'essai montre : le tirage (4 au plus par portefeuille), le modèle maison
entraîné sans les questions tirées, le 429 suivi d'un seul nouvel essai, la
réponse hors liste et le refus comptés sans être rangés comme étiquettes,
l'erreur 503 comptée sans arrêter la mesure, les deux fichiers écrits dans
`resultats/`, et 92 lignes ajoutées au fichier des appels, dont une au statut
« erreur » pour le 503. Après l'étiquetage, le fichier compte 100 appels (et
son en-tête), dont 2 au statut « erreur ».

### L'étiquetage, puis la validation

```
DATABASE_URL=postgresql://parlia:parlia@localhost:5444/parlia PYTHONPATH=. uv run python docs/executions/2026-12-08-service-ia-simule.py etiqueter --nombre 8
```

```
2026-12-08 11:40:31,207 WARNING service_ia Service d'IA : 429, nouvel essai dans 10 s
2026-12-08 11:40:31,207 WARNING etiqueter SEQ261210978 : hors liste, rien n'est rangé
2026-12-08 11:40:31,208 WARNING etiqueter SEQ261210979 : refus, rien n'est rangé
2026-12-08 11:40:31,250 WARNING etiqueter SEQ261210983 : Service d'IA : erreur 503, voir la console de Mistral
2026-12-08 11:40:31,271 INFO etiqueter Bilan du passage : {'appels_reussis': 7, 'appels_en_erreur': 1, 'etiquettes': 5, 'hors_liste': 1, 'refus': 1, 'jetons_entree': 10027, 'jetons_sortie': 84, 'duree_totale_s': 0.0, 'cout_estime_dollars': 0.0017}
```

La validation, avec la vraie commande, en tapant `v`, `r`, Entrée, `v`, puis `q` :

```
printf 'v\nr\n\nv\nq\n' | DATABASE_URL=postgresql://parlia:parlia@localhost:5444/parlia uv run python -m bloc2_service_ia.valider
```

```
2026-12-08 11:40:31,615 INFO valider SEQ261210980 : validée
2026-12-08 11:40:31,625 INFO valider SEQ261210981 : refusée
2026-12-08 11:40:31,634 INFO valider SEQ261210984 : validée
2026-12-08 11:40:31,635 INFO valider Décisions : {'validée': 2, 'refusée': 1, 'passée': 1}
```

La table, relue avec `psql` :

```
  reference   |      portefeuille      |       modele       | version_consigne |  statut   | decidee
--------------+------------------------+--------------------+------------------+-----------+---------
 SEQ261210980 | Intérieur              | mistral-small-2603 | consigne-v1      | validée   | t
 SEQ261210981 | Travail et solidarités | mistral-small-2603 | consigne-v1      | refusée   | t
 SEQ261210982 | Intérieur              | mistral-small-2603 | consigne-v1      | à valider | f
 SEQ261210984 | Intérieur              | mistral-small-2603 | consigne-v1      | validée   | t
 SEQ261210985 | Intérieur              | mistral-small-2603 | consigne-v1      | à valider | f
```

Cinq propositions rangées sur huit questions : la réponse hors liste, le refus
et l'erreur 503 n'ont rien rangé.

## 2. La mesure réelle — à compléter par Louis

D'abord, vérifier l'accès (sans coût : aucune question n'est envoyée) :

```bash
uv run --env-file .env python -m bloc2_service_ia.verifier_l_acces
```

Elle doit afficher « Accès vérifié : clé acceptée, mistral-small-2603 servi par
https://api.eu.mistral.ai/v1/models (… modèles) ».

Puis la mesure, depuis la racine du projet, avec la base complète du poste et la
clé dans `.env` :

```bash
uv run --env-file .env python -m bloc2_service_ia.mesurer
```

Ce qu'elle doit afficher : « 96 questions tirées sur … » (ou un peu moins), « Modèle
maison entraîné sans les questions tirées », une ligne « Appel au service d'IA »
par question, puis le résumé. Recopier ici le contenu de
`resultats/mesure-<date>.md`, et noter la date, le commit et le coût affiché par
la page Usage de la console de Mistral.

- Sortie de `verifier_l_acces` : à compléter
- Date et commit : à compléter
- Résumé : à compléter
- Coût vu dans la console : à compléter
