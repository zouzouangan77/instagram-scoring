"""
Router pour l'administration du système.

Endpoints:
- POST /cache/clear - Vider le cache
- POST /cache/invalidate - Invalider des entrées spécifiques
- GET /cache/stats - Statistiques du cache
- POST /config/reload - Recharger la configuration
- PUT /config/update - Mettre à jour la configuration
- POST /warm-up - Réchauffer le système
"""

from fastapi import APIRouter, Body, HTTPException, Header
from typing import Optional
import logging
from datetime import datetime

from ..models.admin_model import (CacheOperation, CacheOperationResponse, ConfigUpdateRequest, ConfigUpdateResponse, MaintenanceModeRequest)

logger = logging.getLogger(__name__)

router = APIRouter()


# Fonction d'authentification simple (à améliorer en production)
def verify_admin_token(x_admin_token: Optional[str] = Header(None)):
    """Vérifie le token d'administration."""
    # TODO: Implémenter une vraie authentification en production
    if not x_admin_token:
        raise HTTPException(status_code=401, detail="Token d'administration requis")

    # Pour l'exemple, on accepte un token simple
    if x_admin_token != "admin-secret-token":
        raise HTTPException(status_code=403, detail="Token invalide")

    return True


@router.post("/cache/clear", response_model=CacheOperationResponse,
             summary="Vider le cache")
async def clear_cache(admin_auth: bool = Header(None, include_in_schema=False)):
    """Vide complètement le cache du système."""
    try:
        from src.utils.cache_manager import get_cache_manager

        if not hasattr(get_cache_manager(), 'clear'):
            return CacheOperationResponse(
                success=False,
                operation='clear',
                message='Cache manager ne supporte pas l\'opération clear',
                items_affected=0
            )

        items_cleared = get_cache_manager().clear()
        logger.warning("Cache vidé par un administrateur")

        return CacheOperationResponse(
            success=True,
            operation='clear',
            message='Cache vidé avec succès',
            items_affected=items_cleared if isinstance(items_cleared, int) else None
        )

    except Exception as e:
        logger.error(f"Erreur vidage cache: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du vidage: {str(e)}")


@router.post("/cache/invalidate", response_model=CacheOperationResponse,
             summary="Invalider des entrées de cache")
async def invalidate_cache(
        operation: CacheOperation,
        admin_auth: bool = Header(None, include_in_schema=False)
):
    """Invalide des entrées spécifiques du cache."""
    try:
        from src.utils.cache_manager import get_cache_manager

        items_invalidated = 0

        if operation.operation == 'invalidate_user' and operation.target:
            cache_key = f"scores:{operation.target}"
            if hasattr(get_cache_manager(), 'delete'):
                get_cache_manager().delete(cache_key)
                items_invalidated += 1

            from src.scoring.core.score_registry import scorer_registry
            for scorer_name in scorer_registry.get_available_scorers():
                individual_key = f"score:{operation.target}:{scorer_name}"
                if hasattr(get_cache_manager(), 'delete'):
                    get_cache_manager().delete(individual_key)
                    items_invalidated += 1

        elif operation.operation == 'invalidate_scorer' and operation.target:
            message = f"Invalidation du scorer '{operation.target}' (non implémenté complètement)"

        logger.warning(f"Cache invalidé: {operation.operation} - {operation.target}")

        return CacheOperationResponse(
            success=True,
            operation=operation.operation,
            message=f'Invalidation effectuée pour {operation.target}',
            items_affected=items_invalidated
        )

    except Exception as e:
        logger.error(f"Erreur invalidation cache: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'invalidation: {str(e)}")


@router.get("/cache/stats", response_model=dict, summary="Statistiques du cache")
async def get_cache_stats():
    """Récupère les statistiques d'utilisation du cache."""
    try:
        from src.utils.cache_manager import get_cache_manager

        stats = {
            'cache_enabled': hasattr(get_cache_manager(), 'get'),
            'timestamp': datetime.now().isoformat()
        }

        if hasattr(get_cache_manager(), 'get_stats'):
            cache_stats = get_cache_manager().get_stats()
            stats.update(cache_stats)
        else:
            stats['message'] = 'Statistiques détaillées non disponibles'

        logger.info("Statistiques du cache récupérées")
        return stats

    except Exception as e:
        logger.error(f"Erreur stats cache: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.post("/config/reload", response_model=dict, summary="Recharger la configuration")
async def reload_configuration(admin_auth: bool = Header(None, include_in_schema=False)):
    """Recharge toutes les configurations depuis les fichiers."""
    try:
        from src.utils.config_manager import config_manager
        from src.scoring.core.score_registry import scorer_registry

        config_manager.load_config('scoring_config', reload=True)
        scorer_registry.clear_instances()
        scorer_names = scorer_registry.get_available_scorers(enabled_only=False)

        logger.warning("Configuration rechargée par un administrateur")

        return {
            'success': True,
            'message': 'Configuration rechargée avec succès',
            'configs_reloaded': ['scoring_config'],
            'scorers_cleared': len(scorer_names),
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Erreur rechargement config: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du rechargement: {str(e)}")


@router.put("/config/update", response_model=ConfigUpdateResponse,
            summary="Mettre à jour la configuration")
async def update_configuration(
        request: ConfigUpdateRequest,
        admin_auth: bool = Header(None, include_in_schema=False)
):
    """Met à jour la configuration d'un élément spécifique."""
    try:
        from src.utils.config_manager import config_manager
        from src.scoring.core.score_registry import scorer_registry

        config_manager.update_config(request.config_name, request.config_data)

        reloaded_scorers = []
        if request.reload_scorers:
            scorer_names = scorer_registry.get_available_scorers(enabled_only=False)
            for scorer_name in scorer_names:
                scorer_registry.reload_scorer(scorer_name)
                reloaded_scorers.append(scorer_name)

        logger.warning(f"Configuration '{request.config_name}' mise à jour par un administrateur")

        return ConfigUpdateResponse(
            success=True,
            config_name=request.config_name,
            message=f"Configuration '{request.config_name}' mise à jour avec succès",
            reloaded_scorers=reloaded_scorers if request.reload_scorers else None
        )

    except Exception as e:
        logger.error(f"Erreur mise à jour config: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la mise à jour: {str(e)}")


@router.post("/warm-up", response_model=dict, summary="Réchauffer le système")
async def warm_up_system():
    """Réchauffe le système en initialisant tous les scorers."""
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from db_data.models.user.user_entity_dto import UserEntityDTO
        from db_data.models.post.post_entity_dto import PostEntityDTO

        start_time = datetime.now()

        # ✅ Types corrects selon les DTOs
        sample_user = UserEntityDTO(
            id="999999",  # STRING
            name="Warmup Test User",
            biography="Test biography for warmup 🙏 #faith #blessed",
            nbFollowers=10000,
            nbFollowings=500,
            nbPublications=200,
            externalUrl="https://example.com",
            enable=True
        )

        sample_posts = [
            PostEntityDTO(
                id=999991,  # INTEGER
                caption="Test post with religious content 🙏 faith blessed",
                hashtags=["faith", "blessed", "test"],
                likesCount=150,
                commentsCount=20,
                posted_at=datetime.now(),
                userId="999999",
                createdAt=datetime.now()
            ),
            PostEntityDTO(
                id=999992,  # INTEGER
                caption="Another test post for warmup",
                hashtags=["test", "warmup"],
                likesCount=100,
                commentsCount=10,
                posted_at=datetime.now(),
                userId="999999",
                createdAt=datetime.now()
            )
        ]

        warmup_result = scoring_pipeline.warm_up(
            sample_user=sample_user,
            sample_posts=sample_posts
        )

        warmup_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"Système réchauffé en {warmup_time:.3f}s")

        return {
            'success': True,
            'message': 'Système réchauffé avec succès',
            'warmup_time_seconds': warmup_time,
            'scorers_loaded': warmup_result.get('loaded_scorers', 0),
            'scorers_total': warmup_result.get('total_scorers', 0),
            'failed_scorers': warmup_result.get('failed_scorers', []),
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Erreur warm-up: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du réchauffement: {str(e)}")


@router.get("/system/status", response_model=dict, summary="Status système complet")
async def get_system_status():
    """Récupère un status complet du système."""
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.score_registry import scorer_registry

        health = scoring_pipeline.health_check()
        metrics = scoring_pipeline.get_performance_metrics()
        registry_summary = scorer_registry.get_registry_summary()

        logger.info("Status système récupéré")

        return {
            'api_status': 'running',
            'health_status': health['status'],
            'pipeline_status': {
                'cache_enabled': metrics['configuration']['cache_enabled'],
                'parallel_enabled': metrics['configuration']['parallel_enabled'],
                'total_calculations': sum(m.get('count', 0) for m in metrics['execution_metrics'].values()),
                'total_errors': sum(metrics['error_metrics'].values())
            },
            'scorers_status': {
                'total_registered': registry_summary['total_registered'],
                'total_enabled': registry_summary['total_enabled'],
                'has_dependency_errors': registry_summary['has_dependency_errors']
            },
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Erreur status système: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.post("/maintenance/mode", response_model=dict,
             summary="Activer/Désactiver le mode maintenance")
async def toggle_maintenance_mode(
    request: MaintenanceModeRequest,
    admin_auth: bool = Header(None, include_in_schema=False)
):
    """
    Active ou désactive le mode maintenance.
    
    En mode maintenance, toutes les routes API (sauf admin et health) 
    retourneront une erreur 503 Service Unavailable.
    
    Args:
        request: Requête avec enabled (bool), message et duration_seconds optionnels
        
    Returns:
        Status du mode maintenance après modification
    """
    try:
        from src.utils.maintenance_manager import maintenance_manager
        
        if request.enabled:
            # Passer duration_seconds au manager
            maintenance_manager.enable(
                message=request.message,
                enabled_by="admin",
                duration_seconds=request.duration_seconds  #  AJOUTÉ
            )
            
            duration_msg = f" (durée: {request.duration_seconds}s)" if request.duration_seconds else ""
            logger.warning(f"🚧 Mode maintenance ACTIVÉ: {request.message or 'Aucun message'}{duration_msg}")
        else:
            maintenance_manager.disable()
            logger.warning(" Mode maintenance DÉSACTIVÉ")
        
        # Récupérer le nouveau status
        status = maintenance_manager.get_status()
        
        return {
            'success': True,
            'maintenance': status,
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Erreur toggle maintenance: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors du changement de mode: {str(e)}"
        )


@router.get("/maintenance/status", response_model=dict,
            summary="Status du mode maintenance")
async def get_maintenance_status():
    """Récupère le statut actuel du mode maintenance."""
    try:
        from src.utils.maintenance_manager import maintenance_manager
        
        status = maintenance_manager.get_status()
        
        return {
            'maintenance': status,
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Erreur status maintenance: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")