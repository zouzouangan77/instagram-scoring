"""
Configuration principale de Celery pour le système de scoring Instagram.
"""
from celery import Celery
from celery.schedules import crontab
import os
import logging

logger = logging.getLogger(__name__)

# Construire les URLs Redis avec authentification
def get_redis_url(db: int) -> str:
    """Construit l'URL Redis avec mot de passe depuis les variables d'environnement."""
    redis_password = os.getenv('REDIS_PASSWORD', '')
    redis_host = os.getenv('REDIS_HOST', 'redis')
    redis_port = os.getenv('REDIS_PORT', '6379')

    if redis_password:
        return f'redis://:{redis_password}@{redis_host}:{redis_port}/{db}'
    else:
        return f'redis://{redis_host}:{redis_port}/{db}'

# Initialiser Celery avec authentification Redis
celery_scoring_manager = Celery(
    'instagram_scoring',
    broker=get_redis_url(1),
    backend=get_redis_url(2)
)

# Configuration Celery
celery_scoring_manager.conf.update(
    # Sérialisation - utiliser pickle pour préserver les types de données complexes
    # JSON peut perdre des informations (numpy types, dates, etc.)
    task_serializer='pickle',
    accept_content=['pickle', 'json'],  # Accepter aussi JSON pour compatibilité
    result_serializer='pickle',
    
    # Timezone
    timezone='Europe/Paris',
    enable_utc=True,
    
    # Performance
    task_track_started=True,
    task_time_limit=3600,  # 1 heure max
    task_soft_time_limit=3300,  # 55 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    
    # Résultats
    result_expires=86400,  # 24h
    result_backend_transport_options={
        'master_name': 'mymaster',
        'visibility_timeout': 3600,
    },
)

# Routes des tâches vers les queues
celery_scoring_manager.conf.task_routes = {
    'tasks.scoring.*': {'queue': 'scoring'},
    'tasks.batch.*': {'queue': 'scoring'},
    'tasks.synthesis.*': {'queue': 'fast'},
    'tasks.cache.*': {'queue': 'fast'},
    'tasks.maintenance.*': {'queue': 'fast'},
}

# Planification des tâches périodiques
celery_scoring_manager.conf.beat_schedule = {
    # Nettoyage du cache toutes les 6 heures
    'cleanup-cache': {
        'task': 'tasks.maintenance.cleanup_old_cache',
        'schedule': crontab(minute=0, hour='*/6'),
    },
    
    # Monitoring système toutes les 5 minutes
    'system-health': {
        'task': 'tasks.maintenance.check_system_health',
        'schedule': 300.0,
    },
    
    # Statistiques quotidiennes à 9h
    'daily-stats': {
        'task': 'tasks.maintenance.generate_daily_stats',
        'schedule': crontab(hour=9, minute=0),
    },
    #Vérification planifications toutes les 60s
    'check-scheduled-tasks': {
        'task': 'tasks.scheduler.check_and_run_scheduled_tasks',
        'schedule': 60.0,  # Toutes les 60 secondes
    },
    # Nettoyage fichiers quotidien à 3h
    'cleanup-scheduled-files': {
        'task': 'tasks.maintenance.cleanup_old_files',
        'schedule': crontab(hour=3, minute=0),
        'kwargs': {'days': 30}
    },
    'report-storage-daily': {
    'task': 'tasks.maintenance.report_storage_usage',
    'schedule': crontab(hour=8, minute=0),  # Tous les jours à 8h
    },
    # Nettoyage agressif tous les jours à 3h (fichiers > 7 jours)
    'cleanup-weekly-files': {
        'task': 'tasks.maintenance.cleanup_old_files',
        'schedule': crontab(hour=3, minute=0),
        'kwargs': {'days': 7}
    },
    
    # Nettoyage standard tous les lundis à 4h (fichiers > 30 jours)
    'cleanup-monthly-files': {
        'task': 'tasks.maintenance.cleanup_old_files',
        'schedule': crontab(day_of_week=1, hour=4, minute=0),
        'kwargs': {'days': 30}
    },
    
    # Archivage trimestriel le 1er de chaque trimestre (fichiers > 90 jours)
    'cleanup-quarterly-files': {
        'task': 'tasks.maintenance.cleanup_old_files',
        'schedule': crontab(day_of_month=1, month_of_year='1,4,7,10', hour=5, minute=0),
        'kwargs': {'days': 90}
    },
}

# Auto-découverte des tâches
celery_scoring_manager.autodiscover_tasks(['tasks'])

logger.info("✅ Celery configuré")

