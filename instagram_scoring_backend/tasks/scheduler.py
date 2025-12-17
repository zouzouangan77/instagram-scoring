"""
Tâche Celery pour exécuter les planifications automatiques.

À ajouter dans tasks/__init__.py ou créer tasks/scheduler.py
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging
from datetime import datetime, timedelta
import uuid
import json

logger = logging.getLogger(__name__)


@celery_scoring_manager.task(
    name='tasks.scheduler.check_and_run_scheduled_tasks',
    bind=True,
    queue='fast'
)
def check_and_run_scheduled_tasks(self: Task):
    """
    Vérifie toutes les planifications et lance celles dont l'heure est venue.
    
    Cette tâche est exécutée toutes les minutes par Celery Beat.
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        now = datetime.now()
        logger.info(f"🕐 Vérification des planifications: {now.strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Récupérer toutes les planifications
        schedule_ids = cache.smembers("scoring_cache:schedules:all")
        
        if not schedule_ids:
            logger.debug("Aucune planification active")
            return {"checked": 0, "executed": 0}
        
        logger.info(f"📋 {len(schedule_ids)} planification(s) à vérifier")
        executed_count = 0
        
        for schedule_id in schedule_ids:
            try:
                # Charger la planification
                key = f"scoring_cache:schedule:{schedule_id}"
                data_str = cache.redis_client.get(key)

                if not data_str:
                    logger.warning(f"⚠️ Planification {schedule_id} introuvable")
                    continue

                # ✅ Decoder et parser JSON
                if isinstance(data_str, bytes):
                    data_str = data_str.decode('utf-8')

                data = json.loads(data_str)
                
                schedule_name = data.get('name', schedule_id)
                
                # Vérifier si la planification est active
                if not data.get('enabled', True):
                    logger.debug(f"⏸️ Planification désactivée: {schedule_name}")
                    continue
                
                # Vérifier si l'heure d'exécution est arrivée
                next_run_str = data.get('next_run')
                if not next_run_str:
                    logger.warning(f"⚠️ Pas de next_run pour: {schedule_name}")
                    continue
                
                next_run = datetime.fromisoformat(next_run_str)
                
                # ✅ CORRECTION : Tolérance de 2 minutes au lieu de 1 minute exacte
                # Cela permet de rattraper si Celery Beat a 30s de retard
                time_diff = (now - next_run).total_seconds()
                
                # Exécuter si on est dans la fenêtre : [next_run - 10s, next_run + 2 minutes]
                if -10 <= time_diff <= 120:
                    
                    # ✅ Vérifier qu'on n'a pas déjà exécuté (éviter les doublons)
                    lock_key = f"schedule:lock:{schedule_id}:{next_run_str}"
                    if cache.get(lock_key):
                        logger.debug(f"🔒 Déjà exécuté: {schedule_name}")
                        continue
                    
                    # Poser un verrou de 5 minutes
                    cache.set(lock_key, "locked", ttl=300)
                    
                    logger.info(f"🚀 EXÉCUTION planification: {schedule_name} (écart: {time_diff:.0f}s)")
                    
                    # Lancer la tâche appropriée
                    task_result = execute_scheduled_task(data)
                    
                    if task_result:
                        executed_count += 1
                        
                        # Enregistrer l'exécution dans l'historique
                        save_execution_history(schedule_id, data, task_result)
                        
                        # Mettre à jour last_run et calculer next_run
                        update_schedule_after_execution(schedule_id, data)
                    else:
                        logger.error(f"❌ Échec lancement tâche: {schedule_name}")
                else:
                    # Log uniquement si on est proche (pour débug)
                    if abs(time_diff) < 300:  # Dans les 5 minutes
                        logger.debug(f"⏰ Trop tôt/tard pour {schedule_name}: {time_diff:.0f}s")
                
            except Exception as e:
                logger.error(f"❌ Erreur traitement planification {schedule_id}: {e}", exc_info=True)
                continue
        
        logger.info(f"✅ Vérification terminée: {executed_count}/{len(schedule_ids)} tâches lancées")
        return {"checked": len(schedule_ids), "executed": executed_count}
        
    except Exception as exc:
        logger.error(f"❌ Erreur vérification planifications: {str(exc)}", exc_info=True)
        raise


def execute_scheduled_task(schedule_data: dict) -> dict:
    """
    Lance la tâche planifiée selon sa configuration.
    """
    try:
        task_type = schedule_data.get('task_type')
        target_city = schedule_data.get('target_city')
        schedule_name = schedule_data.get('name', 'unnamed')
        
        logger.info(f"🎯 Lancement tâche type={task_type}, ville={target_city}")
        
        if task_type == 'batch-from-db':
            # ✅ Utiliser la nouvelle tâche avec sauvegarde
            from tasks.synthesis_scheduled import generate_batch_synthesis_from_db_and_save
            
            task = generate_batch_synthesis_from_db_and_save.delay(
                limit=schedule_data.get('limit', 500),
                offset=schedule_data.get('offset', 0),
                target_city=target_city,
                batch_size=schedule_data.get('batch_size', 50),
                schedule_name=schedule_name
            )
            
            logger.info(f"✅ Batch DB planifié lancé: {task.id}")
            return {
                'task_id': task.id,
                'task_type': 'batch-from-db'
            }
        
        elif task_type == 'batch-synthesis':
            # ✅ Utiliser la nouvelle tâche avec sauvegarde
            from tasks.synthesis_scheduled import generate_batch_synthesis_and_save
            
            user_ids = schedule_data.get('user_ids', [])
            
            if not user_ids:
                logger.warning("⚠️ Aucun user_id pour batch-synthesis")
                return None
            
            task = generate_batch_synthesis_and_save.delay(
                user_ids=user_ids,
                target_city=target_city,
                schedule_name=schedule_name
            )
            
            logger.info(f"✅ Batch manuel planifié lancé: {task.id}")
            return {
                'task_id': task.id,
                'task_type': 'batch-synthesis'
            }
        
        else:
            logger.error(f"❌ Type de tâche inconnu: {task_type}")
            return None
        
    except Exception as e:
        logger.error(f"❌ Erreur exécution tâche: {e}", exc_info=True)
        return None


def save_execution_history(schedule_id: str, schedule_data: dict, task_result: dict):
    """
    Enregistre l'exécution dans l'historique.
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        execution_id = str(uuid.uuid4())
        
        history_entry = {
            'execution_id': execution_id,
            'schedule_id': schedule_id,
            'schedule_name': schedule_data.get('name'),
            'task_id': task_result.get('task_id'),
            'status': 'STARTED',
            'started_at': datetime.now().isoformat(),
            'completed_at': None,
            'result_summary': None,
            'error': None
        }
        
        # Sauvegarder l'historique (expire après 30 jours)
        key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(key, history_entry, ttl=30 * 24 * 3600)
        
        logger.info(f"✅ Historique sauvegardé: {execution_id}")
        
    except Exception as e:
        logger.error(f"❌ Erreur sauvegarde historique: {e}")


def update_schedule_after_execution(schedule_id: str, schedule_data: dict):
    """
    Met à jour la planification après exécution.
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        now = datetime.now()
        schedule_data['last_run'] = now.isoformat()
        
        # Calculer next_run selon le type de planification
        schedule_type = schedule_data.get('schedule_type')
        
        if schedule_type == 'once':
            # Désactiver après exécution unique
            schedule_data['enabled'] = False
            schedule_data['next_run'] = None
            logger.info(f"✅ Planification unique désactivée: {schedule_data.get('name')}")
        
        else:
            # Recalculer next_run pour les planifications récurrentes
            time_parts = schedule_data.get('schedule_time', '00:00').split(':')
            hour, minute = int(time_parts[0]), int(time_parts[1])
            
            if schedule_type == 'daily':
                next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if next_run <= now:
                    next_run += timedelta(days=1)
                schedule_data['next_run'] = next_run.isoformat()
            
            elif schedule_type == 'weekly':
                schedule_days = schedule_data.get('schedule_days', [])
                next_run = None
                for i in range(1, 8):
                    check_date = now + timedelta(days=i)
                    if check_date.weekday() in schedule_days:
                        next_run = check_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
                        break
                
                if next_run:
                    schedule_data['next_run'] = next_run.isoformat()
                else:
                    logger.warning(f"⚠️ Impossible de calculer next_run weekly pour {schedule_data.get('name')}")
            
            elif schedule_type == 'monthly':
                if now.month == 12:
                    next_run = now.replace(year=now.year + 1, month=1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
                else:
                    next_run = now.replace(month=now.month + 1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
                schedule_data['next_run'] = next_run.isoformat()
        
        # Sauvegarder
        key = f"scoring_cache:schedule:{schedule_id}"
        cache.set(key, schedule_data, ttl=None)
        
        logger.info(f"✅ Planification mise à jour: next_run={schedule_data.get('next_run')}")
        
    except Exception as e:
        logger.error(f"❌ Erreur mise à jour planification: {e}", exc_info=True)