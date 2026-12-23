# Une seule image pour les quatre services Python (deux API, le prototype,
# l'application). docker-compose.yml choisit la commande de chacun.

FROM python:3.13-slim

# Relie l'image publiée sur ghcr.io, le registre d'images de GitHub, à son dépôt : elle en prend les droits d'accès.
LABEL org.opencontainers.image.source=https://github.com/lougail/parlia-simple

# uv installe les dépendances, aux versions exactes de uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY commun ./commun
COPY bloc1_donnees ./bloc1_donnees
COPY bloc2_modele ./bloc2_modele
COPY bloc2_service_ia ./bloc2_service_ia
COPY bloc3_application ./bloc3_application

# Les programmes de l'environnement virtuel passent avant ceux du système.
ENV PATH="/app/.venv/bin:$PATH"

# Le conteneur ne tourne pas en administrateur (root) : une faille dans le code
# ne donnerait pas tous les droits sur le conteneur.
# Il n'écrit que dans resultats/ : une ligne par appel au service d'IA, sans la question.
RUN useradd --create-home parlia && mkdir resultats && chown parlia resultats
USER parlia
