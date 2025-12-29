"""
API REST pour le système de scoring Instagram.
Avec initialisation du KeywordManager global au démarrage.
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
import os
import json

# ✅ CONFIGURATION DES CHEMINS AVANT TOUT IMPORT
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Importer et configurer le config_manager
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
    """Gestionnaire de cycle de vie de l'application."""
    # ==================== STARTUP ====================
    logger.info("🚀 Démarrage de l'API Instagram Scoring...")

    try:
        # 🎯 ÉTAPE 0: Initialisation de l'AuthService
        logger.info("🔐 Initialisation de l'authentification...")
        from api.service.auth_service import initialize_auth_service
        
        secret_key = os.getenv("AUTH_SECRET_KEY", "your-secret-key-change-in-production-min-32-chars")
        if len(secret_key) < 32:
            logger.warning("⚠️ SECRET_KEY trop courte, utilisation d'une clé par défaut (à changer en production)")
            secret_key = "super-secret-key-for-development-only-32chars!"
        
        auth_service = initialize_auth_service(
            secret_key=secret_key,
            algorithm="HS256",
            access_token_expire_minutes=30,
            refresh_token_expire_days=7,
        )
        logger.info("✅ AuthService initialisé")

        # 🎯 ÉTAPE 1: Initialisation du KeywordManager GLOBAL
        logger.info("📚 Initialisation du KeywordManager...")
        from src.scoring.core.keyword_manager import initialize_keyword_manager
        keyword_manager = initialize_keyword_manager()
        logger.info(
            f"✅ KeywordManager chargé: "
            f"{len(keyword_manager.get_religious_keywords())} mots-clés religieux"
        )

        # 🎯 ÉTAPE 2: Initialisation du système de scoring
        from src.scoring.core.score_registry import scorer_registry
        from src.scoring.core.score_pipeline import scoring_pipeline

        # Auto-découverte des scorers
        current_dir = Path(__file__).parent.parent
        scorers_path = current_dir / "src" / "scoring"

        logger.info(f"🔍 Recherche des scorers dans: {scorers_path}")

        if scorers_path.exists():
            scorer_registry.auto_discover_scorers(base_path=str(scorers_path))
            
            summary = scorer_registry.get_registry_summary()
            logger.info(
                f"✅ {summary['total_registered']} scorers enregistrés, "
                f"{summary['total_enabled']} activés"
            )
        else:
            logger.warning(f"⚠️ Chemin des scorers non trouvé: {scorers_path}")

        # 🎯 ÉTAPE 3: Réchauffement du pipeline
        try:
            from db_data.models.user.user_entity_dto import UserEntityDTO
            from db_data.models.post.post_entity_dto import PostEntityDTO
            
            sample_user = UserEntityDTO(
                id="999999",
                name="Test User",
                biography="Test biography for warmup 🙏",
                nbFollowers=10000,
                nbFollowings=500,
                nbPublications=200,
                enable=True
            )

            sample_posts = [
                PostEntityDTO(
                    id=999991,
                    caption="Test post for warmup faith blessed",
                    hashtags=["test", "warmup"],
                    likesCount=100,
                    commentsCount=10,
                    posted_at=datetime.now(),
                    userId="999999",
                    createdAt=datetime.now()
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

        # Enregistrement du temps de démarrage
        app.state.start_time = datetime.now()

        logger.info("✅ API démarrée avec succès")
        logger.info(f"📚 Documentation: http://localhost:8081/docs")
        logger.info(f"💚 Health check: http://localhost:8081/health")

    except Exception as e:
        logger.error(f"❌ Erreur au démarrage: {str(e)}", exc_info=True)
        logger.warning("⚠️ L'API démarrera en mode dégradé")

    yield

    # ==================== SHUTDOWN ====================
    logger.info("🛑 Arrêt de l'API...")

    try:
        from src.scoring.core.score_registry import scorer_registry
        scorer_registry.clear_instances()
        logger.info("✅ API arrêtée proprement")
    except Exception as e:
        logger.error(f"❌ Erreur à l'arrêt: {str(e)}")


# ==================== CRÉATION DE L'APPLICATION ====================

app = FastAPI(
    title="Instagram Scoring API",
    description="""
    API complète pour le calcul de scores Instagram avec KeywordManager global optimisé.
    
    ## Optimisations:
    
    * **KeywordManager Singleton** - Chargé UNE FOIS au démarrage et partagé par tous les scorers
    * **Patterns Pré-compilés** - Tous les regex compilés au démarrage (5-10x plus rapide)
    * **Cache LRU** - Réutilisation des calculs identiques
    * **Vectorisation NumPy** - Calculs rapides sur les posts
    
    ## Fonctionnalités:
    
    * **Scoring** - Calcul de scores pour utilisateurs individuels ou en batch
    * **Scorers** - Gestion et configuration des différents scorers
    * **Monitoring** - Métriques de performance et health checks
    * **Admin** - Administration du système (cache, configuration)
    * **Data** - Accès aux données utilisateurs et posts
    """,
    version="1.0.0",
    lifespan=lifespan
)

# ==================== CONFIGURATION CORS DEPUIS .ENV ====================

# Récupérer les origines depuis .env
cors_origins_str = os.getenv("CORS_ORIGINS", '["*"]')
try:
    cors_origins = json.loads(cors_origins_str)
except json.JSONDecodeError:
    logger.warning("⚠️ CORS_ORIGINS invalide dans .env, utilisation de ['*']")
    cors_origins = ["*"]

cors_credentials = os.getenv("CORS_CREDENTIALS", "true").lower() == "true"

cors_methods_str = os.getenv("CORS_METHODS", '["*"]')
try:
    cors_methods = json.loads(cors_methods_str)
except json.JSONDecodeError:
    cors_methods = ["*"]

cors_headers_str = os.getenv("CORS_HEADERS", '["*"]')
try:
    cors_headers = json.loads(cors_headers_str)
except json.JSONDecodeError:
    cors_headers = ["*"]

logger.info(f"🌐 CORS configuré - Origins: {cors_origins}")

# ==================== ORDRE CRITIQUE DES MIDDLEWARES ====================
# ⚠️ L'ORDRE EST IMPORTANT !
# Les middlewares sont exécutés de BAS EN HAUT (dernier ajouté = premier exécuté)

# 1️⃣ CORS EN PREMIER - Doit traiter les requêtes OPTIONS avant tout
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=cors_credentials,
    allow_methods=cors_methods,
    allow_headers=cors_headers,
    expose_headers=["*"],
)

# 2️⃣ MAINTENANCE - Vérifie le mode maintenance
from api.middleware.maintenance_middleware import MaintenanceMiddleware
app.add_middleware(MaintenanceMiddleware)

# 3️⃣ AUTHENTIFICATION - Vérifie les tokens (mais pas pour OPTIONS)
from api.middleware.auth_middleware import AuthMiddleware
app.add_middleware(AuthMiddleware)

# ==================== INCLUSION DES ROUTERS ====================

from api.routers import (
    scoring_router,
    scorers_router,
    monitoring_router,
    admin_router,
    data_router,
    auth_router,
    scheduler_router
)

app.include_router(auth_router.router, prefix="/api/instagram_scoring/auth", tags=["Authentication"])
app.include_router(scoring_router.router, prefix="/api/instagram_scoring/scoring", tags=["Scoring"])
app.include_router(scorers_router.router, prefix="/api/instagram_scoring/scorers", tags=["Scorers"])
app.include_router(monitoring_router.router, prefix="/api/instagram_scoring/monitoring", tags=["Monitoring"])
app.include_router(admin_router.router, prefix="/api/instagram_scoring/admin", tags=["Admin"])
app.include_router(scheduler_router.router, prefix="/api/instagram_scoring", tags=["Scheduler"])
app.include_router(data_router.router)

# Router religieux
try:
    from api.routers import religious
    app.include_router(religious.router, prefix="/api/instagram_scoring/content", tags=["Content Analysis"])
    logger.info("✅ Router religious chargé")
except ImportError:
    logger.warning("⚠️ Router religious non disponible")


@app.get("/", tags=["Root"])
async def root():
    """Endpoint racine - Information sur l'API."""
    try:
        from src.scoring.core.score_registry import scorer_registry
        from src.scoring.core.keyword_manager import keyword_manager
        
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
            "keyword_manager": {
                "religious_keywords": len(keyword_manager.get_religious_keywords()),
                "student_keywords": len(keyword_manager.get_student_keywords()),
                "compiled_patterns": len(keyword_manager.get_compiled_religious_patterns())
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
            "timestamp": datetime.now().isoformat()
        }


@app.get("/health", response_model=HealthCheckResponse, tags=["Root"])
async def health_check():
    """Health check de l'API."""
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.keyword_manager import keyword_manager

        health_status = scoring_pipeline.health_check()

        # Ajout du statut du KeywordManager
        health_status['checks']['keyword_manager'] = {
            'status': 'healthy' if keyword_manager.get_religious_keywords() else 'unhealthy',
            'keywords_loaded': len(keyword_manager.get_religious_keywords()),
            'patterns_compiled': len(keyword_manager.get_compiled_religious_patterns())
        }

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
                "timestamp": datetime.now().isoformat()
            }
        }
    )


# ==================== POINT D'ENTRÉE ====================

if __name__ == "__main__":
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8081"))
    reload = os.getenv("API_RELOAD", "True").lower() == "true"
    
    logger.info(f"🚀 Lancement de l'API sur {host}:{port}")
    logger.info(f"📝 Mode reload: {reload}")
    
    uvicorn.run(
        "api.main:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )