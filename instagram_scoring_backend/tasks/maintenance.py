"""
Tâches Celery de maintenance système.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging

logger = logging.getLogger(__name__)


@celery_scoring_manager.task(
    name='tasks.maintenance.cleanup_old_cache',
    bind=True,
    queue='fast'
)
def cleanup_old_cache(self: Task):
    """Nettoie les entrées de cache expirées."""
    try:
        from src.utils.cache_manager import get_cache_manager

        cache_manager = get_cache_manager()
        
        # Redis gère automatiquement le TTL
        stats = cache_manager.get_stats()
        
        logger.info(f"🧹 Nettoyage cache: {stats}")
        return stats
        
    except Exception as exc:
        logger.error(f"❌ Erreur nettoyage: {str(exc)}")
        raise


@celery_scoring_manager.task(
    name='tasks.maintenance.check_system_health',
    bind=True,
    queue='fast'
)
def check_system_health(self: Task):
    """Vérifie la santé du système."""
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.utils.cache_manager import get_cache_manager

        cache_manager = get_cache_manager()
        
        health = {
            'pipeline': scoring_pipeline.health_check(),
            'cache': cache_manager.health_check()
        }
        
        logger.info(f"💚 Health check: {health['pipeline']['status']}")
        return health
        
    except Exception as exc:
        logger.error(f"❌ Erreur health check: {str(exc)}")
        raise


@celery_scoring_manager.task(
    name='tasks.maintenance.generate_daily_stats',
    bind=True,
    queue='fast'
)
def generate_daily_stats(self: Task):
    """Génère les statistiques quotidiennes."""
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        
        metrics = scoring_pipeline.get_performance_metrics()
        
        logger.info(f"📊 Stats quotidiennes générées")
        return metrics
        
    except Exception as exc:
        logger.error(f"❌ Erreur stats: {str(exc)}")
        raise

