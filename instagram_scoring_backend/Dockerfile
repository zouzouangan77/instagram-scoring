# Utiliser une image Python officielle comme base
FROM python:3.12-slim

# Variables d'environnement pour optimiser Python dans Docker
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    API_PORT=8081

# Installer les dépendances système nécessaires
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Créer un utilisateur non-root pour l'application
RUN useradd -m -u 1000 appuser

# Définir le répertoire de travail
WORKDIR /app

# Copier les fichiers de dépendances
COPY requirements.txt setup.py ./

# Installer les dépendances Python
RUN python -m pip install --no-cache-dir pip==24.3.1 setuptools==75.6.0 wheel==0.45.1 --root-user-action=ignore && \
    pip install --no-cache-dir \
        --default-timeout=120 \
        --retries=5 \
        -r requirements.txt \
        --root-user-action=ignore

# Copier le code source de l'application
COPY --chown=appuser:appuser . .

# Installer le package en mode éditable maintenant que src/ existe
RUN pip install -e . --root-user-action=ignore

# Changer vers l'utilisateur non-root
USER appuser

# Exposer le port de l'API (défini par la variable API_PORT)
EXPOSE ${API_PORT}

# Healthcheck pour vérifier que l'API est opérationnelle
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:${API_PORT}/health || exit 1

# Commande par défaut pour lancer l'API
CMD sh -c "python -m uvicorn api.main:app --host 0.0.0.0 --port ${API_PORT}"
