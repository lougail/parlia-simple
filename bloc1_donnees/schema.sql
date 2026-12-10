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
    perimetre TEXT                   -- le périmètre stable, par exemple « Intérieur »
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

-- La réponse du ministre à une question écrite, venue de la base du Sénat.
-- Une question écrite depuis 2017 a au plus une réponse (mesuré le 10 décembre 2026) : la
-- référence de la question sert aussi de clé à sa réponse, et une question
-- sans réponse n'a pas de ligne ici. Le service d'IA s'en sert pour répondre
-- à une question à partir des réponses déjà publiées (bloc2_service_ia/repondre.py).
CREATE TABLE IF NOT EXISTS reponse (
    reference        TEXT PRIMARY KEY REFERENCES question (reference),
    date_publication DATE,           -- la date de la réponse au Journal officiel
    texte            TEXT NOT NULL   -- le texte de la réponse, précédé de l'erratum s'il y en a un
);

-- La recherche des questions proches (bloc2_service_ia/repondre.py), en texte
-- intégral. PostgreSQL range ici les mots de chaque question sous leur forme
-- racine, en français : le titre avec le poids A, le texte avec le poids D, pour
-- que le titre compte plus. La colonne se calcule toute seule (GENERATED) à
-- chaque ajout ou changement d'une question. On la range (STORED) plutôt que de
-- la recalculer à chaque recherche : le classement lit ces mots pour chaque
-- question trouvée.
ALTER TABLE question ADD COLUMN IF NOT EXISTS recherche tsvector
    GENERATED ALWAYS AS (
        setweight(to_tsvector('french', titre), 'A')
        || setweight(to_tsvector('french', coalesce(texte, '')), 'D')
    ) STORED;

-- L'index GIN donne, pour chaque mot, la liste des questions qui le contiennent :
-- la recherche ne lit plus toute la table quand les mots sont rares.
CREATE INDEX IF NOT EXISTS question_recherche_idx ON question USING GIN (recherche);

-- Le vecteur (embedding) de chaque question qui a une réponse, calculé une fois
-- par Mistral (bloc2_service_ia/calculer_les_embeddings.py). Deux questions de
-- sens proche ont des vecteurs proches : la commande repondre.py s'en sert pour
-- trouver les questions proches d'une question tapée.
-- Le vecteur est rangé en octets : 1 024 nombres de 4 octets (float32), déjà
-- ramenés à une longueur de 1. Le nom du modèle est gardé : un vecteur ne se
-- compare qu'à un vecteur du même modèle.
CREATE TABLE IF NOT EXISTS embedding_question (
    reference TEXT PRIMARY KEY REFERENCES question (reference),
    modele    TEXT NOT NULL,   -- par exemple mistral-embed-2312
    vecteur   BYTEA NOT NULL   -- 4 096 octets
);

-- Bloc 2 — Les propositions du service d'IA du marché (Mistral Small 4, bloc2_service_ia/).
-- Le service propose un périmètre pour une question écrite encore sans réponse ;
-- une personne valide ou refuse chaque proposition (bloc2_service_ia/valider.py).
-- La table est ici, à côté de question, parce que chaque proposition porte sur une question.
CREATE TABLE IF NOT EXISTS proposition_service_ia (
    id               SERIAL PRIMARY KEY,
    reference        TEXT NOT NULL UNIQUE REFERENCES question (reference),  -- une proposition par question
    perimetre        TEXT NOT NULL,   -- un des 24 périmètres de perimetres.csv
    modele           TEXT NOT NULL,   -- le modèle appelé, par exemple mistral-small-2603
    version_consigne TEXT NOT NULL,   -- le fichier de consigne utilisé, par exemple consigne-v1
    propose_le       TIMESTAMPTZ NOT NULL DEFAULT now(),
    statut           TEXT NOT NULL DEFAULT 'à valider'
                     CHECK (statut IN ('à valider', 'validée', 'refusée')),
    decide_le        TIMESTAMPTZ      -- vide tant que personne n'a décidé
);
