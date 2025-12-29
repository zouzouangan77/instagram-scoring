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
    Calcule la prochaine exécution selon le type de planification.
    """
    try:
        now = datetime.now(timezone.utc)
        
        # Parser l'heure (HH:MM)
        time_parts = config.schedule_time.split(':')
        hour, minute = int(time_parts[0]), int(time_parts[1])
        
        # Type 'once' : Date spécifique
        if config.schedule_type == 'once':
            if not config.schedule_date:
                logger.error("❌ schedule_date requis pour type 'once'")
                return None
            
            # Combiner date + heure en UTC
            next_run = datetime.fromisoformat(f"{config.schedule_date}T{config.schedule_time}:00")
            next_run = next_run.replace(tzinfo=timezone.utc)
            
            if next_run <= now:
                logger.warning(f"⚠️ Date passée: {next_run}")
                return None
            
            return next_run.isoformat()
        
        # Type 'daily' : Tous les jours à l'heure spécifiée
        elif config.schedule_type == 'daily':
            next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            
            if next_run <= now:
                next_run += timedelta(days=1)
            
            return next_run.isoformat()
        
        # Type 'weekly' : Jours spécifiques de la semaine
        elif config.schedule_type == 'weekly':
            if not config.schedule_days:
                logger.error("❌ schedule_days requis pour type 'weekly'")
                return None
            
            # Chercher le prochain jour correspondant
            for i in range(1, 8):
                check_date = now + timedelta(days=i)
                if check_date.weekday() in config.schedule_days:
                    next_run = check_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
                    return next_run.isoformat()
            
            logger.error("❌ Aucun jour valide trouvé pour weekly")
            return None
        
        # Type 'monthly' : Le 1er du mois à l'heure spécifiée
        elif config.schedule_type == 'monthly':
            if now.month == 12:
                next_run = now.replace(year=now.year + 1, month=1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
            else:
                next_run = now.replace(month=now.month + 1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
            
            return next_run.isoformat()
        
        else:
            logger.error(f"❌ Type de planification inconnu: {config.schedule_type}")
            return None
        
    except Exception as e:
        logger.error(f"❌ Erreur calcul next_run: {e}", exc_info=True)
        return None


async def save_schedule(config: ScheduleConfig) -> bool:
    """
    ✅ CORRECTION : Sauvegarde avec CacheManager (pickle)
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        # Convertir en dict
        config_dict = config.model_dump()
        
        # Sauvegarder la planification
        key = f"schedule:{config.schedule_id}"
        success = cache.set(key, config_dict)
        
        if not success:
            logger.error(f"❌ Échec sauvegarde planification: {config.name}")
            return False
        
        # Ajouter à la liste des planifications actives
        cache.sadd("schedules:all", config.schedule_id)
        
        logger.info(f"✅ Planification sauvegardée: {config.name} (next_run: {config.next_run})")
        return True
        
    except Exception as e:
        logger.error(f"❌ Erreur sauvegarde planification: {e}", exc_info=True)
        return False


async def load_schedule(schedule_id: str) -> Optional[ScheduleConfig]:
    """
    ✅ CORRECTION : Chargement avec CacheManager
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        key = f"schedule:{schedule_id}"
        data = cache.get(key)
        
        if not data:
            logger.warning(f"⚠️ Planification introuvable: {schedule_id}")
            return None
        
        # Convertir en objet ScheduleConfig
        config = ScheduleConfig(**data)
        return config
        
    except Exception as e:
        logger.error(f"❌ Erreur chargement planification {schedule_id}: {e}", exc_info=True)
        return None


async def load_all_schedules() -> List[ScheduleConfig]:
    """
    ✅ CORRECTION : Chargement de toutes les planifications
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        # Récupérer tous les IDs
        schedule_ids = cache.smembers("schedules:all")
        
        if not schedule_ids:
            logger.info("📋 Aucune planification trouvée")
            return []
        
        schedules = []
        
        for schedule_id in schedule_ids:
            config = await load_schedule(schedule_id)
            if config:
                schedules.append(config)
        
        logger.info(f"✅ {len(schedules)} planifications chargées")
        return schedules
        
    except Exception as e:
        logger.error(f"❌ Erreur chargement planifications: {e}", exc_info=True)
        return []


async def delete_schedule_data(schedule_id: str) -> bool:
    """
    ✅ CORRECTION : Suppression avec CacheManager
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        # Supprimer la planification
        key = f"schedule:{schedule_id}"
        cache.delete(key)
        
        # Retirer de la liste active
        cache.srem("schedules:all", schedule_id)
        
        # Supprimer l'historique (optionnel)
        history_keys = cache.keys(f"history:{schedule_id}:*")
        for history_key in history_keys:
            cache.delete(history_key)
        
        logger.info(f"✅ Planification supprimée: {schedule_id}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Erreur suppression planification: {e}", exc_info=True)
        return False