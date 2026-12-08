-- Bloc 1 — Le modèle physique des données : deux tables (et, en fin de fichier,
-- celle des propositions du service d'IA, bloc 2).
--
-- Le modèle conceptuel (Merise), en une phrase : une QUESTION est déposée
-- auprès d'un MINISTERE, et reçoit sa réponse d'un MINISTERE, parfois un autre.
-- Les deux liens deviennent deux clés étrangères dans la table question.
--
-- PostgreSQL joue ce fichier tout seul au premier démarrage du conteneur
-- (dossier /docker-entrypoint-initdb.d, voir docker-compose.yml).

CREATE TABLE IF NOT EXISTS ministere (
    id        SERIAL PRIMARY KEY,
    nom       TEXT NOT NULL UNIQUE,  -- le nom publié par le Sénat, jamais modifié
    perimetre TEXT                   -- le portefeuille stable, par exemple « Intérieur »
);

CREATE TABLE IF NOT EXISTS question (
    reference            TEXT PRIMARY KEY,  -- l'identifiant du Sénat, par exemple SEQ251106538
    titre                TEXT NOT NULL,
    nature               TEXT,              -- QE : écrite, QOSD : orale, QG : au Gouvernement
    date_publication     DATE,
    ministere_depot_id   INTEGER REFERENCES ministere (id),
    ministere_reponse_id INTEGER REFERENCES ministere (id),
    url                  TEXT,
    texte                TEXT               -- le texte complet, venu de la base du Sénat ; vide sinon
);

-- Une base créée avant la troisième source n'a pas la colonne texte : on l'ajoute.
-- « IF NOT EXISTS » permet de rejouer ce fichier sans erreur.
ALTER TABLE question ADD COLUMN IF NOT EXISTS texte TEXT;

-- Accélère la liste des questions les plus récentes, la recherche la plus fréquente de l'API.
CREATE INDEX IF NOT EXISTS question_date_idx ON question (date_publication DESC NULLS LAST);

-- Bloc 2 — Les propositions du service d'IA du marché (Mistral Small 4, bloc2_service_ia/).
-- Le service propose un portefeuille pour une question écrite encore sans réponse ;
-- une personne valide ou refuse chaque proposition (bloc2_service_ia/valider.py).
-- La table est ici, à côté de question, parce que chaque proposition porte sur une question.
CREATE TABLE IF NOT EXISTS proposition_service_ia (
    id               SERIAL PRIMARY KEY,
    reference        TEXT NOT NULL UNIQUE REFERENCES question (reference),  -- une proposition par question
    portefeuille     TEXT NOT NULL,   -- un des 24 portefeuilles de perimetres.csv
    modele           TEXT NOT NULL,   -- le modèle appelé, par exemple mistral-small-2603
    version_consigne TEXT NOT NULL,   -- le fichier de consigne utilisé, par exemple consigne-v1
    propose_le       TIMESTAMPTZ NOT NULL DEFAULT now(),
    statut           TEXT NOT NULL DEFAULT 'à valider'
                     CHECK (statut IN ('à valider', 'validée', 'refusée')),
    decide_le        TIMESTAMPTZ      -- vide tant que personne n'a décidé
);
