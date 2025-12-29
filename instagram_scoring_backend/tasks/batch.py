"""
Tâches Celery pour le traitement en batch.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task, group, chord
import logging

logger = logging.getLogger(__name__)


@celery_scoring_manager.task(
    name='tasks.batch.collect_batch_results',
    bind=True,
    queue='scoring'
)
def collect_batch_results(self: Task, results: list, user_ids: list):
    """
    Collecte et agrège les résultats d'un batch.
    
    Cette tâche est appelée automatiquement par le chord quand toutes
    les tâches du groupe sont terminées.
    
    Args:
        results: Liste des résultats de chaque tâche
        user_ids: Liste des IDs utilisateurs (pour mapping)
    """
    try:
        logger.info(f"📊 Collecte des résultats: {len(results)} tâches")
        
        # ✅ Séparer succès/échecs
        successful_results = []
        failed_results = []
        
        for user_id, res in zip(user_ids, results):
            if res and isinstance(res, dict) and not res.get('error'):
                successful_results.append(res)
            else:
                error_msg = res.get('error') if isinstance(res, dict) else str(res)
                failed_results.append({
                    'user_id': user_id,
                    'error': error_msg
                })
        
        logger.info(
            f"✅ Batch terminé: {len(successful_results)} réussis, "
            f"{len(failed_results)} échecs sur {len(results)} total"
        )
        
        return {
            'batch_size': len(user_ids),
            'successful': len(successful_results),
            'failed': len(failed_results),
            'results': successful_results,  # ✅ TOUS LES SCORES ICI
            'errors': failed_results,
            'status': 'completed'
        }
        
    except Exception as exc:
        logger.error(f"❌ Erreur collecte résultats: {str(exc)}", exc_info=True)
        raise


@celery_scoring_manager.task(
    name='tasks.batch.calculate_batch_scores',
    bind=True,
    queue='scoring'
)
def calculate_batch_scores(self: Task, user_ids: list, scorer_names: list = None,target_city: str = None ):
    """
    Lance le calcul de scores pour un batch d'utilisateurs.
    
    Utilise un chord pour attendre tous les résultats sans bloquer.
    
    Args:
        user_ids: Liste des IDs utilisateurs
        scorer_names: Scorers à exécuter
        target_city: Ville cible (optionnel, pour geographic scorer)
    """
    try:
        from tasks.scoring import calculate_user_score
        
        logger.info(f"🚀 Début batch: {len(user_ids)} utilisateurs")
        
        # ✅ Créer un CHORD (groupe + callback)
        # Le chord lance toutes les tâches en parallèle, puis appelle
        # collect_batch_results avec tous les résultats
        callback = collect_batch_results.s(user_ids=user_ids)
        
        job = chord(
            (calculate_user_score.s(user_id, scorer_names,target_city) for user_id in user_ids),
            callback
        )
        
        # ✅ Lancer le chord (ne bloque pas)
        result = job.apply_async()
        
        logger.info(f"🎵 Chord lancé: {result.id}")
        
        # ✅ Retourner immédiatement l'ID de la tâche callback
        return {
            'batch_size': len(user_ids),
            'chord_id': result.id,  # ID de la tâche callback
            'user_ids': user_ids,
            'target_city': target_city,
            'status': 'processing',
            'message': 'Batch en cours. Utilisez chord_id pour récupérer les résultats.'
        }
        
    except Exception as exc:
        logger.error(f"❌ Erreur batch: {str(exc)}", exc_info=True)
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
    batch_size: int = 50,
    target_city: str = None 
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
            result = calculate_batch_scores.delay(batch, scorer_names, target_city)
            batch_results.append({
                'batch_index': i,
                'batch_size': len(batch),
                'chord_id': result.id  # ✅ C'est maintenant un chord_id
            })
            logger.info(f"✅ Sous-batch {i+1}/{len(batches)} lancé: {result.id}")
        
        return {
            'total_users': len(user_ids),
            'total_batches': len(batches),
            'batch_size': batch_size,
            'batches': batch_results,
            'status': 'processing',
            'message': 'Utilisez les chord_id pour récupérer les résultats de chaque sous-batch'
        }
        
    except Exception as exc:
        logger.error(f"❌ Erreur batch DB: {str(exc)}")
        raise