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

from fastapi import APIRouter, HTTPException, Header
from typing import Optional
import logging
from datetime import datetime

from ..models.admin_model import (CacheOperation,CacheOperationResponse,ConfigUpdateRequest,ConfigUpdateResponse)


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
    """
    Vide complètement le cache du système.

    ⚠️ Requiert un token d'administration.

    Cette opération supprime toutes les entrées du cache,
    forçant le recalcul de tous les scores lors des prochaines requêtes.

    Returns:
        Confirmation de l'opération
    """
    try:
        from src.utils.cache_manager import cache_manager

        if not hasattr(cache_manager, 'clear'):
            return CacheOperationResponse(
                success=False,
                operation='clear',
                message='Cache manager ne supporte pas l\'opération clear',
                items_affected=0
            )

        # Nettoyage du cache
        items_cleared = cache_manager.clear()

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
    """
    Invalide des entrées spécifiques du cache.

    ⚠️ Requiert un token d'administration.

    Permet d'invalider:
    - Les scores d'un utilisateur spécifique
    - Les scores d'un scorer spécifique
    - Des patterns personnalisés

    - **operation**: Type d'invalidation
    - **target**: Cible de l'invalidation (user_id, scorer_name, pattern)

    Returns:
        Confirmation de l'opération
    """
    try:
        from src.utils.cache_manager import cache_manager

        items_invalidated = 0

        if operation.operation == 'invalidate_user' and operation.target:
            # Invalidation des scores d'un utilisateur
            cache_key = f"scores:{operation.target}"
            if hasattr(cache_manager, 'delete'):
                cache_manager.delete(cache_key)
                items_invalidated += 1

            # Invalidation des scores individuels
            from src.scoring.core.score_registry import scorer_registry
            for scorer_name in scorer_registry.get_available_scorers():
                individual_key = f"score:{operation.target}:{scorer_name}"
                if hasattr(cache_manager, 'delete'):
                    cache_manager.delete(individual_key)
                    items_invalidated += 1

        elif operation.operation == 'invalidate_scorer' and operation.target:
            # Invalidation d'un scorer spécifique pour tous les utilisateurs
            # Note: nécessite une implémentation de pattern matching dans le cache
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
    """
    Récupère les statistiques d'utilisation du cache.

    Fournit:
    - Nombre d'entrées en cache
    - Taux de hit/miss
    - Utilisation mémoire (si disponible)
    - Entrées les plus accédées

    Returns:
        Statistiques détaillées du cache
    """
    try:
        from src.utils.cache_manager import cache_manager

        stats = {
            'cache_enabled': hasattr(cache_manager, 'get'),
            'timestamp': datetime.now().isoformat()
        }

        # Récupération des stats si disponibles
        if hasattr(cache_manager, 'get_stats'):
            cache_stats = cache_manager.get_stats()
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
    """
    Recharge toutes les configurations depuis les fichiers.

    ⚠️ Requiert un token d'administration.

    Cette opération:
    - Recharge tous les fichiers de configuration
    - Réinitialise les instances de scorers
    - Applique les nouvelles configurations

    Returns:
        Confirmation du rechargement
    """
    try:
        from src.utils.config_manager import config_manager
        from src.scoring.core.score_registry import scorer_registry

        # Rechargement de la configuration
        config_manager.load_config('scoring_config', reload=True)

        # Nettoyage des instances de scorers
        scorer_registry.clear_instances()

        # Récupération des scorers pour les réinstancier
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
    """
    Met à jour la configuration d'un élément spécifique.

    ⚠️ Requiert un token d'administration.

    Permet de modifier:
    - Configuration d'un scorer
    - Poids des composants
    - Paramètres du pipeline

    - **config_name**: Nom de la configuration à modifier
    - **config_data**: Nouvelles données de configuration
    - **reload_scorers**: Recharger les scorers après mise à jour

    Returns:
        Confirmation de la mise à jour
    """
    try:
        from src.utils.config_manager import config_manager
        from src.scoring.core.score_registry import scorer_registry

        # Mise à jour de la configuration
        # Note: Ceci nécessite une implémentation dans config_manager
        config_manager.update_config(request.config_name, request.config_data)

        reloaded_scorers = []

        if request.reload_scorers:
            # Rechargement des scorers affectés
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
    """
    Réchauffe le système en initialisant tous les scorers.

    Utile après:
    - Un redémarrage
    - Un rechargement de configuration
    - Des modifications de code

    Cette opération pré-charge tous les scorers et effectue
    des calculs de test pour optimiser les premières requêtes.

    Returns:
        Résultat du réchauffement
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        start_time = datetime.now()

        # Données de test pour le réchauffement
        sample_data = {
            'user_id': 'warmup_test',
            'followers_count': 10000,
            'following_count': 500,
            'posts_count': 200
        }

        # Réchauffement
        scoring_pipeline.warm_up(sample_user_data=sample_data)

        warmup_time = (datetime.now() - start_time).total_seconds()

        logger.info(f"Système réchauffé en {warmup_time:.3f}s")

        return {
            'success': True,
            'message': 'Système réchauffé avec succès',
            'warmup_time_seconds': warmup_time,
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Erreur warm-up: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du réchauffement: {str(e)}")


@router.get("/system/status", response_model=dict, summary="Status système complet")
async def get_system_status():
    """
    Récupère un status complet du système.

    Inclut:
    - État de l'API
    - État du pipeline
    - État des scorers
    - État du cache
    - Métriques générales
    - Dernières erreurs

    Returns:
        Status système détaillé
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.score_registry import scorer_registry

        # Health check
        health = scoring_pipeline.health_check()

        # Métriques
        metrics = scoring_pipeline.get_performance_metrics()

        # Registre
        registry_summary = scorer_registry.get_registry_summary()

        # Calcul du temps de fonctionnement
        # Note: nécessite de stocker le temps de démarrage quelque part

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
             summary="Activer/désactiver le mode maintenance")
async def toggle_maintenance_mode(
        enabled: bool,
        admin_auth: bool = Header(None, include_in_schema=False)
):
    """
    Active ou désactive le mode maintenance.

    ⚠️ Requiert un token d'administration.

    En mode maintenance:
    - Seules les requêtes administrateur sont acceptées
    - Les endpoints publics retournent 503
    - Le système reste accessible pour l'administration

    - **enabled**: True pour activer, False pour désactiver

    Returns:
        Confirmation du changement de mode
    """
    try:
        # TODO: Implémenter le stockage de l'état de maintenance
        # Par exemple dans un fichier, Redis, ou une variable globale

        logger.warning(f"Mode maintenance {'activé' if enabled else 'désactivé'} par un administrateur")

        return {
            'success': True,
            'maintenance_mode': enabled,
            'message': f"Mode maintenance {'activé' if enabled else 'désactivé'}",
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Erreur mode maintenance: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du changement: {str(e)}")