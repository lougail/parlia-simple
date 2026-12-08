-- Bloc 3 — Les tables de l'application : les comptes et l'historique.
--
-- Joué après bloc1_donnees/schema.sql, au premier démarrage du conteneur.

CREATE TABLE IF NOT EXISTS utilisateur (
    id                 SERIAL PRIMARY KEY,
    email              TEXT NOT NULL UNIQUE,
    mot_de_passe_hache TEXT NOT NULL  -- jamais le mot de passe lui-même : son hachage bcrypt
);

CREATE TABLE IF NOT EXISTS prediction (
    id                SERIAL PRIMARY KEY,
    utilisateur_id    INTEGER NOT NULL REFERENCES utilisateur (id) ON DELETE CASCADE,
    titre             TEXT NOT NULL,
    perimetre_propose TEXT NOT NULL,  -- le premier des trois ministères proposés
    score             REAL NOT NULL,
    cree_le           TIMESTAMPTZ NOT NULL DEFAULT now()
);
