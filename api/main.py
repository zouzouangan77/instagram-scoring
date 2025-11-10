"""
API REST pour le système de scoring Instagram.

Cette API expose les fonctionnalités du système de scoring via des endpoints HTTP.
Documentation auto-générée disponible sur /docs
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gestionnaire de cycle de vie de l'application (remplace on_event)."""
    # Startup
    logger.info("🚀 Démarrage de l'API Instagram Scoring...")

    try:
        # Initialisation du système de scoring
        from src.scoring.core.score_registry import scorer_registry
        from src.scoring.core.score_pipeline import scoring_pipeline

        # Auto-découverte des scorers avec chemin correct
        current_dir = Path(__file__).parent.parent
        scorers_path = current_dir / "src" / "scoring"

        logger.info(f"🔍 Recherche des scorers dans: {scorers_path}")

        if scorers_path.exists():
            scorer_registry.auto_discover_scorers(base_path=str(scorers_path))
            
            # Afficher le résumé du registre
            summary = scorer_registry.get_registry_summary()
            logger.info(
                f"✅ {summary['total_registered']} scorers enregistrés, "
                f"{summary['total_enabled']} activés"
            )
        else:
            logger.warning(f"⚠️ Chemin des scorers non trouvé: {scorers_path}")
            logger.warning("L'API démarrera sans auto-découverte des scorers")

        # ✅ RÉCHAUFFEMENT DU PIPELINE avec DTOs
        try:
            # Créer des DTOs d'exemple pour le warm-up
            from db_data.models.user.user_entity_dto import UserEntityDTO
            from db_data.models.post.post_entity_dto import PostEntityDTO
            
            # Utilisateur d'exemple
            sample_user = UserEntityDTO(
                id="warmup_test_user",
                username="Test User",
                biography="Test biography for warmup",
                nbFollowers=10000,
                nbFollowing=500,
                nbPosts=200,
                isVerified=False,
                isPrivate=False
            )
            
            # Posts d'exemple
            sample_posts = [
                PostEntityDTO(
                    id="1", 
                    postId="warmup_post_1",
                    caption="Test post for warmup 🙏",
                    hashtags=["test", "warmup"],
                    nbLikes=100,
                    nbComments=10,
                    postDate=datetime.now()
                )
            ]
            
            logger.info("🔥 Réchauffement du pipeline...")
            warmup_result = scoring_pipeline.warm_up(
                sample_user=sample_user,
                sample_posts=sample_posts
            )
            
            logger.info(
                f"✅ Pipeline réchauffé: {warmup_result['loaded_scorers']}/{warmup_result['total_scorers']} "
                f"scorers chargés en {warmup_result['warmup_time_seconds']:.3f}s"
            )
            
            if warmup_result['failed_scorers']:
                logger.warning(
                    f"⚠️ Scorers non chargés: {', '.join(warmup_result['failed_scorers'])}"
                )
                
        except Exception as e:
            logger.warning(f"⚠️ Impossible de réchauffer le pipeline: {e}")
            logger.warning("Le pipeline sera initialisé à la première requête")

        # Enregistrement du temps de démarrage
        app.state.start_time = datetime.now()

        logger.info("✅ API démarrée avec succès")
        logger.info(f"📚 Documentation disponible sur: http://localhost:8081/docs")
        logger.info(f"💚 Health check disponible sur: http://localhost:8081/health")

    except Exception as e:
        logger.error(f"❌ Erreur au démarrage: {str(e)}", exc_info=True)
        # On ne raise pas l'exception pour permettre à l'API de démarrer quand même
        logger.warning("⚠️ L'API démarrera en mode dégradé")

    yield

    # Shutdown
    logger.info("🛑 Arrêt de l'API...")

    try:
        from src.scoring.core.score_registry import scorer_registry
        scorer_registry.clear_instances()
        logger.info("✅ API arrêtée proprement")
    except Exception as e:
        logger.error(f"❌ Erreur à l'arrêt: {str(e)}")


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
    * **Data** - Accès aux données utilisateurs et posts depuis la base
    
    ## Deux modes d'utilisation:
    
    1. **Mode Lookup** (recommandé): Fournir uniquement `user_id`, les données sont récupérées automatiquement
    2. **Mode Direct**: Fournir `user_data` et `posts` complets (UserEntityDTO et PostEntityDTO)
    
    ## Authentification
    
    Certains endpoints d'administration nécessitent une clé API valide.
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

app.include_router(scoring_router.router, prefix="/api/instagram_scoring/scoring", tags=["Scoring"])
app.include_router(scorers_router.router, prefix="/api/instagram_scoring/scorers", tags=["Scorers"])
app.include_router(monitoring_router.router, prefix="/api/instagram_scoring/monitoring", tags=["Monitoring"])
app.include_router(admin_router.router, prefix="/api/instagram_scoring/admin", tags=["Admin"])
app.include_router(data_router.router)

# Router spécialisé pour l'analyse religieuse (si disponible)
try:
    from api.routers import religious
    app.include_router(religious.router, prefix="/api/instagram_scoring/content", tags=["Content Analysis"])
    logger.info("✅ Router religious chargé")
except ImportError:
    logger.warning("⚠️ Router religious non disponible")


@app.get("/", tags=["Root"])
async def root():
    """
    Endpoint racine - Information sur l'API.
    
    Retourne les informations de base sur l'API et les liens vers la documentation.
    """
    try:
        from src.scoring.core.score_registry import scorer_registry
        summary = scorer_registry.get_registry_summary()
        
        return {
            "name": "Instagram Scoring API",
            "version": "1.0.0",
            "status": "running",
            "timestamp": datetime.now().isoformat(),
            "scorers": {
                "total": summary['total_registered'],
                "enabled": summary['total_enabled']
            },
            "links": {
                "documentation": "/docs",
                "health_check": "/health",
                "scorers": "/api/instagram_scoring/scorers/list",
                "metrics": "/api/instagram_scoring/monitoring/metrics"
            }
        }
    except Exception as e:
        logger.warning(f"Erreur récupération summary: {e}")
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
    - Configuration
    
    Returns:
        HealthCheckResponse avec le statut détaillé de tous les composants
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
        logger.error(f"❌ Erreur health check: {str(e)}")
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
    logger.error(f"❌ Exception non gérée: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": 500,
                "message": "Internal server error",
                "timestamp": datetime.now().isoformat(),
                "details": str(exc) if app.debug else None  # Détails seulement en debug
            }
        }
    )


# Point d'entrée pour lancer l'application
if __name__ == "__main__":
    import os
    
    # Configuration depuis les variables d'environnement
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8081"))
    reload = os.getenv("API_RELOAD", "True").lower() == "true"
    
    logger.info(f"🚀 Lancement de l'API sur {host}:{port}")
    logger.info(f"📝 Mode reload: {reload}")
    
    uvicorn.run(
        "api.main:app",
        host=host,
        port=port,
        reload=reload,  # Mode développement
        log_level="info"
    )