#!/bin/sh
# La collecte de la semaine : les trois sources du Sénat, en une commande.
#
# Le planificateur du Mac la lance chaque vendredi (planification/collecte.plist).
# Elle se lance aussi à la main :  ./planification/collecte.sh
#
# 1. Démarrer la base de ParlIA, si elle est arrêtée.
# 2. Lire la base complète du Sénat : les questions écrites, leur texte, les réponses.
# 3. Lire le fichier CSV, trouvé par l'API : les questions orales et l'adresse des pages.
# 4. Effacer l'historique de l'application qui a plus de 12 mois (docs/rgpd.md).
# 5. Comparer les propositions du modèle aux réponses arrivées (docs/surveillance.md).
# 6. Calculer le vecteur des nouvelles réponses, chez Mistral (docs/service-ia.md).
#    En dernier : si Mistral ne répond pas, les données du Sénat sont déjà rangées.
#
# « && » veut dire : l'étape suivante ne part que si la précédente a réussi.
# « caffeinate » empêche le Mac de s'endormir pendant l'étape la plus longue.

cd "$(dirname "$0")/.." || exit 1
echo "=== Collecte du $(date '+%d/%m/%Y à %H:%M')"

if docker compose up -d --wait db \
    && caffeinate -i uv run --env-file .env python -m bloc1_donnees.mettre_a_jour_base_senat \
    && uv run --env-file .env python -m bloc1_donnees.collecte \
    && uv run --env-file .env python -m bloc3_application.tri_des_donnees \
    && uv run --env-file .env python -m bloc2_modele.comparer_aux_reponses \
    && uv run --env-file .env python -m bloc2_service_ia.calculer_les_embeddings
then
    echo "=== Collecte réussie"
else
    echo "=== Collecte en échec : l'erreur est juste au-dessus"
    # Sans ce message à l'écran, une panne passerait inaperçue.
    osascript -e 'display notification "La collecte a échoué. Voir journaux/collecte.log" with title "ParlIA"'
    exit 1
fi
