"""
Router pour l'accès aux données Instagram depuis la base de données.
Utilise les services UserService et PostService pour une architecture propre.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
import logging

# ✅ IMPORT DE LA CONFIG CENTRALISÉE
from db_data.database import get_database_config

from db_data.loader.data_loader import InstagramDataLoader, LoaderConfig, DatabaseConfig
from db_data.services.user_service import UserService
from db_data.services.post_service import PostService
from db_data.repositories.user_repository import UserRepository
from db_data.repositories.post_repository import PostRepository
from src.utils.cache_manager import get_cache_manager

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/data",
    tags=["Data Loader"],
    responses={404: {"description": "Not found"}},
)


# ===============================
# 🔧 INITIALISATION GLOBALE
# ===============================

def init_services():
    """
    Initialise les services avec la configuration centralisée.
    Utilise database.py pour une configuration unique.
    """
    # ✅ UTILISER LA CONFIG CENTRALISÉE
    db_config_dict = get_database_config()
    
    db_config = DatabaseConfig(
        type=db_config_dict['type'],
        host=db_config_dict['host'],
        port=db_config_dict['port'],
        database=db_config_dict['database'],
        username=db_config_dict['username'],
        password=db_config_dict['password']
    )
    
    logger.info(
        f"🔌 Connexion DB configurée: "
        f"{db_config.database}@{db_config.host}:{db_config.port} "
        f"(user: {db_config.username})"
    )
    
    loader_config = LoaderConfig(
        cache_enabled=True,
        cache_ttl_seconds=1800,
        database=db_config
    )
    
    data_loader = InstagramDataLoader(loader_config, get_cache_manager)
    
    user_service = UserService(
        repository=UserRepository(data_loader=data_loader)
    )
    post_service = PostService(
        repository=PostRepository(data_loader=data_loader)
    )
    
    return user_service, post_service, data_loader


# Initialisation au démarrage
try:
    _user_service, _post_service, _loader = init_services()
    logger.info("✅ Services de données initialisés avec succès")
except Exception as e:
    logger.error(f"❌ Erreur initialisation services: {e}", exc_info=True)
    _user_service = None
    _post_service = None
    _loader = None


# ===============================
# 📊 ROUTES UTILISATEURS
# ===============================

@router.get("/users", summary="Liste des utilisateurs")
def get_all_users(
    limit: int = Query(10, ge=1, le=100, description="Nombre maximum d'utilisateurs")
):
    """Retourne une liste d'utilisateurs (UserEntityDTO)."""
    if not _user_service:
        raise HTTPException(status_code=503, detail="Service non disponible")
    
    try:
        users = _user_service.list_users(limit=limit)
        
        return {
            "count": len(users),
            "data": [user.dict() for user in users]
        }
    except Exception as e:
        logger.error(f"❌ Erreur: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_id}", summary="Détails d'un utilisateur")
def get_user_by_id(user_id: str):
    """Retourne un utilisateur spécifique (UserEntityDTO)."""
    if not _user_service:
        raise HTTPException(status_code=503, detail="Service non disponible")
    
    try:
        user = _user_service.get_user(user_id)
        
        if not user:
            raise HTTPException(status_code=404, detail=f"Utilisateur '{user_id}' non trouvé")
        
        return user.dict()
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_id}/followers", summary="Followers d'un utilisateur")
def get_user_followers(
    user_id: str,
    limit: int = Query(50, ge=1, le=500, description="Nombre maximum de followers")
):
    """Retourne les followers d'un utilisateur."""
    if not _user_service:
        raise HTTPException(status_code=503, detail="Service non disponible")
    
    try:
        # Vérifier que l'utilisateur existe
        user = _user_service.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail=f"Utilisateur '{user_id}' non trouvé")
        
        followers = _user_service.get_followers(user_id, limit=limit)
        
        return {
            "user_id": user_id,
            "username": user.name,
            "total_followers": user.nbFollowers,
            "count": len(followers),
            "data": [f.dict() for f in followers]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_id}/followings", summary="Followings d'un utilisateur")
def get_user_followings(
    user_id: str,
    limit: int = Query(50, ge=1, le=500, description="Nombre maximum de followings")
):
    """Retourne les comptes suivis par un utilisateur."""
    if not _user_service:
        raise HTTPException(status_code=503, detail="Service non disponible")
    
    try:
        # Vérifier que l'utilisateur existe
        user = _user_service.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail=f"Utilisateur '{user_id}' non trouvé")
        
        followings = _user_service.get_following(user_id, limit=limit)
        
        return {
            "user_id": user_id,
            "username": user.name,
            "total_followings": user.nbFollowings,
            "count": len(followings),
            "data": [f.dict() for f in followings]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ===============================
# 📝 ROUTES POSTS
# ===============================

@router.get("/users/{user_id}/posts", summary="Posts d'un utilisateur")
def get_user_posts(
    user_id: str,
    limit: int = Query(50, ge=1, le=200, description="Nombre maximum de posts")
):
    """Retourne les posts d'un utilisateur (PostEntityDTO)."""
    if not _user_service or not _post_service:
        raise HTTPException(status_code=503, detail="Services non disponibles")
    
    try:
        # Vérifier que l'utilisateur existe
        user = _user_service.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail=f"Utilisateur '{user_id}' non trouvé")
        
        posts = _post_service.get_user_posts(user_id, limit=limit)
        
        return {
            "user_id": user_id,
            "username": user.name,
            "total_posts": len(posts),
            "count": len(posts),
            "data": [post.dict() for post in posts]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ===============================
# 📊 ROUTES STATISTIQUES
# ===============================

@router.get("/stats/top-users", summary="Top utilisateurs par followers")
def get_top_users(
    limit: int = Query(10, ge=1, le=50, description="Nombre d'utilisateurs")
):
    """Retourne les utilisateurs avec le plus de followers."""
    if not _user_service:
        raise HTTPException(status_code=503, detail="Service non disponible")
    
    try:
        top_users = _user_service.get_top_followed_users(top_n=limit)
        
        return {
            "count": len(top_users),
            "data": [user.dict() for user in top_users]
        }
    except Exception as e:
        logger.error(f"❌ Erreur: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ===============================
# 🔍 ROUTE DE DIAGNOSTIC
# ===============================

@router.get("/health", summary="Vérification de l'état des services")
def health_check():
    """Vérifie l'état des services et de la connexion DB."""
    try:
        db_config_dict = get_database_config()
        
        status = {
            "services": {
                "user_service": _user_service is not None,
                "post_service": _post_service is not None,
                "data_loader": _loader is not None
            },
            "database": {
                "type": db_config_dict['type'],
                "host": db_config_dict['host'],
                "port": db_config_dict['port'],
                "database": db_config_dict['database'],
                "username": db_config_dict['username']
                # ⚠️ Ne jamais exposer le password dans une API!
            }
        }
        
        # Test de connexion simple
        if _user_service:
            try:
                test_users = _user_service.list_users(limit=1)
                status["database"]["connection"] = "OK"
                status["database"]["test_query"] = "SUCCESS"
            except Exception as e:
                status["database"]["connection"] = "ERROR"
                status["database"]["error"] = str(e)
        
        return status
    except Exception as e:
        logger.error(f"❌ Health check error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))