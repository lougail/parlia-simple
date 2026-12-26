# Le ministère retenu : l'essai du 25 décembre 2026

L'accueil garde maintenant le ministère que la personne retient. Cet essai le
vérifie dans un vrai navigateur (Chrome 159), avec le vrai modèle et une base
PostgreSQL 18 jetable. Les comptes et les questions sont inventés.

## 1. Une base plus ancienne garde ses lignes

J'ai créé les tables avec le schéma d'avant (celui de `main` au commit
`4f8a24f`), posé une question, puis rejoué le nouveau
`schema_application.sql` deux fois. Avant, l'accueil répond 500 : la colonne
manque. Après, il répond 200, et la question reste :

```
       titre       | perimetre_propose | perimetre_choisi
-------------------+-------------------+------------------
 Question ancienne | Transports        |
```

## 2. Trois questions, trois choix

Le compte A pose trois questions. Il retient le premier ministère, puis le
deuxième, puis aucun. Son historique affiche ensuite :

| Titre | Premier ministère proposé | Score | Ministère retenu |
|---|---|---|---|
| Fermeture de classes dans les écoles rurales | Éducation nationale | 61 % | Aucun des trois |
| Désertification médicale dans les territoires ruraux | Territoires et décentralisation | 28 % | Santé, familles et autonomie |
| Lutte contre la prolifération du frelon asiatique | Transition écologique | 60 % | Transition écologique |
| Question ancienne | Transports | 50 % | Pas de choix |

La page `/metrics` compte la même chose, sans dire qui a choisi :

```
parlia_choix_total{place="premier"} 1.0
parlia_choix_total{place="deuxième ou troisième"} 1.0
parlia_choix_total{place="aucun des trois"} 1.0
```

Et la requête de `docs/requetes-sql.md` aussi :

```
 le_premier | aucun | tous_les_choix
------------+-------+----------------
          1 |     1 |              3
```

## 3. Ce qui est refusé

| Essai | Réponse |
|---|---|
| Choisir une seconde fois pour la même question | 409 |
| Le compte B choisit pour une question du compte A | 409 |
| Un ministère qui n'est pas dans la liste | 400 |

## 4. L'accessibilité

J'ai relancé `docs/executions/2026-12-24-accessibilite.py` sur les sept
écrans : aucun défaut trouvé par axe-core, et chaque bouton s'atteint au
clavier avec un contour visible.

```
accueil                    axe : 40 règles tenues, défauts [] | clavier : 16 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
accueil, propositions      axe : 42 règles tenues, défauts [] | clavier : 18 éléments, sans contour [] | largeur : 720 sur 720, 320 sur 320
```
