FROM python:3.12-slim

# uv installe les dépendances depuis uv.lock : mêmes versions que sur un poste
# de développement, sans résolution au moment du build.
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /bin/

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*

# Les dépendances d'abord, sans le projet : cette couche reste en cache tant
# que le lock ne change pas, et une modification du code ne la refait pas.
COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --frozen --no-install-project

# Tout le code applicatif vit sous src/oceens : un seul COPY, templates,
# fichiers statiques et CSV de seed compris.
COPY src ./src
RUN uv sync --frozen

# Le répertoire database/ est créé automatiquement par database.py au démarrage.
# Monter /app/database comme volume pour persister la base SQLite entre les redémarrages.
# Le fichier .env ne doit PAS être copié dans l'image : fournir les secrets via
# --env-file .env au lancement (docker run) ou via les variables d'environnement.

# Le commit dont l'image est construite (`--build-arg REVISION=…`). L'application
# le renvoie dans l'en-tête X-Revision : le déploiement sait ainsi quelle image
# répond. En dernier, pour garder en cache les couches au-dessus.
ARG REVISION=unknown
ENV REVISION=$REVISION

# `oceens` est le point d'entrée installé avec le paquet (uvicorn sur 0.0.0.0:8000).
CMD ["oceenss"]
