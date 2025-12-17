"""
Tâches Celery pour les synthèses planifiées (avec sauvegarde automatique).
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from io import BytesIO

logger = logging.getLogger(__name__)

# Dossier de sortie pour les planifications
OUTPUT_DIR = Path("/app/scheduled_outputs")
OUTPUT_DIR.mkdir(exist_ok=True)


@celery_scoring_manager.task(
    name='tasks.synthesis_scheduled.generate_batch_synthesis_and_save',
    bind=True,
    queue='scoring'
)
def generate_batch_synthesis_and_save(
    self: Task,
    user_ids: List[str],
    target_city: str,
    schedule_name: str = "batch_synthesis"
) -> Dict[str, Any]:
    """
    Génère un batch de synthèses ET sauvegarde automatiquement le fichier.
    """
    try:
        logger.info(f"🚀 Génération planifiée: {schedule_name} ({len(user_ids)} users)")
        
        # 1️⃣ Appeler la tâche de synthèse classique
        from tasks.synthesis import generate_batch_synthesis
        result = generate_batch_synthesis(user_ids, target_city)
        
        # 2️⃣ Générer le nom du fichier avec timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = schedule_name.replace(" ", "_").lower()
        filename = f"{safe_name}_{target_city}_{timestamp}.xlsx"
        output_path = OUTPUT_DIR / filename
        
        # 3️⃣ Sauvegarder le fichier
        with open(output_path, 'wb') as f:
            f.write(result)
        
        logger.info(f"✅ Fichier sauvegardé: {output_path}")
        
        return {
            'status': 'SUCCESS',
            'output_file': str(output_path),
            'filename': filename,
            'total_users': len(user_ids),
            'timestamp': timestamp
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur génération/sauvegarde: {e}", exc_info=True)
        raise


@celery_scoring_manager.task(
    name='tasks.synthesis_scheduled.generate_batch_synthesis_from_db_and_save',
    bind=True,
    queue='scoring'
)
def generate_batch_synthesis_from_db_and_save(
    self: Task,
    limit: int,
    offset: int,
    target_city: str,
    batch_size: int = 50,
    schedule_name: str = "batch_from_db"
) -> Dict[str, Any]:
    """
    Génère un batch depuis la DB ET sauvegarde automatiquement le fichier.
    """
    try:
        logger.info(f"🚀 Génération planifiée DB: {schedule_name} (limit={limit})")
        
        # 1️⃣ Appeler la tâche de synthèse depuis DB
        from tasks.synthesis import generate_batch_synthesis_from_db
        result = generate_batch_synthesis_from_db(
            limit=limit,
            offset=offset,
            target_city=target_city,
            batch_size=batch_size
        )
        
        # 2️⃣ Générer le nom du fichier
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = schedule_name.replace(" ", "_").lower()
        filename = f"{safe_name}_{target_city}_{timestamp}.xlsx"
        output_path = OUTPUT_DIR / filename
        
        # 3️⃣ Sauvegarder
        with open(output_path, 'wb') as f:
            f.write(result)
        
        logger.info(f"✅ Fichier sauvegardé: {output_path}")
        
        return {
            'status': 'SUCCESS',
            'output_file': str(output_path),
            'filename': filename,
            'limit': limit,
            'offset': offset,
            'timestamp': timestamp
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur génération/sauvegarde DB: {e}", exc_info=True)
        raise