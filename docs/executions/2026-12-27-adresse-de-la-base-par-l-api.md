# Essai du 27 décembre 2026 · L'adresse de la base du Sénat vient de l'API

Jusqu'ici, seul le programme du fichier CSV demandait son adresse à l'API de
data.gouv.fr. Celle de la base complète était écrite dans le code. Les deux
programmes la demandent maintenant à l'API, avec la même fonction,
`trouver_url_du_fichier()`.

L'essai se fait sur une base jetable (PostgreSQL 18, dans un conteneur à
part), avec les vraies données du Sénat.

## 1. L'API ne répond pas

Le réseau est coupé pour cette commande, avec un proxy qui n'existe pas
(message coupé) :

```
$ HTTPS_PROXY=http://127.0.0.1:9 uv run python -m bloc1_donnees.mettre_a_jour_base_senat
2026-12-27 18:50:04,484 ERROR mettre_a_jour_base_senat Adresse de l'archive introuvable : HTTPSConnectionPool(host='www.data.gouv.fr', port=443): Max retries exceeded
```

La commande sort avec le code 1. Rien n'est téléchargé.

## 2. La collecte complète

Les lignes des lots de questions sont coupées :

```
$ uv run python -m bloc1_donnees.mettre_a_jour_base_senat
2026-12-27 18:50:05,615 INFO mettre_a_jour_base_senat Téléchargement de https://data.senat.fr/data/questions/questions.zip
2026-12-27 18:51:28,431 INFO mettre_a_jour_base_senat Archive téléchargée : 285 Mo
2026-12-27 18:51:29,807 INFO mettre_a_jour_base_senat Dump extrait : 999 Mo
2026-12-27 18:51:48,629 INFO mettre_a_jour_base_senat Dump restauré (2 erreur(s) de psql, 2 attendues sur le rôle postgres)
2026-12-27 18:51:48,681 INFO mettre_a_jour_base_senat 295249 questions dans la base du Sénat
2026-12-27 18:52:14,799 INFO mettre_a_jour_base_senat Base senat_source effacée
2026-12-27 18:52:14,801 INFO mettre_a_jour_base_senat Fichiers téléchargés effacés
2026-12-27 18:52:14,801 INFO mettre_a_jour_base_senat Terminé : 47884 questions de la base du Sénat rangées dans ParlIA

$ uv run python -m bloc1_donnees.collecte
2026-12-27 18:52:16,453 INFO collecte Fichier trouvé par l'API data.gouv.fr : https://data.senat.fr/data/questions/questions-depuis-un-an.csv
2026-12-27 18:52:17,393 INFO collecte 4828 questions après nettoyage
2026-12-27 18:52:19,017 INFO collecte 4828 questions rangées dans la base
```

Le contenu de la base, après les deux commandes :

```sql
select nature, count(*), count(texte) as texte, count(url) as adresse, max(date_publication)
from question group by 1 order by 2 desc
```

| Nature | Questions | Avec leur texte | Avec l'adresse de la page | La plus récente |
|---|---:|---:|---:|---|
| Questions écrites | 47 884 | 47 884 | 3 729 | 24 décembre 2026 |
| Questions orales sans débat | 597 | 0 | 597 | 24 décembre 2026 |
| Questions d'actualité | 502 | 0 | 502 | 17 décembre 2026 |
