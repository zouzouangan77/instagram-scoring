"""
Orchestrateur de planifications - VERSION CORRIGÉE
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging
from datetime import datetime, timedelta, timezone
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
    Exécuté toutes les 60 secondes par Celery Beat.
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        now = datetime.now(timezone.utc)
        logger.info(f"🕐 Vérification planifications: {now.isoformat()}")
        
        schedule_ids = cache.redis_client.smembers("scoring_cache:schedules:all")
        
        if not schedule_ids:
            logger.debug("⚠️ Aucune planification active")
            return {"checked": 0, "executed": 0}
        
        logger.info(f"📋 {len(schedule_ids)} planification(s) à vérifier")
        executed_count = 0
        
        for schedule_id in schedule_ids:
            try:
                if isinstance(schedule_id, bytes):
                    schedule_id = schedule_id.decode('utf-8')
                
                # Charger la planification
                key = f"scoring_cache:schedule:{schedule_id}"
                data_str = cache.redis_client.get(key)

                if not data_str:
                    logger.warning(f"⚠️ {schedule_id} introuvable")
                    continue

                if isinstance(data_str, bytes):
                    data_str = data_str.decode('utf-8')

                data = json.loads(data_str)
                schedule_name = data.get('name', schedule_id)
                
                # Vérifier si actif
                if not data.get('enabled', True):
                    logger.debug(f"⏸️ Désactivé: {schedule_name}")
                    continue
                
                # Vérifier next_run
                next_run_str = data.get('next_run')
                if not next_run_str:
                    logger.warning(f"⚠️ Pas de next_run: {schedule_name}")
                    continue
                
                # Parser en UTC
                next_run = datetime.fromisoformat(next_run_str)
                if next_run.tzinfo is None:
                    next_run = next_run.replace(tzinfo=timezone.utc)
                
                # Calculer l'écart
                time_diff = (now - next_run).total_seconds()
                
                # Fenêtre d'exécution : [-10s, +120s]
                if -10 <= time_diff <= 120:
                    
                    # Verrou anti-duplication
                    lock_key = f"schedule:lock:{schedule_id}:{next_run_str}"
                    if cache.get(lock_key):
                        logger.debug(f"🔒 Déjà exécuté: {schedule_name}")
                        continue
                    
                    # Poser verrou 5 minutes
                    cache.set(lock_key, "locked", ttl=300)
                    
                    logger.info(f"🚀 EXÉCUTION: {schedule_name} (écart: {time_diff:.0f}s)")
                    
                    # ✅ CORRECTION : Créer execution_id AVANT de lancer la tâche
                    execution_id = str(uuid.uuid4())
                    
                    # ✅ Sauvegarder historique initial
                    save_execution_history(schedule_id, data, execution_id, cache)
                    
                    # ✅ Lancer la tâche EN PASSANT execution_id
                    task_result = execute_scheduled_task(data, execution_id)
                    
                    if task_result:
                        executed_count += 1
                        update_schedule_after_execution(schedule_id, data, cache)
                    else:
                        logger.error(f"❌ Échec: {schedule_name}")
                        # Marquer l'historique comme échoué
                        update_execution_history_failure(schedule_id, execution_id, "Échec lancement tâche", cache)
                
            except Exception as e:
                logger.error(f"❌ Erreur {schedule_id}: {e}", exc_info=True)
                continue
        
        logger.info(f"✅ Terminé: {executed_count}/{len(schedule_ids)} exécutées")
        return {"checked": len(schedule_ids), "executed": executed_count}
        
    except Exception as exc:
        logger.error(f"❌ Erreur globale scheduler: {str(exc)}", exc_info=True)
        raise


def execute_scheduled_task(schedule_data: dict, execution_id: str) -> dict:
    """
    Lance la tâche planifiée selon son type.
    
    ✅ CORRECTION : Passe execution_id à la tâche Celery
    
    Types supportés:
    - massive-batch: Traitement par vagues pour millions d'utilisateurs
    - batch-from-db: Batch standard depuis DB
    - batch-synthesis: Batch avec IDs fournis
    """
    try:
        task_type = schedule_data.get('task_type')
        target_city = schedule_data.get('target_city')
        schedule_name = schedule_data.get('name', 'unnamed')
        schedule_id = schedule_data.get('schedule_id')
        
        logger.info(f"🎯 Lancement: type={task_type}, ville={target_city}, exec_id={execution_id}")
        
        # 🌊 NOUVEAU - Traitement massif par vagues
        if task_type == 'massive-batch':
            from tasks.synthesis_scheduled import generate_massive_batch_with_progress
            
            task = generate_massive_batch_with_progress.delay(
                target_city=target_city,
                schedule_id=schedule_id,
                execution_id=execution_id,  # ✅ PASSER execution_id
                schedule_name=schedule_name,
                max_users=schedule_data.get('max_users'),
                wave_size=schedule_data.get('wave_size', 1000)
            )
            
            logger.info(f"✅ Massive batch lancé: task_id={task.id}, exec_id={execution_id}")
            return {'task_id': task.id, 'execution_id': execution_id, 'task_type': 'massive-batch'}
        
        # Batch standard depuis DB
        elif task_type == 'batch-from-db':
            from tasks.synthesis_scheduled import generate_batch_synthesis_from_db_and_save
            
            task = generate_batch_synthesis_from_db_and_save.delay(
                limit=schedule_data.get('limit', 500),
                offset=schedule_data.get('offset', 0),
                target_city=target_city,
                schedule_id=schedule_id,
                execution_id=execution_id,  # ✅ PASSER execution_id
                batch_size=schedule_data.get('batch_size', 50),
                schedule_name=schedule_name
            )
            
            logger.info(f"✅ Batch DB lancé: task_id={task.id}, exec_id={execution_id}")
            return {'task_id': task.id, 'execution_id': execution_id, 'task_type': 'batch-from-db'}
        
        # Batch avec IDs manuels
        elif task_type == 'batch-synthesis':
            from tasks.synthesis_scheduled import generate_batch_synthesis_and_save
            
            user_ids = schedule_data.get('user_ids', [])
            
            if not user_ids:
                logger.warning("⚠️ Aucun user_id")
                return None
            
            task = generate_batch_synthesis_and_save.delay(
                user_ids=user_ids,
                target_city=target_city,
                schedule_id=schedule_id,
                execution_id=execution_id,  # ✅ PASSER execution_id
                schedule_name=schedule_name
            )
            
            logger.info(f"✅ Batch manuel lancé: task_id={task.id}, exec_id={execution_id}")
            return {'task_id': task.id, 'execution_id': execution_id, 'task_type': 'batch-synthesis'}
        
        else:
            logger.error(f"❌ Type inconnu: {task_type}")
            return None
        
    except Exception as e:
        logger.error(f"❌ Erreur exécution: {e}", exc_info=True)
        return None


def save_execution_history(schedule_id: str, schedule_data: dict, execution_id: str, cache):
    """
    ✅ CORRECTION : Signature modifiée pour recevoir execution_id
    
    Enregistre l'exécution dans l'historique (TTL 30 jours).
    """
    try:
        history_entry = {
            'execution_id': execution_id,
            'schedule_id': schedule_id,
            'schedule_name': schedule_data.get('name'),
            'task_id': None,  # Sera rempli par la tâche Celery
            'task_type': schedule_data.get('task_type'),
            'status': 'STARTED',
            'started_at': datetime.now(timezone.utc).isoformat(),
            'completed_at': None,
            'result_summary': None,
            'error': None
        }
        
        key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(key, history_entry, ttl=30 * 24 * 3600)
        
        logger.info(f"✅ Historique initial sauvegardé: {key}")
        
    except Exception as e:
        logger.error(f"❌ Erreur historique: {e}")


def update_execution_history_failure(schedule_id: str, execution_id: str, error_msg: str, cache):
    """
    ✅ NOUVEAU : Met à jour l'historique en cas d'échec au lancement
    """
    try:
        key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        existing = cache.get(key)
        
        if existing:
            existing['status'] = 'FAILED'
            existing['completed_at'] = datetime.now(timezone.utc).isoformat()
            existing['error'] = error_msg
            
            cache.set(key, existing, ttl=30 * 24 * 3600)
            logger.info(f"✅ Historique échec mis à jour: {key}")
        
    except Exception as e:
        logger.error(f"❌ Erreur MAJ historique échec: {e}")


def update_schedule_after_execution(schedule_id: str, schedule_data: dict, cache):
    """
    Met à jour next_run après exécution.
    
    Pour 'once': désactive la planification
    Pour les autres: calcule le prochain run
    """
    try:
        now = datetime.now(timezone.utc)
        schedule_data['last_run'] = now.isoformat()
        
        schedule_type = schedule_data.get('schedule_type')
        
        if schedule_type == 'once':
            schedule_data['enabled'] = False
            schedule_data['next_run'] = None
            logger.info(f"✅ Planification unique désactivée: {schedule_data.get('name')}")
        
        else:
            # Recalculer next_run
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
            
            elif schedule_type == 'monthly':
                if now.month == 12:
                    next_run = now.replace(year=now.year + 1, month=1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
                else:
                    next_run = now.replace(month=now.month + 1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
                schedule_data['next_run'] = next_run.isoformat()
        
        # Sauvegarder
        key = f"scoring_cache:schedule:{schedule_id}"
        cache.redis_client.set(key, json.dumps(schedule_data))
        
        logger.info(f"✅ Mise à jour: next_run={schedule_data.get('next_run')}")
        
    except Exception as e:
        logger.error(f"❌ Erreur mise à jour: {e}", exc_info=True)