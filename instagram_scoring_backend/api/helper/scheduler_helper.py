from datetime import datetime, timedelta
from typing import List, Optional
import logging
from ..models.scheduler_model import ScheduleConfig
logger = logging.getLogger(__name__)

def calculate_next_run(config: ScheduleConfig) -> Optional[str]:
    """Calcule la prochaine date d'exécution."""
    try:
        now = datetime.now()
        time_parts = config.schedule_time.split(':')
        hour, minute = int(time_parts[0]), int(time_parts[1])
        
        if config.schedule_type == 'once':
            if not config.schedule_date:
                return None
            target_date = datetime.fromisoformat(config.schedule_date)
            next_run = target_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if next_run <= now:
                return None  # Date passée
            return next_run.isoformat()
        
        elif config.schedule_type == 'daily':
            next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if next_run <= now:
                next_run += timedelta(days=1)
            return next_run.isoformat()
        
        elif config.schedule_type == 'weekly':
            if not config.schedule_days:
                return None
            
            current_weekday = now.weekday()
            next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            
            # Trouver le prochain jour valide
            for i in range(8):  # Max 7 jours + aujourd'hui
                check_date = now + timedelta(days=i)
                check_weekday = check_date.weekday()
                if check_weekday in config.schedule_days:
                    next_run = check_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
                    if next_run > now:
                        return next_run.isoformat()
            
            return None
        
        elif config.schedule_type == 'monthly':
            # Premier jour du mois suivant
            if now.month == 12:
                next_run = now.replace(year=now.year + 1, month=1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
            else:
                next_run = now.replace(month=now.month + 1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
            return next_run.isoformat()
        
        return None
        
    except Exception as e:
        logger.error(f"❌ Erreur calcul next_run: {e}")
        return None


async def save_schedule(config: ScheduleConfig) -> bool:
    """Sauvegarde une planification dans Redis."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        key = f"schedule:{config.schedule_id}"
        cache.set(key, config.dict(), ttl=None)  # Pas d'expiration
        
        # Index global
        cache.sadd("schedules:all", config.schedule_id)
        
        logger.info(f"✅ Planification sauvegardée: {config.name}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Erreur sauvegarde: {e}")
        return False


async def load_schedule(schedule_id: str) -> Optional[ScheduleConfig]:
    """Charge une planification depuis Redis."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        key = f"schedule:{schedule_id}"
        data = cache.get(key)
        
        if data:
            return ScheduleConfig(**data)
        return None
        
    except Exception as e:
        logger.error(f"❌ Erreur chargement: {e}")
        return None


async def load_all_schedules() -> List[ScheduleConfig]:
    """Charge toutes les planifications."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        schedule_ids = cache.smembers("schedules:all")
        schedules = []
        
        for schedule_id in schedule_ids:
            schedule = await load_schedule(schedule_id)
            if schedule:
                schedules.append(schedule)
        
        return schedules
        
    except Exception as e:
        logger.error(f"❌ Erreur chargement all: {e}")
        return []


async def delete_schedule_data(schedule_id: str) -> bool:
    """Supprime une planification de Redis."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        key = f"schedule:{schedule_id}"
        cache.delete(key)
        cache.srem("schedules:all", schedule_id)
        
        logger.info(f"✅ Planification supprimée: {schedule_id}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Erreur suppression: {e}")
        return False
