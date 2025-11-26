"""
Tâches Celery pour le traitement en batch.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task, group
import logging

logger = logging.getLogger(__name__)


@celery_scoring_manager.task(
    name='tasks.batch.calculate_batch_scores',
    bind=True,
    queue='scoring'
)
def calculate_batch_scores(self: Task, user_ids: list, scorer_names: list = None):
    """
    Lance le calcul de scores pour un batch d'utilisateurs.
    
    Args:
        user_ids: Liste des IDs utilisateurs
        scorer_names: Scorers à exécuter
    """
    try:
        from tasks.scoring import calculate_user_score
        
        # Créer un groupe de tâches parallèles
        job = group(
            calculate_user_score.s(user_id, scorer_names)
            for user_id in user_ids
        )
        
        result = job.apply_async()
        
        logger.info(f"🚀 Batch lancé: {len(user_ids)} utilisateurs")
        return {
            'batch_size': len(user_ids),
            'group_id': result.id,
            'user_ids': user_ids,
            'status': 'processing'
        }
        
    except Exception as exc:
        logger.error(f"❌ Erreur batch: {str(exc)}")
        raise


@celery_scoring_manager.task(
    name='tasks.batch.process_batch_from_db',
    bind=True,
    queue='scoring'
)
def process_batch_from_db(
    self: Task, 
    limit: int = 500, 
    offset: int = 0,
    scorer_names: list = None,
    batch_size: int = 50
):
    """
    Traite un batch d'utilisateurs depuis la DB.
    
    Args:
        limit: Nombre max d'utilisateurs à traiter
        offset: Offset pour la pagination
        scorer_names: Scorers à exécuter (None = tous)
        batch_size: Taille des sous-batches
    """
    try:
        from db_data.services.user_service import UserService
        from db_data.repositories.user_repository import UserRepository
        from db_data.loader.data_loader import InstagramDataLoader, LoaderConfig, DatabaseConfig
        from db_data.database import get_database_config
        from src.utils.cache_manager import get_cache_manager
        
        cache_manager = get_cache_manager()
        
        # Setup services
        db_config_dict = get_database_config()
        db_config = DatabaseConfig(**db_config_dict)
        loader_config = LoaderConfig(cache_enabled=True, database=db_config)
        data_loader = InstagramDataLoader(loader_config, cache_manager)
        user_service = UserService(repository=UserRepository(data_loader=data_loader))
        
        # Récupération utilisateurs
        users = user_service.list_users(limit=limit, offset=offset)
        user_ids = [u.id for u in users]
        
        logger.info(f"📊 Batch DB: {len(user_ids)} utilisateurs récupérés")
        
        # Diviser en sous-batches
        batches = [
            user_ids[i:i + batch_size] 
            for i in range(0, len(user_ids), batch_size)
        ]
        
        logger.info(f"📦 Divisé en {len(batches)} sous-batches de {batch_size}")
        
        # Lancer les sous-batches
        batch_results = []
        for i, batch in enumerate(batches):
            result = calculate_batch_scores.delay(batch, scorer_names)
            batch_results.append({
                'batch_index': i,
                'batch_size': len(batch),
                'task_id': result.id
            })
            logger.info(f"✅ Sous-batch {i+1}/{len(batches)} lancé: {result.id}")
        
        return {
            'total_users': len(user_ids),
            'total_batches': len(batches),
            'batch_size': batch_size,
            'batches': batch_results,
            'status': 'processing'
        }
        
    except Exception as exc:
        logger.error(f"❌ Erreur batch DB: {str(exc)}")
        raise