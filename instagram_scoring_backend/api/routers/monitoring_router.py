"""
Router pour le monitoring et les métriques de performance.

✅ REFACTORISATION : Utilise MetricsManager (Redis) pour métriques persistantes
- Métriques qui survivent aux redémarrages
- Métriques partagées entre workers Celery
- Métriques en temps réel depuis Redis

Endpoints:
- GET /metrics - Métriques globales de performance
- GET /metrics/{scorer_name} - Métriques d'un scorer spécifique
- GET /metrics/recent/{scorer_name} - Dernières exécutions d'un scorer
- GET /health - Health check détaillé (inclut Redis)
- POST /metrics/reset - Réinitialiser toutes les métriques
- GET /pipeline/info - Informations complètes du pipeline
- GET /stats/summary - Résumé statistique global
- GET /performance/comparison - Comparaison des scorers
"""

from fastapi import APIRouter, HTTPException, Query
import logging
from datetime import datetime, timezone
from typing import Optional

from ..models.monitoring_model import (
    PipelineMetrics,
    HealthCheckResponse,
)
from src.scoring.core.metrics_manager import get_metrics_manager  

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/metrics", response_model=PipelineMetrics, summary="Métriques de performance globales")
async def get_performance_metrics():
    """
    Récupère toutes les métriques de performance du système de scoring.

    ✅ NOUVEAU : Lecture depuis Redis via MetricsManager
    - Métriques persistantes (survivent aux redémarrages)
    - Partagées entre tous les workers
    - Temps d'exécution des scorers (count, mean, median, p95, p99)
    - Compteurs d'erreurs par scorer
    - Configuration actuelle du pipeline

    Returns:
        Métriques complètes du pipeline depuis Redis
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        # ✅ NOUVEAU : Récupération depuis Redis
        metrics = scoring_pipeline.get_performance_metrics()

        logger.info("✓ Métriques de performance récupérées (Redis)")

        return PipelineMetrics(**metrics)

    except Exception as e:
        logger.error(f"✗ Erreur récupération métriques: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors de la récupération des métriques: {str(e)}"
        )


@router.get("/metrics/{scorer_name}", response_model=dict, summary="Métriques d'un scorer spécifique")
async def get_scorer_metrics(scorer_name: str):
    """
    Récupère les métriques de performance d'un scorer spécifique depuis Redis.

    ✅ NOUVEAU : 
    - Statistiques d'exécution persistantes (mean, median, p95, p99)
    - Compteur d'erreurs partagé entre workers
    - Historique des 10000 dernières exécutions

    Args:
        scorer_name: Nom du scorer (ex: 'religious', 'sentiment', 'engagement')

    Returns:
        Métriques détaillées du scorer incluant:
        - Statistiques d'exécution (count, mean, median, min, max, p95, p99)
        - Nombre total d'erreurs
        - Métadonnées du scorer
        - Timestamp
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        # Vérification de l'existence du scorer
        scorer_instance = scorer_registry.get_scorer(scorer_name)
        if not scorer_instance:
            raise HTTPException(
                status_code=404,
                detail=f"Scorer '{scorer_name}' non trouvé dans le registre"
            )

        # ✅ NOUVEAU : Récupération depuis MetricsManager (Redis)
        metrics_manager = get_metrics_manager()
        
        # Statistiques d'exécution depuis Redis
        execution_stats = metrics_manager.get_execution_stats(f'{scorer_name}_execution')
        
        # Compteur d'erreurs depuis Redis
        error_count = metrics_manager.get_error_count(f'{scorer_name}_errors')
        dependency_errors = metrics_manager.get_error_count(f'{scorer_name}_dependency_errors')

        # Métadonnées du scorer (configuration)
        scorer_metadata = scorer_instance.get_score_metadata()

        result = {
            'scorer_name': scorer_name,
            'metadata': scorer_metadata,
            'execution_stats': execution_stats,  # ✅ Depuis Redis
            'errors': {
                'total': error_count,  # ✅ Depuis Redis
                'dependency_errors': dependency_errors  # ✅ Depuis Redis
            },
            'timestamp': datetime.now().isoformat(),
            'data_source': 'redis'  # ✅ Indication source données
        }

        logger.info(f"✓ Métriques récupérées pour scorer: {scorer_name} (Redis)")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"✗ Erreur métriques scorer {scorer_name}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors de la récupération des métriques: {str(e)}"
        )


@router.get("/metrics/recent/{scorer_name}", response_model=dict, 
            summary="Dernières exécutions d'un scorer")
async def get_recent_scorer_executions(
    scorer_name: str,
    count: int = Query(100, ge=1, le=1000, description="Nombre d'exécutions à récupérer")
):
    """
    Récupère les N dernières exécutions d'un scorer depuis Redis.

    ✅ NOUVEAU : Permet d'analyser les tendances récentes
    - Visualisation des temps d'exécution récents
    - Détection de dégradations de performance
    - Données en temps réel partagées entre workers

    Args:
        scorer_name: Nom du scorer
        count: Nombre d'exécutions à récupérer (1-1000, défaut: 100)

    Returns:
        Liste des temps d'exécution récents et statistiques associées
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        scorer_instance = scorer_registry.get_scorer(scorer_name)
        if not scorer_instance:
            raise HTTPException(
                status_code=404,
                detail=f"Scorer '{scorer_name}' non trouvé"
            )

        # ✅ NOUVEAU : Récupération depuis Redis
        metrics_manager = get_metrics_manager()
        recent_executions = metrics_manager.get_recent_executions(
            f'{scorer_name}_execution', 
            count
        )

        if not recent_executions:
            return {
                'scorer_name': scorer_name,
                'count': 0,
                'executions': [],
                'message': 'Aucune exécution enregistrée pour ce scorer'
            }

        # Calcul de statistiques sur les données récentes
        import statistics
        sorted_executions = sorted(recent_executions)

        result = {
            'scorer_name': scorer_name,
            'count': len(recent_executions),
            'executions': recent_executions,
            'recent_stats': {
                'mean': statistics.mean(recent_executions),
                'median': statistics.median(recent_executions),
                'min': min(recent_executions),
                'max': max(recent_executions),
                'p95': sorted_executions[int(len(sorted_executions) * 0.95)] if len(sorted_executions) > 20 else max(recent_executions)
            },
            'timestamp': datetime.now().isoformat(),
            'data_source': 'redis'
        }

        logger.info(f"✓ {len(recent_executions)} exécutions récentes récupérées pour {scorer_name}")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"✗ Erreur récupération exécutions {scorer_name}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health", response_model=HealthCheckResponse, 
            summary="Health check détaillé (inclut Redis)")
async def detailed_health_check():
    """
    Health check complet du système de scoring.

    ✅ NOUVEAU : Inclut la vérification de Redis/MetricsManager
    - État du registre des scorers
    - État de la configuration
    - État du cache
    - ✅ État de Redis (MetricsManager)
    - Performance du pipeline

    Returns:
        Status de santé détaillé avec tous les checks (inclut Redis)
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        # ✅ NOUVEAU : health_check() vérifie maintenant aussi Redis
        health_status = scoring_pipeline.health_check()

        logger.info(f"✓ Health check: {health_status['status']} (Redis inclus)")

        return HealthCheckResponse(**health_status, uptime_seconds=0)

    except Exception as e:
        logger.error(f"✗ Erreur health check: {str(e)}", exc_info=True)
        raise HTTPException(status_code=503, detail="Service unavailable")


@router.post("/metrics/reset", response_model=dict, 
             summary="Réinitialiser toutes les métriques (Redis)")
async def reset_metrics():
    """
    Réinitialise toutes les métriques de performance dans Redis.

    ✅ NOUVEAU : Efface toutes les métriques Redis
    - Supprime tous les compteurs d'exécution
    - Efface l'historique des temps d'exécution
    - Réinitialise les compteurs d'erreurs
    - Affecte TOUS les workers (métriques partagées)

    ⚠️ ATTENTION : Cette action affecte tous les workers Celery car les métriques
    sont partagées dans Redis.

    Returns:
        Confirmation de la réinitialisation avec nombre de métriques effacées
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.score_registry import scorer_registry

        # ✅ NOUVEAU : Reset dans Redis via MetricsManager
        scoring_pipeline.reset_metrics()

        # Reset des métriques individuelles de chaque scorer
        reset_count = 0
        for scorer_name in scorer_registry.get_available_scorers(enabled_only=False):
            scorer = scorer_registry.get_scorer(scorer_name)
            if scorer:
                scorer.reset_metrics()
                reset_count += 1

        logger.info("✓ Métriques réinitialisées (Redis)")

        return {
            'success': True,
            'message': 'Toutes les métriques ont été réinitialisées dans Redis',
            'pipeline_reset': True,
            'scorers_reset': reset_count,
            'data_source': 'redis',
            'timestamp': datetime.now().isoformat(),
            'warning': 'Cette action affecte tous les workers (métriques partagées)'
        }

    except Exception as e:
        logger.error(f"✗ Erreur reset métriques: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors de la réinitialisation: {str(e)}"
        )


@router.get("/pipeline/info", response_model=dict, 
            summary="Informations complètes du pipeline")
async def get_pipeline_info():
    """
    Récupère toutes les informations du pipeline de scoring.

    ✅ NOUVEAU : Inclut l'état de Redis/MetricsManager

    Inclut:
    - Configuration du pipeline
    - État du registre des scorers
    - ✅ Métriques de performance (Redis)
    - ✅ Status de santé (inclut Redis)
    - Résumé de la configuration

    Returns:
        Informations complètes du pipeline avec données Redis
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        info = scoring_pipeline.get_pipeline_info()

        logger.info("✓ Informations du pipeline récupérées")

        return info

    except Exception as e:
        logger.error(f"✗ Erreur info pipeline: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors de la récupération: {str(e)}"
        )


@router.get("/stats/summary", response_model=dict, 
            summary="Résumé statistique global (Redis)")
async def get_stats_summary():
    """
    Récupère un résumé des statistiques globales du système depuis Redis.

    ✅ NOUVEAU : Toutes les stats proviennent de Redis
    - Nombre total de calculs (agrégé entre workers)
    - Taux d'erreur global (partagé)
    - Temps d'exécution moyens (persistants)
    - Scorers les plus/moins utilisés
    - Vue d'ensemble du système

    Returns:
        Résumé statistique complet depuis Redis
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.score_registry import scorer_registry

        # ✅ NOUVEAU : Toutes les métriques viennent de Redis
        metrics = scoring_pipeline.get_performance_metrics()

        # Calcul des statistiques globales
        total_executions = sum(
            stats.get('count', 0)
            for stats in metrics['execution_metrics'].values()
        )

        total_errors = sum(metrics['error_metrics'].values())

        error_rate = (total_errors / max(1, total_executions)) * 100

        # Scorer le plus/moins utilisé
        scorer_usage = {}
        for metric_name, stats in metrics['execution_metrics'].items():
            if metric_name.endswith('_execution'):
                scorer_name = metric_name.replace('_execution', '')
                scorer_usage[scorer_name] = stats.get('count', 0)

        most_used = max(scorer_usage.items(), key=lambda x: x[1]) if scorer_usage else ('N/A', 0)
        least_used = min(scorer_usage.items(), key=lambda x: x[1]) if scorer_usage else ('N/A', 0)

        # Temps d'exécution moyen du pipeline
        pipeline_stats = metrics['execution_metrics'].get('pipeline_execution', {})
        avg_execution_time = pipeline_stats.get('mean', 0)

        logger.info("✓ Résumé statistique généré (Redis)")

        return {
            'total_calculations': total_executions,
            'total_errors': total_errors,
            'error_rate_percent': round(error_rate, 2),
            'average_execution_time_seconds': round(avg_execution_time, 3),
            'most_used_scorer': {
                'name': most_used[0],
                'usage_count': most_used[1]
            },
            'least_used_scorer': {
                'name': least_used[0],
                'usage_count': least_used[1]
            },
            'total_scorers': len(scorer_registry.get_available_scorers(enabled_only=False)),
            'enabled_scorers': len(scorer_registry.get_available_scorers(enabled_only=True)),
            'data_source': 'redis',  # ✅ Indication source
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"✗ Erreur résumé stats: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors de la génération du résumé: {str(e)}"
        )


@router.get("/performance/comparison", response_model=dict,
            summary="Comparaison de performance des scorers (Redis)")
async def compare_scorer_performance():
    """
    Compare les performances de tous les scorers depuis Redis.

    ✅ NOUVEAU : Données persistantes et partagées entre workers
    - Temps d'exécution moyens de tous les scorers
    - Taux d'erreur par scorer
    - Nombre d'utilisations (count)
    - Classement des scorers à optimiser

    Utile pour:
    - Identifier les scorers lents
    - Trouver les scorers avec le plus d'erreurs
    - Optimisation ciblée du système

    Returns:
        Comparaison détaillée des performances depuis Redis
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.score_registry import scorer_registry

        # ✅ NOUVEAU : Métriques depuis Redis
        metrics = scoring_pipeline.get_performance_metrics()

        scorer_performance = []

        for scorer_name in scorer_registry.get_available_scorers(enabled_only=True):
            exec_metric = f'{scorer_name}_execution'
            err_metric = f'{scorer_name}_errors'

            exec_stats = metrics['execution_metrics'].get(exec_metric, {})
            errors = metrics['error_metrics'].get(err_metric, 0)

            if exec_stats:
                usage_count = exec_stats.get('count', 0)
                error_rate = (errors / max(1, usage_count)) * 100

                scorer_performance.append({
                    'scorer_name': scorer_name,
                    'usage_count': usage_count,
                    'avg_execution_time': exec_stats.get('mean', 0),
                    'median_execution_time': exec_stats.get('median', 0),
                    'p95_execution_time': exec_stats.get('p95', 0),
                    'p99_execution_time': exec_stats.get('p99', 0),
                    'error_count': errors,
                    'error_rate_percent': round(error_rate, 2)
                })

        # Tri par temps d'exécution moyen (plus lent → plus rapide)
        sorted_by_time = sorted(
            scorer_performance, 
            key=lambda x: x['avg_execution_time'], 
            reverse=True
        )

        # Tri par taux d'erreur (plus d'erreurs → moins d'erreurs)
        sorted_by_errors = sorted(
            scorer_performance, 
            key=lambda x: x['error_rate_percent'], 
            reverse=True
        )

        logger.info("✓ Comparaison de performance générée (Redis)")

        return {
            'total_scorers_analyzed': len(scorer_performance),
            'slowest_scorers': sorted_by_time[:5],  # Top 5 plus lents
            'fastest_scorers': list(reversed(sorted_by_time[-5:])),  # Top 5 plus rapides
            'highest_error_rate': sorted_by_errors[:5],  # Top 5 plus d'erreurs
            'lowest_error_rate': list(reversed(sorted_by_errors[-5:])),  # Top 5 moins d'erreurs
            'data_source': 'redis',
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"✗ Erreur comparaison performance: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors de la comparaison: {str(e)}"
        )


@router.get("/redis/health", response_model=dict, 
            summary="Health check spécifique Redis/MetricsManager")
async def redis_metrics_health():
    """
    Health check spécifique pour Redis et le MetricsManager.

    ✅ NOUVEAU : Endpoint dédié au monitoring Redis
    - Connexion Redis active
    - Nombre de métriques stockées
    - Taille du buffer local
    - Dernière synchronisation

    Returns:
        État de santé détaillé de Redis/MetricsManager
    """
    try:
        metrics_manager = get_metrics_manager()
        
        health = metrics_manager.health_check()
        
        if not health['healthy']:
            logger.warning("⚠️ MetricsManager Redis non sain")
            raise HTTPException(
                status_code=503,
                detail="Redis MetricsManager unavailable"
            )
        
        logger.info("✓ Redis MetricsManager en bonne santé")
        
        return health

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"✗ Erreur health check Redis: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=503,
            detail=f"Erreur lors du health check Redis: {str(e)}"
        )


@router.get("/all", response_model=dict, 
            summary="Toutes les métriques disponibles (Redis)")
async def get_all_metrics():
    """
    Récupère TOUTES les métriques disponibles dans Redis.

    ✅ NOUVEAU : Export complet des métriques Redis
    - Toutes les métriques d'exécution
    - Tous les compteurs d'erreurs
    - Timestamp de chaque métrique
    - Format prêt pour export/analyse

    Returns:
        Dictionnaire complet de toutes les métriques stockées dans Redis
    """
    try:
        metrics_manager = get_metrics_manager()
        
        all_metrics = metrics_manager.get_all_metrics()
        
        logger.info(
            f"✓ Toutes les métriques exportées: "
            f"{len(all_metrics.get('execution_metrics', {}))} exec, "
            f"{len(all_metrics.get('error_metrics', {}))} errors"
        )
        
        return all_metrics

    except Exception as e:
        logger.error(f"✗ Erreur export métriques: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'export des métriques: {str(e)}"
        )
    


@router.get("/scheduled-tasks/status", response_model=dict,
            summary="État des tâches planifiées en cours")
async def get_scheduled_tasks_status():
    """
    📊 Récupère l'état de toutes les tâches planifiées en cours d'exécution.
    
    Returns:
        Liste des tâches actives avec leur progression
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        from celery.result import AsyncResult
        from tasks.celery_scoring_manager import celery_scoring_manager
        import json
        
        cache = get_cache_manager()
        
        # Récupérer toutes les planifications
        schedule_ids = cache.redis_client.smembers("scoring_cache:schedules:all")
        
        active_tasks = []
        
        for schedule_id in schedule_ids:
            if isinstance(schedule_id, bytes):
                schedule_id = schedule_id.decode('utf-8')
            
            # Charger planification
            key = f"scoring_cache:schedule:{schedule_id}"
            data_str = cache.redis_client.get(key)
            
            if not data_str:
                continue
            
            if isinstance(data_str, bytes):
                data_str = data_str.decode('utf-8')
            
            data = json.loads(data_str)
            
            # Chercher dernière exécution
            pattern = f"scoring_cache:history:{schedule_id}:*"
            cursor = 0
            history_keys = []
            
            while True:
                cursor, keys = cache.redis_client.scan(cursor, match=pattern, count=10)
                history_keys.extend(keys)
                if cursor == 0:
                    break
            
            # Prendre la plus récente
            if history_keys:
                latest_key = max(
                    history_keys,
                    key=lambda k: cache.get(
                        k.decode('utf-8') if isinstance(k, bytes) else k
                    ).get('started_at', '')
                )
                
                latest_exec = cache.get(
                    latest_key.decode('utf-8') if isinstance(latest_key, bytes) else latest_key
                )
                
                if latest_exec and latest_exec.get('status') == 'STARTED':
                    task_id = latest_exec.get('task_id')
                    
                    if task_id:
                        # Vérifier statut Celery
                        result = AsyncResult(task_id, app=celery_scoring_manager)
                        
                        task_info = {
                            'schedule_id': schedule_id,
                            'schedule_name': data.get('name'),
                            'task_id': task_id,
                            'task_type': latest_exec.get('task_type'),
                            'started_at': latest_exec.get('started_at'),
                            'status': result.status,
                            'progress': None
                        }
                        
                        # Si en cours, récupérer la progression
                        if result.status == 'PROGRESS' and result.info:
                            task_info['progress'] = result.info
                        
                        active_tasks.append(task_info)
        
        return {
            'active_tasks_count': len(active_tasks),
            'active_tasks': active_tasks,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur statut tâches: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))