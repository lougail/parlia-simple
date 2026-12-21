# Incident · Après un remaniement, les questions d'un nouveau ministère sont ignorées en silence

- Ticket : https://github.com/lougail/parlia-simple/issues/4
- Découvert et corrigé le 8 décembre 2026, en développement, sur une base jetable.
- Gravité : moyenne. Aucun service ne tombe, mais le modèle apprend sur de
  moins en moins de questions récentes, sans que personne le sache.

## Le symptôme

Après un remaniement, le Gouvernement crée un ministère dont le nom n'est pas
encore dans `bloc1_donnees/perimetres.csv`. Les questions adressées à ce
ministère sont collectées, puis disparaissent de l'entraînement :

- la collecte se termine sans erreur ni avertissement ;
- l'entraînement annonce le même nombre d'exemples qu'avant ;
- ni Prometheus ni Grafana ne montrent quoi que ce soit.

## La reproduction

Sur une base jetable (PostgreSQL 18 dans un conteneur à part), remplie par la
collecte du fichier CSV, un petit script range une question dont le ministère
porte un nom nouveau, inventé sur le modèle d'un remaniement : « Santé,
solidarités et territoires ». Il appelle la vraie fonction de rangement,
`collecte.charger`. Puis on relance l'entraînement.

Résultat avant le correctif :

- la question est rangée, et son ministère est créé **sans périmètre**
  (`perimetre` vide) ;
- **aucune ligne du journal** ne le dit ;
- l'entraînement lit 1 983 questions écrites qui ont un périmètre et écarte
  celle-ci ; son journal annonce 1 979 exemples (après le retrait des
  périmètres de moins de 10 questions) sans parler de la question écartée.

Le script et ses sorties sont dans
`docs/executions/2026-12-08-incident-remaniement.md`.

## Le débogage

On a suivi la question d'une pièce à l'autre, pour trouver où elle se perd.

1. **La collecte** (`bloc1_donnees/collecte.py`, `id_du_ministere`) range le
   périmètre avec `perimetres.get(nom)`. Pour un nom absent, `get` rend
   `None`, et PostgreSQL range `NULL`. C'est voulu : on ne devine pas un
   périmètre. Mais rien n'est journalisé.
2. **L'entraînement** (`bloc2_modele/entrainer.py`) garde les questions avec
   `m.perimetre IS NOT NULL`. Le filtre est juste : une question sans
   périmètre n'a pas d'étiquette à apprendre. Mais le journal compte les
   exemples gardés, jamais ceux qui sont écartés.
3. **La base** sait : une requête qui cherche les ministères sans périmètre
   trouve « Santé, solidarités et territoires », avec 1 question. Mais
   personne ne pose cette question à la base.
4. **La surveillance** ne mesure rien là-dessus : la page `/metrics` de l'API
   de données n'a aucune ligne sur les ministères, et `monitoring/alertes.yml`
   n'a que trois alertes (service arrêté, erreurs 5xx, confiance du modèle).

Le contrôle des données de la chaîne du modèle
(`bloc2_modele/verifier_les_donnees.py`) refuse déjà un ministère sans
périmètre, mais il tourne sur GitHub, une fois par semaine, sur le fichier
public : il ne voit pas la base du poste ni celle d'une préproduction.

Chaque étape est écrite en commentaire du ticket, avec la commande et sa sortie.

## La cause

Un nom de ministère absent de `perimetres.csv` donne un périmètre vide, et
**aucune des trois pièces (collecte, entraînement, surveillance) ne le
signale**. Le rattachement manquant est normal juste après un remaniement :
le problème, c'est le silence.

## La solution, étape par étape

1. **Un test qui échoue d'abord** (`tests/test_remaniement.py`, 8 tests) : la
   collecte doit nommer le ministère inconnu dans un avertissement, `/metrics`
   doit publier le nombre de ministères sans périmètre, et la règle
   d'alerte doit exister. Avant le correctif : 7 échecs sur 8.
2. **La collecte prévient.** Une nouvelle fonction, `ministeres_inconnus`,
   liste une fois chacun les noms du tableau absents de `perimetres.csv`.
   `charger` écrit un avertissement qui les nomme, avec leur nombre :

   ```
   WARNING collecte 1 ministère(s) sans périmètre, à ajouter dans perimetres.csv : Santé, solidarités et territoires
   ```

3. **L'API de données publie le nombre.** `/metrics` gagne la mesure
   `parlia_ministeres_sans_perimetre`, lue dans la base à chaque passage de
   Prometheus. Si la base ne répond pas, la mesure vaut NaN (« inconnue ») et
   `/metrics` répond quand même.
4. **Prometheus sonne.** La règle `MinistereSansPerimetre` passe à
   « firing » quand la mesure dépasse 0 pendant 1 minute. Grafana gagne un
   panneau « ministères sans périmètre (0 attendu) ».
5. **On vérifie.** Les 8 tests passent. Rejouée, la reproduction écrit
   l'avertissement. Dans un Prometheus jetable, l'alerte est passée à
   « firing » ; la capture de son API est dans
   `docs/executions/2026-12-08-incident-remaniement.md`.

## Ce qu'il faut faire quand l'alerte sonne

1. Lire le nom dans le journal de la collecte, ou dans la base :
   `SELECT nom FROM ministere WHERE perimetre IS NULL;`
2. Ajouter une ligne `nom;perimetre` dans `bloc1_donnees/perimetres.csv`
   (pull request, comme tout changement).
3. Relancer la collecte qui a apporté ce nom (`collecte.py` pour le fichier
   CSV, `collecte_base_senat.py` pour la base du Sénat) : le rangement remplit
   le périmètre des ministères déjà en base. La mesure retombe à 0 et
   l'alerte s'éteint. Pendant l'essai, c'est le script de reproduction qui a
   rangé la question une seconde fois, avec la même fonction de rangement.
4. Relancer l'entraînement : les questions du nouveau ministère reviennent
   dans les exemples. Mesuré le 21 décembre 2026 :
   `docs/executions/2026-12-21-incident-apres-rattachement.md`.

## Ce qu'on en retient

Un filtre qui écarte des données doit dire combien il en écarte. Ici, une
ligne de journal et une mesure suffisent pour transformer une perte silencieuse
en alerte.
