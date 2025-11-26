"""
Tâches Celery pour la gestion du cache.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging

logger = logging.getLogger(__name__)


@celery_scoring_manager.task(
    name='tasks.cache.warm_cache_for_users',
    bind=True,
    queue='fast'
)
def warm_cache_for_users(self: Task, user_ids: list):
    """
    Préchauffe le cache pour une liste d'utilisateurs.
    """
    try:
        from tasks.scoring import calculate_user_score
        
        results = []
        for user_id in user_ids:
            try:
                result = calculate_user_score.delay(user_id)
                results.append({'user_id': user_id, 'task_id': result.id})
            except Exception as e:
                logger.warning(f"⚠️ Échec warmup {user_id}: {e}")
        
        logger.info(f"🔥 Cache warmup lancé: {len(results)} tâches")
        return results
        
    except Exception as exc:
        logger.error(f"❌ Erreur warmup: {str(exc)}")
        raise