"""
API REST pour le système de scoring Instagram.

Cette API expose les fonctionnalités du système de scoring via des endpoints HTTP.
Documentation auto-générée disponible sur /docs
"""
# api/main.py
"""
API REST pour le système de scoring Instagram.
...
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
from datetime import datetime
import uvicorn
from pathlib import Path
import sys

# ✅ CONFIGURATION DES CHEMINS AVANT TOUT IMPORT
PROJECT_ROOT = Path(__file__).parent.parent  # E:\cmci dev\instagram-scoring
sys.path.insert(0, str(PROJECT_ROOT))

# Importer et configurer le config_manager IMMÉDIATEMENT
from src.utils.config_manager import config_manager
config_manager.config_dir = PROJECT_ROOT / "configs"

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Vérifier que le fichier existe
config_file = config_manager.config_dir / "scoring_config.yaml"
if config_file.exists():
    logger.info(f"✅ Configuration trouvée: {config_file}")
else:
    logger.error(f"❌ Configuration NON trouvée: {config_file}")
    logger.error(f"📁 Répertoire actuel: {Path.cwd()}")

from api.models.monitoring_model import HealthCheckResponse

# ... reste du code

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gestionnaire de cycle de vie de l'application (remplace on_event)."""
    # Startup
    logger.info("Démarrage de l'API Instagram Scoring...")

    try:
        # Initialisation du système de scoring
        from src.scoring.core.score_registry import scorer_registry
        from src.scoring.core.score_pipeline import scoring_pipeline

        # Auto-découverte des scorers avec chemin correct
        import os
        from pathlib import Path

        # Déterminer le chemin correct
        current_dir = Path(__file__).parent.parent
        scorers_path = current_dir / "src" / "scoring"

        logger.info(f"Recherche des scorers dans: {scorers_path}")

        if scorers_path.exists():
            scorer_registry.auto_discover_scorers(base_path=str(scorers_path))
        else:
            logger.warning(f"Chemin des scorers non trouvé: {scorers_path}")
            logger.warning("L'API démarrera sans auto-découverte des scorers")

        # Réchauffement du pipeline
        try:
            scoring_pipeline.warm_up()
        except Exception as e:
            logger.warning(f"Impossible de réchauffer le pipeline: {e}")

        # Enregistrement du temps de démarrage
        app.state.start_time = datetime.now()

        logger.info("✅ API démarrée avec succès")

    except Exception as e:
        logger.error(f"❌ Erreur au démarrage: {str(e)}", exc_info=True)
        # On ne raise pas l'exception pour permettre à l'API de démarrer quand même
        logger.warning("L'API démarrera en mode dégradé")

    yield

    # Shutdown
    logger.info("Arrêt de l'API...")

    try:
        from src.scoring.core.score_registry import scorer_registry
        scorer_registry.clear_instances()
        logger.info("✅ API arrêtée proprement")
    except Exception as e:
        logger.error(f"Erreur à l'arrêt: {str(e)}")


# Création de l'application FastAPI avec lifespan
app = FastAPI(
    title="Instagram Scoring API",
    description="""
    API complète pour le calcul de scores Instagram.
    
    ## Fonctionnalités principales:
    
    * **Scoring** - Calcul de scores pour utilisateurs individuels ou en batch
    * **Scorers** - Gestion et configuration des différents scorers
    * **Monitoring** - Métriques de performance et health checks
    * **Admin** - Administration du système (cache, configuration)
    
    ## Authentification
    
    Certains endpoints nécessitent une clé API valide.
    """,
    version="1.0.0",
    contact={
        "name": "Support API",
        "email": "support@example.com"
    },
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT"
    },
    lifespan=lifespan  # ✅ Utilise lifespan au lieu de on_event
)

# Configuration CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # À restreindre en production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclusion des routers
from api.routers import scoring_router, scorers_router, monitoring_router, admin_router, data_router

app.include_router(scoring_router.router, prefix="/api/v1/scoring", tags=["Scoring"])
app.include_router(scorers_router.router, prefix="/api/v1/scorers", tags=["Scorers"])
app.include_router(monitoring_router.router, prefix="/api/v1/monitoring", tags=["Monitoring"])
app.include_router(admin_router.router, prefix="/api/v1/admin", tags=["Admin"])
app.include_router(data_router.router)

# Router spécialisé pour l'analyse religieuse (si disponible)
try:
    from api.routers import religious
    app.include_router(religious.router, prefix="/api/v1/content", tags=["Content Analysis"])
    logger.info("Router religious chargé")
except ImportError:
    logger.warning("Router religious non chargé")


@app.get("/", tags=["Root"])
async def root():
    """
    Endpoint racine - Information sur l'API.
    """
    return {
        "name": "Instagram Scoring API",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "documentation": "/docs",
        "health_check": "/health"
    }


@app.get("/health", response_model=HealthCheckResponse, tags=["Root"])
async def health_check():
    """
    Health check de l'API et du système de scoring.

    Vérifie:
    - État de l'API
    - État du pipeline de scoring
    - État des scorers
    - État du cache
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        health_status = scoring_pipeline.health_check()

        uptime = 0
        if hasattr(app.state, 'start_time'):
            uptime = (datetime.now() - app.state.start_time).total_seconds()

        return HealthCheckResponse(
            status=health_status['status'],
            timestamp=health_status['timestamp'],
            checks=health_status['checks'],
            uptime_seconds=uptime
        )

    except Exception as e:
        logger.error(f"Erreur health check: {str(e)}")
        raise HTTPException(status_code=503, detail="Service unavailable")


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handler personnalisé pour les exceptions HTTP."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.status_code,
                "message": exc.detail,
                "timestamp": datetime.now().isoformat()
            }
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handler pour les exceptions non gérées."""
    logger.error(f"Exception non gérée: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": 500,
                "message": "Internal server error",
                "timestamp": datetime.now().isoformat()
            }
        }
    )


# Point d'entrée pour lancer l'application
if __name__ == "__main__":
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8081,
        reload=True,  # Mode développement
        log_level="info"
    )