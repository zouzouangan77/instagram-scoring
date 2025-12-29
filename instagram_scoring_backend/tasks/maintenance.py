"""
Tâches Celery de maintenance système.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any

logger = logging.getLogger(__name__)

# Dossier des fichiers planifiés
OUTPUT_DIR = Path("/app/scheduled_outputs")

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


@celery_scoring_manager.task(
    name='tasks.maintenance.cleanup_old_files',
    bind=True,
    queue='fast'
)
def cleanup_old_files(self: Task, days: int = 30) -> Dict[str, Any]:
    """
    🗑️ Nettoie les fichiers Excel de plus de X jours.
    
    Cette tâche est automatiquement exécutée chaque jour à 3h du matin
    par Celery Beat (configuré dans celery_scoring_manager.py).
    
    Args:
        days: Nombre de jours avant suppression (défaut: 30)
    
    Returns:
        Statistiques de nettoyage:
        - deleted_count: Nombre de fichiers supprimés
        - deleted_files: Liste des noms de fichiers supprimés
        - size_freed_mb: Espace disque libéré en MB
        - cutoff_date: Date limite utilisée
    
    Example:
        # Appel manuel pour supprimer fichiers > 7 jours
        result = cleanup_old_files.delay(days=7)
    """
    try:
        # Créer le dossier s'il n'existe pas
        OUTPUT_DIR.mkdir(exist_ok=True)
        
        # Date limite
        cutoff_date = datetime.now() - timedelta(days=days)
        
        deleted_files = []
        total_size_freed = 0
        total_files_checked = 0
        
        logger.info(f"🗑️ Démarrage nettoyage - Suppression fichiers avant {cutoff_date.strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Parcourir tous les fichiers Excel
        for file_path in OUTPUT_DIR.glob("*.xlsx"):
            total_files_checked += 1
            
            # Date de modification du fichier
            file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
            
            # Vérifier si le fichier est trop ancien
            if file_mtime < cutoff_date:
                file_size = file_path.stat().st_size
                file_name = str(file_path.name)
                
                # Supprimer le fichier
                file_path.unlink()
                
                deleted_files.append(file_name)
                total_size_freed += file_size
                
                logger.info(
                    f"🗑️ Supprimé: {file_name} "
                    f"(Date: {file_mtime.strftime('%Y-%m-%d')}, "
                    f"Taille: {file_size / 1024 / 1024:.2f} MB)"
                )
        
        # Résumé
        size_freed_mb = round(total_size_freed / 1024 / 1024, 2)
        
        if deleted_files:
            logger.info(
                f"✅ Nettoyage terminé: "
                f"{len(deleted_files)}/{total_files_checked} fichiers supprimés, "
                f"{size_freed_mb} MB libérés"
            )
        else:
            logger.info(f"ℹ️ Aucun fichier à supprimer ({total_files_checked} fichiers vérifiés)")
        
        return {
            'status': 'SUCCESS',
            'deleted_count': len(deleted_files),
            'deleted_files': deleted_files,
            'size_freed_mb': size_freed_mb,
            'total_files_checked': total_files_checked,
            'cutoff_date': cutoff_date.isoformat(),
            'days_threshold': days
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur nettoyage fichiers: {e}", exc_info=True)
        return {
            'status': 'ERROR',
            'error': str(e),
            'deleted_count': 0,
            'size_freed_mb': 0
        }
    

@celery_scoring_manager.task(
    name='tasks.maintenance.report_storage_usage',
    bind=True,
    queue='fast'
)
def report_storage_usage(self: Task) -> Dict[str, Any]:
    """📊 Génère un rapport d'utilisation du stockage."""
    try:
        from pathlib import Path
        from datetime import datetime
        
        OUTPUT_DIR = Path("/app/scheduled_outputs")
        OUTPUT_DIR.mkdir(exist_ok=True)
        
        files = list(OUTPUT_DIR.glob("*.xlsx"))
        total_size = sum(f.stat().st_size for f in files)
        
        # Analyser par âge
        now = datetime.now()
        age_buckets = {
            '< 7 jours': 0,
            '7-30 jours': 0,
            '30-90 jours': 0,
            '> 90 jours': 0
        }
        
        for f in files:
            mtime = datetime.fromtimestamp(f.stat().st_mtime)
            age_days = (now - mtime).days
            
            if age_days < 7:
                age_buckets['< 7 jours'] += 1
            elif age_days < 30:
                age_buckets['7-30 jours'] += 1
            elif age_days < 90:
                age_buckets['30-90 jours'] += 1
            else:
                age_buckets['> 90 jours'] += 1
        
        report = {
            'total_files': len(files),
            'total_size_mb': round(total_size / 1024 / 1024, 2),
            'age_distribution': age_buckets,
            'timestamp': now.isoformat()
        }
        
        logger.info(f"📊 Rapport stockage: {report}")
        return report
        
    except Exception as e:
        logger.error(f"❌ Erreur rapport: {e}", exc_info=True)
        return {'status': 'ERROR', 'error': str(e)}
