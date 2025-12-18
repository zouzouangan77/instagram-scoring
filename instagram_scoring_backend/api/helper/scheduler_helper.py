"""
Helpers pour la gestion des planifications de tâches.
ici le fichier  scheduler_helper.py
"""
from datetime import datetime, timedelta, timezone
from typing import List, Optional
import logging
import json
from ..models.scheduler_model import ScheduleConfig

logger = logging.getLogger(__name__)


def calculate_next_run(config: ScheduleConfig) -> Optional[str]:
    """
    Calcule la prochaine date d'exécution EN UTC.
    
    CRITIQUE : Toujours utiliser UTC pour éviter les problèmes de timezone.
    """
    try:
        # ✅ TOUJOURS utiliser UTC
        now = datetime.now(timezone.utc)
        
        time_parts = config.schedule_time.split(':')
        hour, minute = int(time_parts[0]), int(time_parts[1])
        
        if config.schedule_type == 'once':
            if not config.schedule_date:
                return None
            
            # Parser la date et ajouter l'heure
            target_date = datetime.fromisoformat(config.schedule_date)
            
            # ✅ Créer en UTC
            next_run = target_date.replace(
                hour=hour, 
                minute=minute, 
                second=0, 
                microsecond=0,
                tzinfo=timezone.utc
            )
            
            if next_run <= now:
                return None
            
            return next_run.isoformat()
        
        elif config.schedule_type == 'daily':
            # ✅ Créer en UTC
            next_run = now.replace(
                hour=hour, 
                minute=minute, 
                second=0, 
                microsecond=0
            )
            
            if next_run <= now:
                next_run += timedelta(days=1)
            
            return next_run.isoformat()
        
        elif config.schedule_type == 'weekly':
            if not config.schedule_days:
                return None
            
            # Chercher le prochain jour dans les 8 prochains jours
            for i in range(8):
                check_date = now + timedelta(days=i)
                check_weekday = check_date.weekday()
                
                if check_weekday in config.schedule_days:
                    # ✅ Créer en UTC
                    next_run = check_date.replace(
                        hour=hour, 
                        minute=minute, 
                        second=0, 
                        microsecond=0
                    )
                    
                    if next_run > now:
                        return next_run.isoformat()
            
            return None
        
        elif config.schedule_type == 'monthly':
            # ✅ Créer en UTC
            if now.month == 12:
                next_run = now.replace(
                    year=now.year + 1, 
                    month=1, 
                    day=1, 
                    hour=hour, 
                    minute=minute, 
                    second=0, 
                    microsecond=0
                )
            else:
                next_run = now.replace(
                    month=now.month + 1, 
                    day=1, 
                    hour=hour, 
                    minute=minute, 
                    second=0, 
                    microsecond=0
                )
            
            return next_run.isoformat()
        
        return None
        
    except Exception as e:
        logger.error(f"❌ Erreur calcul next_run: {e}", exc_info=True)
        return None


async def save_schedule(config: ScheduleConfig) -> bool:
    """Sauvegarde une planification dans Redis EN JSON."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        # Convertir en dict puis JSON
        schedule_dict = config.dict()
        schedule_json = json.dumps(schedule_dict)
        
        # Sauvegarder la planification
        key = f"scoring_cache:schedule:{config.schedule_id}"
        cache.redis_client.set(key, schedule_json)
        
        # Ajouter à l'index global
        cache.redis_client.sadd("scoring_cache:schedules:all", config.schedule_id)
        
        logger.info(f"✅ Planification sauvegardée: {config.name} (next_run: {config.next_run})")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Erreur sauvegarde: {e}", exc_info=True)
        return False


async def load_schedule(schedule_id: str) -> Optional[ScheduleConfig]:
    """Charge une planification depuis Redis EN JSON."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        key = f"scoring_cache:schedule:{schedule_id}"
        data_str = cache.redis_client.get(key)
        
        if not data_str:
            logger.warning(f"⚠️ Planification {schedule_id} introuvable")
            return None
        
        # Decoder si bytes
        if isinstance(data_str, bytes):
            data_str = data_str.decode('utf-8')
        
        # Parser JSON
        data = json.loads(data_str)
        
        return ScheduleConfig(**data)
        
    except Exception as e:
        logger.error(f"❌ Erreur chargement {schedule_id}: {e}", exc_info=True)
        return None


async def load_all_schedules() -> List[ScheduleConfig]:
    """Charge toutes les planifications."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        schedule_ids = cache.redis_client.smembers("scoring_cache:schedules:all")
        
        if not schedule_ids:
            logger.warning("⚠️ Aucun ID dans l'index Redis")
            return []
        
        schedules = []
        
        for schedule_id in schedule_ids:
            if isinstance(schedule_id, bytes):
                schedule_id = schedule_id.decode('utf-8')
            
            schedule = await load_schedule(schedule_id)
            if schedule:
                schedules.append(schedule)
        
        logger.info(f"✅ {len(schedules)} planifications chargées")
        return schedules
        
    except Exception as e:
        logger.error(f"❌ Erreur chargement all: {e}", exc_info=True)
        return []


async def delete_schedule_data(schedule_id: str) -> bool:
    """Supprime une planification de Redis."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        key = f"scoring_cache:schedule:{schedule_id}"
        cache.redis_client.delete(key)
        cache.redis_client.srem("scoring_cache:schedules:all", schedule_id)
        
        logger.info(f"✅ Planification supprimée: {schedule_id}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Erreur suppression: {e}", exc_info=True)
        return False