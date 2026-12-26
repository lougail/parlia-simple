-- Bloc 3 — Les tables de l'application : les comptes et l'historique.
--
-- Joué après bloc1_donnees/schema.sql, au premier démarrage du conteneur.
-- Le fichier peut être rejoué sur une base qui existe déjà : il n'efface rien.

CREATE TABLE IF NOT EXISTS utilisateur (
    id                 SERIAL PRIMARY KEY,
    email              TEXT NOT NULL UNIQUE,
    mot_de_passe_hache TEXT NOT NULL  -- jamais le mot de passe lui-même : son hachage bcrypt
);

-- Le rôle du compte. Ajouté après la table : sur une base qui a déjà des
-- comptes, la colonne arrive avec « utilisateur » pour chacun, sans rien effacer.
ALTER TABLE utilisateur
    ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'utilisateur'
        CHECK (role IN ('utilisateur', 'administrateur'));

CREATE TABLE IF NOT EXISTS prediction (
    id                SERIAL PRIMARY KEY,
    utilisateur_id    INTEGER NOT NULL REFERENCES utilisateur (id) ON DELETE CASCADE,
    titre             TEXT NOT NULL,
    perimetre_propose TEXT NOT NULL,  -- le premier des trois ministères proposés
    score             REAL NOT NULL,
    cree_le           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ce que la personne a retenu : l'un des trois ministères proposés, ou « Aucun des
-- trois ». Vide tant qu'elle n'a pas choisi. Ajouté après la table, comme le rôle.
ALTER TABLE prediction
    ADD COLUMN IF NOT EXISTS perimetre_choisi TEXT;
