# La surveillance du modèle essayée, le 26 décembre 2026

Jusqu'ici, une seule alerte portait sur le modèle : `ConfianceDuModeleBasse`,
calculée sur une heure. Elle avait deux défauts. Une seule question difficile
suffisait à la faire sonner. Et sans visite sur l'application, elle ne voyait
rien. Cet essai vérifie ce qui la complète : chaque vendredi, les propositions
du modèle sont comparées aux vraies réponses du Sénat, et l'alerte
`ModeleSeTrompe` sonne si le bon ministère est trop souvent absent des trois.

L'essai tourne dans un Prometheus et un Grafana jetables. La base est lue, rien
n'y est écrit.

## 1. Le défaut de l'ancienne alerte

promtool, l'outil de test de Prometheus, rejoue des mesures inventées contre les
règles. Avec l'ancienne règle, une seule question à 0,15 suffisait : 30 minutes
après, l'alerte sonnait.

Le fichier `2026-12-26-alertes-du-modele.yml` contient six cas pour les
nouvelles règles :

| Cas | L'alerte |
|---|---|
| 150 bonnes propositions sur 157 | ne sonne pas |
| 126 bonnes propositions sur 157, soit 80 sur 100 | sonne |
| 40 bonnes propositions sur 50 : trop peu de réponses pour juger | ne sonne pas |
| Aucune réponse, juste après un entraînement | ne sonne pas |
| Une seule question hésitante, à 0,15 | ne sonne plus |
| Trente questions hésitantes, à 0,15 en moyenne | sonne |

```bash
docker run --rm --entrypoint promtool \
  -v "$PWD/monitoring/alertes.yml:/essai/alertes.yml:ro" \
  -v "$PWD/docs/executions/2026-12-26-alertes-du-modele.yml:/essai/essais.yml:ro" \
  prom/prometheus:v3.16.0 test rules /essai/essais.yml
```

```
Processing test file: /essai/essais.yml
  SUCCESS
```

## 2. Le bon modèle, puis un mauvais

Le mauvais modèle a appris sur 300 questions seulement, au lieu de 25 828.

```bash
uv run --env-file .env python -m bloc2_modele.comparer_aux_reponses
```

Le modèle en place a été entraîné avant que `scores.json` garde ce jour-là. La
ligne `"entraine_le": "2026-12-09"` y a donc été ajoutée à la main.

| Modèle | Réponses comparées | Bon ministère en premier | Dans les trois |
|---|---:|---:|---:|
| Celui en place, du 9 décembre | 157 | 114 (73 %) | 150 (96 %) |
| Le mauvais | 157 | 67 (43 %) | 110 (70 %) |

## 3. L'alerte

Le résultat du mauvais modèle prend la place du bon, puis le bon revient :

| Heure | Ce qui se passe |
|---|---|
| 14:07:16 | Le mauvais résultat est posé |
| 14:07:28 | `ModeleSeTrompe` est « pending » |
| 14:08:28 | Elle est « firing » : elle sonne |
| 14:08:39 | Le bon résultat est remis |
| 14:09:11 | Plus aucune alerte |

Le message de l'alerte, lu avec `curl -s localhost:9090/api/v1/alerts` :

```
Le bon ministère n'est plus dans les trois propositions que 70.06% du temps : regarder s'il faut refaire le modèle.
```

L'API du modèle n'a pas redémarré : elle relit le résultat à chaque passage de
Prometheus.

## 4. Le tableau de bord

Le tableau est rangé en quatre questions : est-ce que tout marche, est-ce que le
modèle a raison, est-ce que l'outil sert, est-ce que les données sont à jour.
L'essai l'a rempli avec les trois services et 25 questions du Sénat. Avec le bon
modèle, il affiche 95,5 % en vert et 0 alerte. Avec le mauvais, 70,1 % en rouge et
1 alerte. Le score moyen reste à 0,55 dans les deux cas, car seul le résultat
de la comparaison a été remplacé pour l'essai.

## 5. Les tests

Avec une base jetable : 604 tests sans base et 44 tests d'intégration réussis,
soit 648, et aucun échec. 99 % du code est couvert : 23 lignes ne le sont pas,
sur 1 783.

## 6. Ce que l'essai ne dit pas

Le premier vendredi où la comparaison partira toute seule est le 1er janvier
2027. L'ordre des étapes de la collecte est vérifié par
`tests/test_planification.py`, avec de faux programmes.
