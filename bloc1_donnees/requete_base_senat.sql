-- Bloc 1 — La requête de la troisième source : la base complète du Sénat.
--
-- Lue par collecte_base_senat.py. Elle tourne dans la base « senat_source »,
-- une copie du dump publié par le Sénat, que l'on lit sans jamais la modifier.
-- Le dump range ses tables dans le schéma « questions » : on l'écrit devant
-- le nom de la table, pour savoir où la requête cherche en la lisant.
--
-- Sélection : 8 colonnes sur les 58 de la table tam_questions, et 3 colonnes
-- de la table des réponses, tam_reponses.
--   - reference, titre : la question et sa clé, la même que dans le fichier CSV ;
--   - txtque : le texte complet de la question. C'est la raison d'être de cette
--     source : le fichier CSV ne donne que le titre ;
--   - txtrep, datejorep : le texte de la réponse du ministre et sa date de
--     publication au Journal officiel. Le service d'IA s'en sert pour répondre
--     à une question à partir des réponses déjà publiées (bloc2_service_ia/repondre.py).
--     Quand le Sénat a publié un erratum (txterrrep), on le met avant le
--     texte : il corrige la réponse sans la remplacer en entier, et il reste
--     dans l'extrait envoyé au service d'IA, qui coupe les longues réponses ;
--   - natquecod : la nature (QE pour une question écrite) ;
--   - datejodepot : la date de publication au Journal officiel ;
--   - mindepotlib, minreplib1 : le ministère de dépôt et celui qui a répondu
--     en premier. C'est ce dernier que le modèle apprend ;
--   - refquerappelee : la référence de la question rappelée, remplie seulement
--     pour une question de rappel. Le nettoyage écarte ces questions
--     (collecte.py, nettoyer_les_lignes), comme pour le fichier CSV.
-- Chaque colonne reçoit le nom qu'elle a dans la table « question » de ParlIA
-- (AS ...) : le script range les lignes sans avoir à les renommer.
--
-- Ce qui n'est PAS sélectionné : l'auteur (matricule, nom, prenom, nomtechnique,
-- codequalite, cirnum, circonscription) et son groupe politique (groupe, ratgrp).
-- Le projet n'en a pas besoin, et ne collecte donc pas ces colonnes
-- (RGPD, minimisation). Le texte, lui, commence par le nom de son auteur :
-- une donnée publique d'un élu dans sa fonction. Il est gardé tel quel en base,
-- l'API de données le rend tel quel avec une question demandée seule, et le
-- modèle ne lit pas cette formule (bloc2_modele/preparer_texte.py).
--
-- Filtres :
--   - natquecod = 'QE' : les questions écrites, celles que l'application aide
--     à adresser. Les questions orales ont un autre circuit ;
--   - datejodepot >= 2017 : les gouvernements depuis 2017. Plus loin, les
--     ministères ont trop changé pour être rangés dans les 24 périmètres
--     d'aujourd'hui ;
--   - reference IS NOT NULL : sans référence, une question ne peut pas être
--     rangée dans la base (c'est sa clé primaire).
--
-- Une jointure, LEFT JOIN, vers la table des réponses : une question sans
-- réponse est gardée, avec une réponse vide. Mesuré le 10 décembre 2026, une
-- question écrite depuis 2017 (hors rappels) a au plus une ligne dans tam_reponses : la
-- jointure ne double aucune question. Le rattachement des ministères à un
-- périmètre se fait ensuite, dans la base de ParlIA, avec perimetres.csv.
--
-- Index : la base du Sénat a déjà un index sur datejodepot (ixi_datejodepot).
-- PostgreSQL s'en sert pour lire les questions dans l'ordre des dates. Mesuré
-- le 9 décembre 2026, il ne fait pas gagner de temps : la requête rend une
-- ligne sur cinq des 294 837, et lire toute la table va aussi vite (voir
-- docs/requetes-sql.md).

SELECT
    reference,
    titre,
    txtque AS texte,
    natquecod AS nature,
    datejodepot::date AS date_publication,
    mindepotlib AS ministere_depot,
    minreplib1 AS ministere_reponse,
    refquerappelee AS reference_rappelee,
    COALESCE('Erratum : ' || NULLIF(btrim(txterrrep), '') || E'\n\n', '') || btrim(txtrep)
        AS texte_reponse,
    datejorep::date AS date_reponse
FROM questions.tam_questions
LEFT JOIN questions.tam_reponses ON tam_reponses.idque = tam_questions.id
WHERE natquecod = 'QE'
  AND datejodepot >= '2017-01-01'
  AND reference IS NOT NULL
ORDER BY datejodepot, reference;
