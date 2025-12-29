"""
Tâches planifiées avec traitement massif et progress tracking
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Any
import pandas as pd
from io import BytesIO

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path("/app/scheduled_outputs")
OUTPUT_DIR.mkdir(exist_ok=True)

# Configuration traitement massif
WAVE_SIZE = 1000
PARALLEL_TASKS = 50
TASK_TIMEOUT = 3600


def generate_excel_bytes(syntheses: List[Dict[str, Any]], target_city: str) -> bytes:
    """Génère Excel depuis synthèses."""
    from src.utils.synthesis import sanitize_for_dataframe
    
    summary_rows = []
    for synthesis in syntheses:
        recommendation = synthesis.get('recommendation', {})
        location_info = synthesis.get('location', {})
        receptivity_info = synthesis.get('receptivity', {})
        student_info = synthesis.get('student', {})
        influence_info = synthesis.get('influence', {})
        
        computed_at_str = synthesis.get('computed_at')
        if computed_at_str:
            try:
                date_analyse = datetime.fromisoformat(computed_at_str)
            except:
                date_analyse = None
        else:
            date_analyse = None
        
        row = {
            'user_id': synthesis.get('user_id'),
            'username': synthesis.get('username'),
            'account_private': synthesis.get('account_private', False),
            'profile_type': influence_info.get('level'),
            'receptivity_level': receptivity_info.get('level'),
            'receptivity_score': round(receptivity_info.get('score', 0) * 100, 1),
            'status_etudiant': student_info.get('level'),
            'student_score': round(student_info.get('score', 0) * 100, 1),
            f'position_{target_city}': location_info.get('level'),
            'channels': ', '.join(recommendation.get('channels', [])),
            'date_analyse': date_analyse
        }
        summary_rows.append(row)
    
    sanitized_data = [sanitize_for_dataframe(row) for row in summary_rows]
    df = pd.DataFrame(sanitized_data)
    
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Synthèses', index=False)
        worksheet = writer.sheets['Synthèses']
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width
    
    output.seek(0)
    return output.read()


def append_to_excel(output_path: Path, new_syntheses: List[Dict[str, Any]], target_city: str):
    """Ajoute des synthèses à un Excel existant (sauvegarde incrémentale)."""
    from src.utils.synthesis import sanitize_for_dataframe
    
    new_rows = []
    for synthesis in new_syntheses:
        recommendation = synthesis.get('recommendation', {})
        location_info = synthesis.get('location', {})
        receptivity_info = synthesis.get('receptivity', {})
        student_info = synthesis.get('student', {})
        influence_info = synthesis.get('influence', {})
        
        computed_at_str = synthesis.get('computed_at')
        if computed_at_str:
            try:
                date_analyse = datetime.fromisoformat(computed_at_str)
            except:
                date_analyse = None
        else:
            date_analyse = None
        
        row = {
            'user_id': synthesis.get('user_id'),
            'username': synthesis.get('username'),
            'account_private': synthesis.get('account_private', False),
            'profile_type': influence_info.get('level'),
            'receptivity_level': receptivity_info.get('level'),
            'receptivity_score': round(receptivity_info.get('score', 0) * 100, 1),
            'status_etudiant': student_info.get('level'),
            'student_score': round(student_info.get('score', 0) * 100, 1),
            f'position_{target_city}': location_info.get('level'),
            'channels': ', '.join(recommendation.get('channels', [])),
            'date_analyse': date_analyse
        }
        new_rows.append(row)
    
    sanitized_data = [sanitize_for_dataframe(row) for row in new_rows]
    new_df = pd.DataFrame(sanitized_data)
    
    # Combiner avec existant
    if output_path.exists():
        try:
            existing_df = pd.read_excel(output_path, sheet_name='Synthèses')
            combined_df = pd.concat([existing_df, new_df], ignore_index=True)
        except Exception as e:
            logger.warning(f"⚠️ Impossible de lire existant: {e}")
            combined_df = new_df
    else:
        combined_df = new_df
    
    # Sauvegarder
    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        combined_df.to_excel(writer, sheet_name='Synthèses', index=False)
        worksheet = writer.sheets['Synthèses']
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width


@celery_scoring_manager.task(
    name='tasks.synthesis_scheduled.generate_massive_batch_with_progress',
    bind=True,
    queue='scoring'
)
def generate_massive_batch_with_progress(
    self: Task,
    target_city: str,
    schedule_id: str,  # ✅ AJOUTÉ
    schedule_name: str = "massive_batch",
    max_users: int = None,
    wave_size: int = WAVE_SIZE
) -> Dict[str, Any]:
    """
    🌊 Traitement massif par vagues avec progress bar et historique.
    
    Architecture:
    - Traite par vagues de `wave_size` utilisateurs
    - Sauvegarde incrémentale après chaque vague
    - Progress bar temps réel via self.update_state()
    - Sauvegarde de l'historique d'exécution dans Redis
    - Peut traiter des millions d'utilisateurs
    """
    from src.utils.cache_manager import get_cache_manager
    from datetime import datetime, timezone
    import uuid
    
    execution_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    
    try:
        # ✅ UTILISER TES SERVICES AU LIEU DE SQLALCHEMY
        from db_data.services.user_service import UserService
        from db_data.repositories.user_repository import UserRepository
        from db_data.loader.data_loader import InstagramDataLoader, LoaderConfig, DatabaseConfig
        from db_data.database import get_database_config
        
        # Setup services
        db_config_dict = get_database_config()
        db_config = DatabaseConfig(**db_config_dict)
        loader_config = LoaderConfig(cache_enabled=True, database=db_config)
        data_loader = InstagramDataLoader(loader_config, get_cache_manager)
        user_service = UserService(repository=UserRepository(data_loader=data_loader))
        
        # Préparer fichier sortie
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = schedule_name.replace(" ", "_").lower()
        filename = f"{safe_name}_{target_city}_{timestamp}.xlsx"
        output_path = OUTPUT_DIR / filename
        
        logger.info(f"🚀 Démarrage traitement massif: {schedule_name}")
        
        # ✅ COMPTER AVEC TON SERVICE
        total_users = user_service.get_user_count()
        
        if max_users and max_users < total_users:
            total_users = max_users
        
        logger.info(f"📊 Total utilisateurs: {total_users}")
        
        if total_users == 0:
            completed_at = datetime.now(timezone.utc)
            
            # ✅ SAUVEGARDER DANS L'HISTORIQUE (même si 0 users)
            cache = get_cache_manager()
            
            execution_history = {
                "execution_id": execution_id,
                "schedule_id": schedule_id,
                "task_id": self.request.id,
                "status": "SUCCESS",
                "started_at": started_at.isoformat(),
                "completed_at": completed_at.isoformat(),
                "result_summary": {
                    "filename": None,
                    "total_users": 0,
                    "processed": 0,
                    "failed": 0,
                    "total_waves": 0
                },
                "error": None
            }
            
            history_key = f"scoring_cache:history:{schedule_id}:{execution_id}"
            cache.set(history_key, execution_history, ttl=86400 * 30)
            
            logger.info(f"✅ Historique sauvegardé (0 users): {history_key}")
            
            return {
                'status': 'SUCCESS',
                'execution_id': execution_id,
                'message': 'Aucun utilisateur',
                'total_users': 0
            }
        
        # Calculer nombre de vagues
        total_waves = (total_users + wave_size - 1) // wave_size
        
        # Initialiser progress
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 0,
                'total': total_users,
                'wave': 0,
                'total_waves': total_waves,
                'status': 'Initialisation...',
                'processed': 0,
                'failed': 0
            }
        )
        
        processed_count = 0
        failed_count = 0
        
        # Traiter par vagues
        for wave_num in range(total_waves):
            offset = wave_num * wave_size
            limit = min(wave_size, total_users - offset)
            
            logger.info(f"🌊 Vague {wave_num + 1}/{total_waves} (offset={offset}, limit={limit})")
            
            # Update progress
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': offset,
                    'total': total_users,
                    'wave': wave_num + 1,
                    'total_waves': total_waves,
                    'status': f'Traitement vague {wave_num + 1}/{total_waves}...',
                    'processed': processed_count,
                    'failed': failed_count,
                    'percentage': round((offset / total_users) * 100, 1)
                }
            )
            
            # Lancer synthèse pour cette vague
            from tasks.synthesis import generate_batch_synthesis_from_db
            from celery.result import AsyncResult
            import time
            
            batch_result = generate_batch_synthesis_from_db(
                limit=limit,
                offset=offset,
                target_city=target_city,
                batch_size=PARALLEL_TASKS
            )
            
            if not batch_result or 'chord_id' not in batch_result:
                logger.error(f"❌ Échec vague {wave_num + 1}")
                failed_count += limit
                continue
            
            chord_id = batch_result['chord_id']
            
            # Attendre fin vague
            chord_result = AsyncResult(chord_id, app=celery_scoring_manager)
            start_time = time.time()
            
            while not chord_result.ready():
                if time.time() - start_time > TASK_TIMEOUT:
                    logger.error(f"⏱️ Timeout vague {wave_num + 1}")
                    failed_count += limit
                    break
                
                time.sleep(10)
            
            if not chord_result.successful():
                logger.error(f"❌ Vague {wave_num + 1} échouée")
                failed_count += limit
                continue
            
            # Récupérer résultats et sauvegarder
            result_data = chord_result.result
            syntheses = result_data.get('syntheses', [])
            
            if syntheses:
                append_to_excel(output_path, syntheses, target_city)
                processed_count += len(syntheses)
                logger.info(f"✅ Vague {wave_num + 1}: {len(syntheses)} synthèses ajoutées")
            
            failed_count += result_data.get('failed', 0)
            
            # Update progress final vague
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': offset + limit,
                    'total': total_users,
                    'wave': wave_num + 1,
                    'total_waves': total_waves,
                    'status': f'Vague {wave_num + 1}/{total_waves} terminée',
                    'processed': processed_count,
                    'failed': failed_count,
                    'output_file': str(output_path),
                    'percentage': round(((offset + limit) / total_users) * 100, 1)
                }
            )
        
        # Résultat final
        completed_at = datetime.now(timezone.utc)
        
        logger.info(f"✅ Traitement massif terminé: {processed_count} OK, {failed_count} KO")
        
        # ✅ SAUVEGARDER L'HISTORIQUE DANS REDIS
        cache = get_cache_manager()
        
        execution_history = {
            "execution_id": execution_id,
            "schedule_id": schedule_id,
            "task_id": self.request.id,
            "status": "SUCCESS",
            "started_at": started_at.isoformat(),
            "completed_at": completed_at.isoformat(),
            "result_summary": {
                "filename": filename,
                "output_file": str(output_path),
                "total_users": total_users,
                "processed": processed_count,
                "failed": failed_count,
                "total_waves": total_waves,
                "timestamp": timestamp
            },
            "error": None
        }
        
        history_key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(history_key, execution_history, ttl=86400 * 30)  # 30 jours
        
        logger.info(f"✅ Historique massif sauvegardé: {history_key}")
        
        return {
            'status': 'SUCCESS',
            'execution_id': execution_id,
            'output_file': str(output_path),
            'filename': filename,
            'total_users': total_users,
            'processed': processed_count,
            'failed': failed_count,
            'total_waves': total_waves,
            'timestamp': timestamp
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur traitement massif: {e}", exc_info=True)
        
        completed_at = datetime.now(timezone.utc)
        
        # ✅ SAUVEGARDER L'ERREUR DANS L'HISTORIQUE
        cache = get_cache_manager()
        
        execution_history = {
            "execution_id": execution_id,
            "schedule_id": schedule_id,
            "task_id": self.request.id,
            "status": "FAILURE",
            "started_at": started_at.isoformat(),
            "completed_at": completed_at.isoformat(),
            "result_summary": None,
            "error": str(e)
        }
        
        history_key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(history_key, execution_history, ttl=86400 * 30)
        
        logger.error(f"❌ Erreur massif sauvegardée dans historique: {history_key}")
        
        return {
            'status': 'ERROR',
            'execution_id': execution_id,
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }

@celery_scoring_manager.task(
    name='tasks.synthesis_scheduled.generate_batch_synthesis_and_save',
    bind=True,
    queue='scoring'
)
def generate_batch_synthesis_and_save(
    self: Task,
    user_ids: List[str],
    target_city: str,
    schedule_id: str,  # ✅ AJOUTÉ
    schedule_name: str = "batch_synthesis"
) -> Dict[str, Any]:
    """Version optimisée avec progress tracking et sauvegarde historique."""
    from src.utils.cache_manager import get_cache_manager
    from datetime import datetime, timezone
    import uuid
    
    execution_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    
    try:
        total_users = len(user_ids)
        logger.info(f"🚀 Génération: {schedule_name} ({total_users} users)")
        
        # Init progress
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 0,
                'total': total_users,
                'status': 'Lancement analyses...'
            }
        )
        
        from tasks.synthesis import generate_batch_synthesis
        from celery.result import AsyncResult
        import time
        
        batch_result = generate_batch_synthesis(user_ids, target_city)
        
        if not batch_result or 'chord_id' not in batch_result:
            raise ValueError("Erreur lancement batch")
        
        chord_id = batch_result['chord_id']
        logger.info(f"🎵 Chord lancé: {chord_id}")
        
        # Attendre avec updates
        chord_result = AsyncResult(chord_id, app=celery_scoring_manager)
        timeout = 600
        start_time = time.time()
        
        while not chord_result.ready():
            if time.time() - start_time > timeout:
                raise TimeoutError("Timeout")
            
            elapsed = int(time.time() - start_time)
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': 0,
                    'total': total_users,
                    'status': f'Traitement... ({elapsed}s)',
                    'chord_status': chord_result.status
                }
            )
            
            time.sleep(5)
        
        if not chord_result.successful():
            raise Exception(f"Échec chord: {chord_result.result}")
        
        result_data = chord_result.result
        syntheses = result_data.get('syntheses', [])
        
        # Update: génération Excel
        self.update_state(
            state='PROGRESS',
            meta={
                'current': total_users,
                'total': total_users,
                'status': 'Génération Excel...'
            }
        )
        
        excel_bytes = generate_excel_bytes(syntheses, target_city)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = schedule_name.replace(" ", "_").lower()
        filename = f"{safe_name}_{target_city}_{timestamp}.xlsx"
        output_path = OUTPUT_DIR / filename
        
        with open(output_path, 'wb') as f:
            f.write(excel_bytes)
        
        logger.info(f"✅ Fichier sauvegardé: {output_path}")
        
        completed_at = datetime.now(timezone.utc)
        
        # ✅ SAUVEGARDER L'HISTORIQUE DANS REDIS
        cache = get_cache_manager()
        
        execution_history = {
            "execution_id": execution_id,
            "schedule_id": schedule_id,
            "task_id": self.request.id,
            "status": "SUCCESS",
            "started_at": started_at.isoformat(),
            "completed_at": completed_at.isoformat(),
            "result_summary": {
                "filename": filename,
                "output_file": str(output_path),
                "successful": result_data.get('successful', len(syntheses)),
                "failed": result_data.get('failed', 0),
                "total_users": total_users,
                "chord_id": chord_id
            },
            "error": None
        }
        
        history_key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(history_key, execution_history, ttl=86400 * 30)  # 30 jours
        
        logger.info(f"✅ Historique sauvegardé: {history_key}")
        
        return {
            'status': 'SUCCESS',
            'execution_id': execution_id,
            'output_file': str(output_path),
            'filename': filename,
            'total_users': total_users,
            'successful': result_data.get('successful', len(syntheses)),
            'failed': result_data.get('failed', 0),
            'timestamp': timestamp,
            'chord_id': chord_id
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur: {e}", exc_info=True)
        
        completed_at = datetime.now(timezone.utc)
        
        # ✅ SAUVEGARDER L'ERREUR DANS L'HISTORIQUE
        cache = get_cache_manager()
        
        execution_history = {
            "execution_id": execution_id,
            "schedule_id": schedule_id,
            "task_id": self.request.id,
            "status": "FAILURE",
            "started_at": started_at.isoformat(),
            "completed_at": completed_at.isoformat(),
            "result_summary": None,
            "error": str(e)
        }
        
        history_key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(history_key, execution_history, ttl=86400 * 30)
        
        logger.error(f"❌ Erreur sauvegardée dans historique: {history_key}")
        
        return {
            'status': 'ERROR',
            'execution_id': execution_id,
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }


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
    schedule_id: str,  # ✅ AJOUTÉ
    batch_size: int = 50,
    schedule_name: str = "batch_from_db"
) -> Dict[str, Any]:
    """Batch depuis DB avec progress et sauvegarde historique."""
    from src.utils.cache_manager import get_cache_manager
    from datetime import datetime, timezone
    import uuid
    
    execution_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    
    try:
        logger.info(f"🚀 Batch DB: {schedule_name} (limit={limit})")
        
        from tasks.synthesis import generate_batch_synthesis_from_db
        from celery.result import AsyncResult
        import time
        
        batch_result = generate_batch_synthesis_from_db(
            limit=limit,
            offset=offset,
            target_city=target_city,
            batch_size=batch_size
        )
        
        if not batch_result or 'chord_id' not in batch_result:
            raise ValueError("Erreur lancement batch DB")
        
        chord_id = batch_result['chord_id']
        user_ids = batch_result.get('user_ids', [])
        logger.info(f"🎵 Chord DB: {chord_id} ({len(user_ids)} users)")
        
        # Attendre
        chord_result = AsyncResult(chord_id, app=celery_scoring_manager)
        timeout = 600
        start_time = time.time()
        
        while not chord_result.ready():
            if time.time() - start_time > timeout:
                raise TimeoutError("Timeout DB")
            
            time.sleep(5)
        
        if not chord_result.successful():
            raise Exception(f"Échec chord DB: {chord_result.result}")
        
        result_data = chord_result.result
        syntheses = result_data.get('syntheses', [])
        
        logger.info(f"📊 {len(syntheses)} synthèses récupérées DB")
        
        # Générer Excel
        excel_bytes = generate_excel_bytes(syntheses, target_city)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = schedule_name.replace(" ", "_").lower()
        filename = f"{safe_name}_{target_city}_{timestamp}.xlsx"
        output_path = OUTPUT_DIR / filename
        
        with open(output_path, 'wb') as f:
            f.write(excel_bytes)
        
        logger.info(f"✅ Fichier DB sauvegardé: {output_path}")
        
        completed_at = datetime.now(timezone.utc)
        
        # ✅ SAUVEGARDER L'HISTORIQUE DANS REDIS
        cache = get_cache_manager()
        
        execution_history = {
            "execution_id": execution_id,
            "schedule_id": schedule_id,
            "task_id": self.request.id,
            "status": "SUCCESS",
            "started_at": started_at.isoformat(),
            "completed_at": completed_at.isoformat(),
            "result_summary": {
                "filename": filename,
                "output_file": str(output_path),
                "successful": result_data.get('successful', len(syntheses)),
                "failed": result_data.get('failed', 0),
                "limit": limit,
                "offset": offset,
                "chord_id": chord_id
            },
            "error": None
        }
        
        history_key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(history_key, execution_history, ttl=86400 * 30)  # 30 jours
        
        logger.info(f"✅ Historique sauvegardé: {history_key}")
        
        return {
            'status': 'SUCCESS',
            'execution_id': execution_id,
            'output_file': str(output_path),
            'filename': filename,
            'limit': limit,
            'offset': offset,
            'successful': result_data.get('successful', len(syntheses)),
            'failed': result_data.get('failed', 0),
            'timestamp': timestamp,
            'chord_id': chord_id
        }
        
    except TimeoutError as e:
        logger.error(f"⏱️ Timeout DB: {e}")
        
        completed_at = datetime.now(timezone.utc)
        
        # ✅ SAUVEGARDER LE TIMEOUT DANS L'HISTORIQUE
        cache = get_cache_manager()
        
        execution_history = {
            "execution_id": execution_id,
            "schedule_id": schedule_id,
            "task_id": self.request.id,
            "status": "TIMEOUT",
            "started_at": started_at.isoformat(),
            "completed_at": completed_at.isoformat(),
            "result_summary": None,
            "error": str(e)
        }
        
        history_key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(history_key, execution_history, ttl=86400 * 30)
        
        logger.error(f"⏱️ Timeout sauvegardé dans historique: {history_key}")
        
        return {
            'status': 'TIMEOUT',
            'execution_id': execution_id,
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur DB: {e}", exc_info=True)
        
        completed_at = datetime.now(timezone.utc)
        
        # ✅ SAUVEGARDER L'ERREUR DANS L'HISTORIQUE
        cache = get_cache_manager()
        
        execution_history = {
            "execution_id": execution_id,
            "schedule_id": schedule_id,
            "task_id": self.request.id,
            "status": "FAILURE",
            "started_at": started_at.isoformat(),
            "completed_at": completed_at.isoformat(),
            "result_summary": None,
            "error": str(e)
        }
        
        history_key = f"scoring_cache:history:{schedule_id}:{execution_id}"
        cache.set(history_key, execution_history, ttl=86400 * 30)
        
        logger.error(f"❌ Erreur sauvegardée dans historique: {history_key}")
        
        return {
            'status': 'ERROR',
            'execution_id': execution_id,
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }