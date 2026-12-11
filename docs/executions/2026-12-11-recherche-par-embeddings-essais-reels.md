# La recherche par embeddings, essais réels — 11 décembre 2026

Sur mon poste, avec ma base (`docker compose`, PostgreSQL 18) et ma clé
Mistral, lue dans `.env`. La base contient 48 653 questions, dont 32 285 ont
une réponse. Les commandes partent de la racine du dépôt.

L'essai du 10 décembre (`2026-12-10-recherche-par-embeddings.md`) avait été
fait avec de faux vecteurs, sans appeler Mistral. Celui-ci est le premier avec
de vrais vecteurs. Il répond à trois questions : le calcul marche-t-il, combien
coûte-t-il, et où placer le seuil de similarité.

## 1. Vérifier que Mistral sert le modèle d'embeddings

```
$ uv run --env-file .env python -m bloc2_service_ia.verifier_l_acces
2026-12-11 08:44:21,939 INFO verifier_l_acces Accès vérifié : clé acceptée, mistral-small-2603 et mistral-embed-2312 servis par https://api.eu.mistral.ai/v1/models (227 modèles)
```

Le point d'accès européen sert donc bien `mistral-embed-2312`.

## 2. Créer la table des vecteurs

```
$ docker compose exec -T db psql -U parlia -d parlia < bloc1_donnees/schema.sql
CREATE TABLE
NOTICE:  relation "ministere" already exists, skipping
NOTICE:  relation "question" already exists, skipping
CREATE TABLE
NOTICE:  column "texte" of relation "question" already exists, skipping
ALTER TABLE
NOTICE:  relation "question_date_idx" already exists, skipping
CREATE INDEX
CREATE TABLE
NOTICE:  relation "reponse" already exists, skipping
CREATE TABLE
NOTICE:  relation "proposition_service_ia" already exists, skipping
CREATE TABLE
```

Seule `embedding_question` est nouvelle : c'est le seul `CREATE TABLE` sans
message « already exists ». Ma base gardait aussi la colonne de la recherche
par mots, qui ne sert plus :

```
$ docker compose exec -T db psql -U parlia -d parlia -c "ALTER TABLE question DROP COLUMN IF EXISTS recherche"
ALTER TABLE
```

## 3. Calculer les vecteurs

D'abord cent questions, pour voir que tout marche :

```
$ uv run --env-file .env python -m bloc2_service_ia.calculer_les_embeddings --nombre 100
2026-12-11 08:47:23,602 INFO calculer_les_embeddings 100 question(s) sans vecteur
2026-12-11 08:47:24,070 INFO service_ia Appel au service d'IA : vecteurs, 0.45 s, 5678 jetons en entrée, 0 en sortie, 0.000625 $, 8fb917ae5a2a463891e8de0f406a2288
2026-12-11 08:47:24,310 INFO calculer_les_embeddings 16 vecteurs rangés sur 100
[…]
2026-12-11 08:47:27,487 INFO service_ia Appel au service d'IA : vecteurs, 0.34 s, 1617 jetons en entrée, 0 en sortie, 0.000178 $, 038ffbca2bdf4aa0917cd4ab91aac964
2026-12-11 08:47:27,513 INFO calculer_les_embeddings 100 vecteurs rangés sur 100
2026-12-11 08:47:27,515 INFO calculer_les_embeddings Terminé : 100 vecteurs rangés
```

Puis toutes les autres. La commande saute les cent déjà faites :

```
$ uv run --env-file .env python -m bloc2_service_ia.calculer_les_embeddings
[…]
2026-12-11 09:11:18,733 INFO service_ia Appel au service d'IA : vecteurs, 0.58 s, 6477 jetons en entrée, 0 en sortie, 0.000712 $, 663f0284272f41e098e1bf2d9ca16238
2026-12-11 09:11:18,781 INFO calculer_les_embeddings 32176 vecteurs rangés sur 32185
2026-12-11 09:11:19,402 INFO service_ia Appel au service d'IA : vecteurs, 0.61 s, 3732 jetons en entrée, 0 en sortie, 0.000411 $, 69090cd0f84b4fd0abad2ef33b098de6
2026-12-11 09:11:19,433 INFO calculer_les_embeddings 32185 vecteurs rangés sur 32185
2026-12-11 09:11:19,433 INFO calculer_les_embeddings Terminé : 32185 vecteurs rangés
```

Ce que la base contient ensuite : un vecteur par question répondue, chacun de
4 096 octets (1 024 nombres de 4 octets), et plus aucune question à calculer.

```
$ docker compose exec -T db psql -U parlia -d parlia -At -c "SELECT count(*), min(octet_length(vecteur)), max(octet_length(vecteur)), string_agg(DISTINCT modele, ',') FROM embedding_question"
32285|4096|4096|mistral-embed-2312
$ docker compose exec -T db psql -U parlia -d parlia -At -c "SELECT count(*) FROM reponse r LEFT JOIN embedding_question e ON e.reference = r.reference WHERE e.reference IS NULL"
0
```

Le coût réel se lit dans le fichier des appels, qui garde une ligne par appel
à Mistral. Dans ce fichier, la colonne 2 est la commande, la 8 les jetons en
entrée, la 10 le coût en dollars.

```
$ awk -F, '$2=="calculer_les_embeddings"{n++; j+=$8; c+=$10; if(!d) d=$1; f=$1} END{printf "%d appels, %d jetons, %.3f dollars, de %s à %s\n", n, j, c, d, f}' resultats/appels-service-ia.csv
2019 appels, 12417656 jetons, 1.366 dollars, de 2026-12-11T08:47:24 à 2026-12-11T09:11:19
```

Soit 1,37 $ pour 32 285 questions, en 24 minutes, sans une erreur. L'estimation
du 10 décembre donnait de 1,10 $ à 1,50 $.

## 4. Où placer le seuil

J'ai tapé seize questions : dix sur des sujets que le Sénat traite, six sans
rapport. Pour chacune, un script demande son vecteur à Mistral (un seul appel
pour les seize, sans demander de réponse) et relève la similarité des cinq
questions les plus proches. Le script est à la fin de cette page.

```
$ PYTHONPATH=. uv run --env-file .env python essai_seuil.py resultats/essai-seuil-2026-12-11.txt
2026-12-11 11:15:28,392 INFO service_ia Appel au service d'IA : vecteurs, 0.61 s, 261 jetons en entrée, 0 en sortie, 0.000029 $, 6f9de9dc2a33401f894d166a89e50690
Écrit : resultats/essai-seuil-2026-12-11.txt (16 questions)
```

| Question tapée | Genre | Meilleure similarité | Cinquième |
|---|---|---|---|
| Quelles aides pour les agriculteurs touchés par la sécheresse ? | dans le sujet | 0,884 | 0,870 |
| Fermeture des maternités en zone rurale | dans le sujet | 0,841 | 0,821 |
| Comment lutter contre les déserts médicaux ? | dans le sujet | 0,891 | 0,860 |
| Le prix de l'électricité pour les communes | dans le sujet | 0,844 | 0,825 |
| Que fait l'éducation nationale contre le harcèlement scolaire ? | dans le sujet | 0,887 | 0,875 |
| Le frelon asiatique menace les apiculteurs | dans le sujet | 0,904 | 0,885 |
| La sécurité des passages à niveau | dans le sujet | 0,894 | 0,814 |
| La retraite des agriculteurs est-elle revalorisée ? | dans le sujet | 0,880 | 0,877 |
| Fermeture de classes dans les écoles rurales | dans le sujet | 0,886 | 0,871 |
| Le coût de l'énergie pour les boulangers | dans le sujet | 0,869 | 0,822 |
| Quelle est la meilleure recette de tarte aux pommes ? | hors sujet | 0,780 | 0,759 |
| Comment configurer le wifi de ma box internet à la maison ? | hors sujet | 0,797 | 0,769 |
| Qui a gagné la coupe du monde de football en 2018 ? | hors sujet | 0,796 | 0,766 |
| Quel temps fera-t-il demain à Lille ? | hors sujet | 0,772 | 0,761 |
| Comment réparer une chambre à air de vélo ? | hors sujet | 0,772 | 0,753 |
| Bonjour, comment vas-tu ? | hors sujet | 0,745 | 0,742 |

Hors sujet, la meilleure similarité va de 0,745 à 0,797. Dans le sujet, elle
va de 0,841 à 0,904, et la plus basse des cinquante sources est à 0,814. Les
deux groupes ne se croisent pas.

Je place le seuil à **0,81**. Il écarte les six questions hors sujet et garde
les cinquante sources des dix autres. Il est du côté bas de l'intervalle,
exprès : une question hors sujet gardée à tort coûte un appel, auquel Mistral
répond qu'il n'a rien trouvé (partie 5) ; une vraie question refusée à tort
perd sa réponse.

Deux limites. Seize questions, c'est peu. Et les similarités sont serrées :
la médiane de toute la base est déjà entre 0,68 et 0,75. Le seuil sépare une
question hors sujet d'une question du sujet ; il ne trie pas les sources entre
elles. Dans l'essai sur les maternités, une question sur les fermetures de
classes (0,821) a la même note qu'une question sur la maternité de Guingamp.

Le détail, question par question :

```
32285 vecteurs lus dans la base

### Quelles aides pour les agriculteurs touchés par la sécheresse ? (dans le sujet)
médiane de toute la base : 0.747
- 0.884 · SEQ180806603 · Soutien aux agriculteurs touchés par la sécheresse
- 0.874 · SEQ181007129 · Mesures d'aide auprès des départements touchés par la sécheresse
- 0.874 · SEQ190610970 · Accompagnement des agriculteurs face à la sécheresse
- 0.873 · SEQ220701397 · Question sur l'aide accordée aux agriculteurs après des intempéries
- 0.870 · SEQ191012450 · Mise en place d'aides aux agriculteurs en raison de la sécheresse exceptionnelle

### Fermeture des maternités en zone rurale (dans le sujet)
médiane de toute la base : 0.699
- 0.841 · SEQ190309589 · Conséquences des fermetures de maternités
- 0.823 · SEQ230305832 · Avenir des petites maternités
- 0.822 · SEQ230607131 · Inquiétude concernant la fermeture de la maternité de Péronne et d'autres maternités en Fr
- 0.821 · SEQ250504540 · Suspension prolongée des accouchements à la maternité de Guingamp et inégalités d'accès au
- 0.821 · SEQ250203074 · Fermeture de classes dans la ruralité

### Comment lutter contre les déserts médicaux ? (dans le sujet)
médiane de toute la base : 0.700
- 0.891 · SEQ171001553 · Lutte contre les déserts médicaux
- 0.889 · SEQ170124726 · Lutter contre les déserts médicaux
- 0.864 · SEQ180505090 · Désertification médicale
- 0.863 · SEQ220700149 · Désertification médicale et ses conséquences
- 0.860 · SEQ170700750 · Désertification médicale

### Le prix de l'électricité pour les communes (dans le sujet)
médiane de toute la base : 0.712
- 0.844 · SEQ230607104 · Prix de l'électricité
- 0.832 · SEQ221003187 · Prix de l'électricité et résidences sociales
- 0.829 · SEQ220700964 · Blocage du prix de l'électricité pour les collectivités
- 0.828 · SEQ220700420 · Difficultés des communes face à l'augmentation des prix de l'énergie
- 0.825 · SEQ200616815 · Tarifs réglementés de vente d'électricité

### Que fait l'éducation nationale contre le harcèlement scolaire ? (dans le sujet)
médiane de toute la base : 0.732
- 0.887 · SEQ210522960 · Harcèlement scolaire
- 0.879 · SEQ260207584 · Harcèlement scolaire
- 0.878 · SEQ221103816 · Lutte contre le harcèlement scolaire
- 0.877 · SEQ230104813 · Harcèlement scolaire
- 0.875 · SEQ210421943 · Harcèlement scolaire

### Le frelon asiatique menace les apiculteurs (dans le sujet)
médiane de toute la base : 0.714
- 0.904 · SEQ230607026 · Lutte contre le frelon asiatique
- 0.898 · SEQ171101794 · Frelons asiatiques
- 0.891 · SEQ240109781 · Prolifération du frelon asiatique
- 0.890 · SEQ240411231 · Endiguer la prolifération du frelon asiatique et préserver la filière apicole
- 0.885 · SEQ230607393 · Impact du frelon asiatique sur la filière apicole

### La sécurité des passages à niveau (dans le sujet)
médiane de toute la base : 0.719
- 0.894 · SEQ170901244 · Sécurité des passages à niveau
- 0.868 · SEQ180203012 · Sécurité sur le réseau ferroviaire
- 0.851 · SEQ241001210 · Responsabilité des maires au sujet des passages à niveau
- 0.833 · SEQ190912090 · Programme de sécurisation national
- 0.814 · SEQ251006297 · Difficultés rencontrées par les communes dans l'application de la réglementation relative 

### La retraite des agriculteurs est-elle revalorisée ? (dans le sujet)
médiane de toute la base : 0.735
- 0.880 · SEQ200113828 · Revalorisation des retraites agricoles
- 0.878 · SEQ190711229 · Retraites agricoles
- 0.877 · SEQ190912134 · Revalorisation des retraites agricoles
- 0.877 · SEQ171101813 · Revalorisation des retraites agricoles
- 0.877 · SEQ171102133 · Retraite des agriculteurs

### Fermeture de classes dans les écoles rurales (dans le sujet)
médiane de toute la base : 0.690
- 0.886 · SEQ250203074 · Fermeture de classes dans la ruralité
- 0.884 · SEQ180303814 · Fermetures de classes en milieu rural
- 0.877 · SEQ210220987 · Fermeture de classes
- 0.873 · SEQ250504746 · Fermetures de classes en milieu rural
- 0.871 · SEQ180203343 · Fermeture de classes en milieu rural

### Le coût de l'énergie pour les boulangers (dans le sujet)
médiane de toute la base : 0.699
- 0.869 · SEQ220902953 · Impact de la flambée des prix de l'énergie sur les boulangeries
- 0.837 · SEQ230205236 · Explosion du coût des granulés de bois et difficultés des entreprises, boulangers et artis
- 0.834 · SEQ221204486 · Détresse de la profession des artisans boulangers face à la hausse du prix de l'énergie
- 0.834 · SEQ221204309 · Conséquences dramatiques de la crise énergétique dans le secteur de la boulangerie
- 0.822 · SEQ230104788 · Aide aux boulangers

### Quelle est la meilleure recette de tarte aux pommes ? (hors sujet)
médiane de toute la base : 0.682
- 0.780 · SEQ230205479 · Avenir de la filière pomme
- 0.772 · SEQ210321627 · Difficultés des producteurs de pommes de terre
- 0.770 · SEQ230205276 · Avenir de la pomiculture
- 0.768 · SEQ220701499 · Difficultés d'écoulement de la pomme d'industrie française
- 0.759 · SEQ200616742 · Difficultés rencontrées par la filière cidricole

### Comment configurer le wifi de ma box internet à la maison ? (hors sujet)
médiane de toute la base : 0.693
- 0.797 · SEQ221103811 · Gestion des réseaux fibre pour l'accès à internet
- 0.771 · SEQ210220514 · Accès des foyers finistériens à un Internet à « bon haut débit »
- 0.771 · SEQ221204339 · Problèmes rencontrés dans le cadre de l'installation de la fibre optique
- 0.770 · SEQ220701209 · Branchements « sauvages » dans les armoires fibre
- 0.769 · SEQ220701487 · Déploiement de la fibre optique

### Qui a gagné la coupe du monde de football en 2018 ? (hors sujet)
médiane de toute la base : 0.708
- 0.796 · SEQ180706294 · Violences et dégradations commises à l'occasion de la victoire de l'équipe de France de fo
- 0.778 · SEQ250605037 · Réponse judiciaire apportée aux violences urbaines survenues dans la nuit du 31 mai 2025 à
- 0.772 · SEQ221103708 · Suivi des incidents ayant eu lieu au Stade de France lors de la finale de la ligue des cha
- 0.767 · SEQ180605408 · Primes versées aux médaillés olympiques et paralympiques
- 0.766 · SEQ251106862 · Reconnaissance et valorisation des qualifications des entraîneurs sportifs français exerça

### Quel temps fera-t-il demain à Lille ? (hors sujet)
médiane de toute la base : 0.699
- 0.772 · SEQ180404687 · Annonce de suppression de la desserte de Lille par les trains Thalys
- 0.764 · SEQ221003516 · Fortes rafales de vent de type tornades sur le secteur de Bapaume
- 0.762 · SEQ220701088 · Situation du tribunal judiciaire de Lille
- 0.761 · SEQ180203352 · Intempéries et transports
- 0.761 · SEQ230406514 · Problèmes liés à la modernisation et à l'extension de l'aéroport de Lille-Lesquin

### Comment réparer une chambre à air de vélo ? (hors sujet)
médiane de toute la base : 0.681
- 0.772 · SEQ200717222 · Simplification du chèque réparation pour encourager la pratique du vélo
- 0.756 · SEQ170700502 · Difficultés engendrées par Crit'air pour les propriétaires de véhicules extérieurs au disp
- 0.754 · SEQ201119139 · Traitement de la qualité de l'air à la fois en période de pandémie et au delà
- 0.754 · SEQ241001245 · Réparabilité et durabilité des véhicules électriques
- 0.753 · SEQ240209991 · Réparation des équipements électriques et électroniques

### Bonjour, comment vas-tu ? (hors sujet)
médiane de toute la base : 0.695
- 0.745 · SEQ170700632 · Situation des auxiliaires de vie scolaire
- 0.744 · SEQ210421996 · Avenir du réseau cuivre dans notre pays
- 0.743 · SEQ190610964 · Liaison Bretagne-Paris en train à grande vitesse
- 0.743 · SEQ180605778 · Pratique du bonneteau aux abords de la tour Eiffel
- 0.742 · SEQ220700693 · Besoin en formation pour les métiers du transport de voyageurs par car
```

## 5. Des réponses complètes, avant et après le réglage du seuil

Les deux premiers essais ont été faits avec le seuil à 0, pour voir les similarités.

La question qui échouait avec la recherche par mots (partie 6) :

```
$ uv run --env-file .env python -m bloc2_service_ia.repondre "Fermeture des maternités en zone rurale"
2026-12-11 09:35:52,095 INFO service_ia Appel au service d'IA : vecteurs, 0.29 s, 15 jetons en entrée, 0 en sortie, 0.000002 $, 505ff570b681443a989d29e6ccaba4db
2026-12-11 09:35:52,129 INFO repondre Source SEQ190309589 : similarité 0.841
2026-12-11 09:35:52,129 INFO repondre Source SEQ230305832 : similarité 0.823
2026-12-11 09:35:52,129 INFO repondre Source SEQ230607131 : similarité 0.822
2026-12-11 09:35:52,129 INFO repondre Source SEQ250504540 : similarité 0.821
2026-12-11 09:35:52,129 INFO repondre Source SEQ250203074 : similarité 0.821
2026-12-11 09:35:52,200 INFO repondre 5 question(s) proche(s) trouvée(s)
2026-12-11 09:35:54,571 INFO service_ia Appel au service d'IA : réponse, 2.37 s, 3704 jetons en entrée, 309 en sortie, 0.000815 $, a6deb9b1e70e48829b4916dbc346c491
Voici les éléments de réponse du Gouvernement concernant la fermeture des maternités en zone rurale, extraits des échanges au Sénat :

- En 2019, le ministère a indiqué vouloir renforcer l'accompagnement des femmes enceintes en zone rurale via des centres périnataux de proximité et améliorer l'accès aux transports ou à l'hébergement pour les accouchements [SEQ190309589].
- En 2023, le Gouvernement a précisé que le rapport de l'Académie de médecine sur la fermeture de petites maternités n'engageait pas sa politique, et qu'il privilégiait la sécurité et la proximité sans objectif de fermeture systématique [SEQ230305832].
- En 2023, pour la maternité de Péronne, le ministère a évoqué des fermetures ponctuelles liées à des tensions de personnel, tout en assurant un suivi des grossesses et une orientation des patientes [SEQ230607131].
- En 2025, concernant Guingamp, le ministère a souligné les mesures pour revaloriser les métiers de santé et améliorer la formation, mais sans réponse spécifique sur la réouverture de la maternité [SEQ250504540].

Aucun extrait ne mentionne de mesures concrètes récentes pour éviter la fermeture des maternités en zone rurale ou des chiffres actualisés sur leur nombre.

Sources :
- SEQ190309589 · Conséquences des fermetures de maternités · question du 2019-03-21, réponse du 2019-08-22
- SEQ230305832 · Avenir des petites maternités · question du 2023-03-16, réponse du 2023-05-18
- SEQ230607131 · Inquiétude concernant la fermeture de la maternité de Péronne et d'autres maternités en France · question du 2023-06-08, réponse du 2023-07-06
- SEQ250504540 · Suspension prolongée des accouchements à la maternité de Guingamp et inégalités d'accès aux soins en milieu rural · question du 2025-05-08, réponse du 2026-03-19
- SEQ250203074 · Fermeture de classes dans la ruralité · question du 2025-02-06, réponse du 2025-10-30
```

Quatre sources sur cinq parlent de maternités. La cinquième parle de
fermetures de classes : elle est dans la liste, et Mistral ne s'en sert pas.

Une question hors sujet :

```
$ uv run --env-file .env python -m bloc2_service_ia.repondre "Quelle est la recette de la tarte aux pommes ?"
2026-12-11 11:13:20,917 INFO service_ia Appel au service d'IA : vecteurs, 0.33 s, 16 jetons en entrée, 0 en sortie, 0.000002 $, f568b730a5e245cdbd586fb5bf944a44
2026-12-11 11:13:20,934 INFO repondre Source SEQ210321627 : similarité 0.795
2026-12-11 11:13:20,934 INFO repondre Source SEQ230205479 : similarité 0.791
2026-12-11 11:13:20,934 INFO repondre Source SEQ220701499 : similarité 0.789
2026-12-11 11:13:20,934 INFO repondre Source SEQ230205276 : similarité 0.786
2026-12-11 11:13:20,934 INFO repondre Source SEQ200616742 : similarité 0.775
2026-12-11 11:13:20,996 INFO repondre 5 question(s) proche(s) trouvée(s)
2026-12-11 11:13:21,758 INFO service_ia Appel au service d'IA : réponse, 0.76 s, 3537 jetons en entrée, 25 en sortie, 0.000600 $, 9183d23ff06545969857d2af892128b1
Je n'ai trouvé aucune information sur la recette de la tarte aux pommes dans les extraits fournis.

Sources :
- SEQ210321627 · Difficultés des producteurs de pommes de terre · question du 2021-03-18, réponse du 2021-05-13
- SEQ230205479 · Avenir de la filière pomme · question du 2023-02-23, réponse du 2023-04-06
- SEQ220701499 · Difficultés d'écoulement de la pomme d'industrie française · question du 2022-07-21, réponse du 2022-10-13
- SEQ230205276 · Avenir de la pomiculture · question du 2023-02-16, réponse du 2023-04-06
- SEQ200616742 · Difficultés rencontrées par la filière cidricole · question du 2020-06-18, réponse du 2020-12-31
```

Sans seuil, Mistral reçoit cinq questions sur les pommes et répond qu'il n'a
rien trouvé.

La même question, une fois le seuil réglé à 0,81 : la commande s'arrête après
le vecteur, sans demander de réponse à Mistral.

```
$ uv run --env-file .env python -m bloc2_service_ia.repondre "Quelle est la recette de la tarte aux pommes ?"
2026-12-11 11:47:03,279 INFO service_ia Appel au service d'IA : vecteurs, 0.37 s, 16 jetons en entrée, 0 en sortie, 0.000002 $, d519c82ae0634c26a944af88da1e721f
2026-12-11 11:47:03,300 INFO repondre 0 question(s) proche(s) trouvée(s)
Je ne sais pas : aucune question écrite du Sénat ayant reçu une réponse n'est assez proche de la vôtre.
```

## 6. Pour mémoire : la recherche par mots, la veille

Le 10 décembre, la commande cherchait encore par mots (recherche en texte
intégral de PostgreSQL). Elle répondait bien quand la question reprenait les
mots des titres :

```
$ uv run --env-file .env python -m bloc2_service_ia.repondre "Que fait l'État contre le frelon asiatique ?"
2026-12-10 16:54:28,371 INFO repondre 5 question(s) proche(s) trouvée(s)
2026-12-10 16:54:30,442 INFO service_ia Appel au service d'IA : réponse, 2.06 s, 3642 jetons en entrée, 196 en sortie, 0.000730 $, 2932d823db8c40e7a30ee00b8bb7c013
L'État agit contre le frelon asiatique principalement via des réglementations sur les espèces exotiques envahissantes (EEE) et des plans nationaux. Un décret publié le 30 décembre 2025 encadre désormais un plan national et des plans départementaux de lutte, avec un cadre juridique clair pour les collectivités et les apiculteurs [SEQ251206875]. Depuis 2021, le frelon asiatique est inscrit sur la liste des EEE, permettant aux préfets d'ordonner la destruction de nids sur des propriétés privées, bien que le financement reste à la charge des acteurs locaux [SEQ230607026]. Le plan national pollinisateurs 2021-2026 inclut des mesures de suivi et de surveillance, mais sans stratégie nationale globale avant 2025 [SEQ230305610].

Sources :
- SEQ251206875 · Lutte contre le frelon asiatique · question du 2025-12-04, réponse du 2026-01-22
- SEQ190711254 · Lutte contre la prolifération du frelon asiatique · question du 2019-07-04, réponse du 2019-09-19
- SEQ190208881 · Stratégie nationale de lutte contre la prolifération du frelon asiatique · question du 2019-02-14, réponse du 2019-05-23
- SEQ230607026 · Lutte contre le frelon asiatique · question du 2023-06-01, réponse du 2023-09-14
- SEQ230305610 · Lutte contre la prolifération des frelons asiatiques · question du 2023-03-02, réponse du 2023-04-13
```

Elle se trompait quand les mots étaient partagés avec un autre sujet. Ici,
« fermeture » et « zone rurale » ramènent cinq questions sur des classes :

```
$ uv run --env-file .env python -m bloc2_service_ia.repondre "Fermeture des maternités en zone rurale"
2026-12-10 16:59:14,093 INFO repondre 5 question(s) proche(s) trouvée(s)
2026-12-10 16:59:14,897 INFO service_ia Appel au service d'IA : réponse, 0.80 s, 3362 jetons en entrée, 31 en sortie, 0.000575 $, e6e22c47f04d455c8d945c7380621164
Aucun des extraits ne mentionne de seuil précis de fermeture des maternités en zone rurale ou de réponse du Gouvernement sur ce sujet.

Sources :
- SEQ180303586 · Seuil de fermeture d'une classe en zone rurale · question du 2018-03-01, réponse du 2018-08-23
- SEQ180203361 · Fermeture des classes en zones rurales · question du 2018-02-22, réponse du 2018-12-27
- SEQ180304029 · Nombreuses fermetures de classes ou d'écoles dans les zones rurales · question du 2018-03-29, réponse du 2018-08-30
- SEQ210321216 · Moratoire sur la fermeture de classes dans les zones rurales · question du 2021-03-04, réponse du 2021-07-22
- SEQ241001770 · Fermetures de classes en zone rurale · question du 2024-10-17, réponse du 2025-05-15
```

C'est cet échec qui a fait passer la recherche aux embeddings. La même
question trouve maintenant quatre questions sur les maternités (partie 5).

## Le script de la partie 4

Il n'est pas dans le dépôt : il a servi une fois. Le voici en entier, pour
refaire la mesure.

```python
"""Essai du seuil : la similarité des cinq questions les plus proches, pour seize questions tapées.

Un seul appel à Mistral, pour les vecteurs des seize questions. Aucune réponse
n'est demandée. Le résultat est écrit dans le fichier donné en argument.
"""

import sys
from pathlib import Path

import numpy as np

from bloc2_service_ia import repondre
from bloc2_service_ia.client_mistral import demander_des_vecteurs
from commun.journal import configurer_le_journal

DANS_LE_SUJET = [
    "Quelles aides pour les agriculteurs touchés par la sécheresse ?",
    "Fermeture des maternités en zone rurale",
    "Comment lutter contre les déserts médicaux ?",
    "Le prix de l'électricité pour les communes",
    "Que fait l'éducation nationale contre le harcèlement scolaire ?",
    "Le frelon asiatique menace les apiculteurs",
    "La sécurité des passages à niveau",
    "La retraite des agriculteurs est-elle revalorisée ?",
    "Fermeture de classes dans les écoles rurales",
    "Le coût de l'énergie pour les boulangers",
]
HORS_SUJET = [
    "Quelle est la meilleure recette de tarte aux pommes ?",
    "Comment configurer le wifi de ma box internet à la maison ?",
    "Qui a gagné la coupe du monde de football en 2018 ?",
    "Quel temps fera-t-il demain à Lille ?",
    "Comment réparer une chambre à air de vélo ?",
    "Bonjour, comment vas-tu ?",
]

configurer_le_journal()
references, vecteurs = repondre.lire_les_vecteurs()
questions = DANS_LE_SUJET + HORS_SUJET
vecteurs_des_questions = demander_des_vecteurs(questions, "essai-seuil")
lignes = [f"{len(references)} vecteurs lus dans la base"]
for numero, question in enumerate(questions):
    similarites = vecteurs @ vecteurs_des_questions[numero]
    meilleures = np.argsort(-similarites)[:5]
    sources = repondre.lire_les_sources({references[i]: float(similarites[i]) for i in meilleures})
    genre = "dans le sujet" if numero < len(DANS_LE_SUJET) else "hors sujet"
    lignes += [
        "",
        f"### {question} ({genre})",
        f"médiane de toute la base : {float(np.median(similarites)):.3f}",
    ]
    lignes += [f"- {s.score:.3f} · {s.reference} · {s.titre[:90]}" for s in sources]
Path(sys.argv[1]).write_text("\n".join(lignes) + "\n", encoding="utf-8")
print(f"Écrit : {sys.argv[1]} ({len(questions)} questions)")
```
