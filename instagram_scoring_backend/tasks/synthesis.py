"""
Tâches Celery pour la génération de synthèses.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task, chord
import logging

logger = logging.getLogger(__name__)


@celery_scoring_manager.task(
    name='tasks.synthesis.generate_evangelization_synthesis',
    bind=True,
    queue='fast'
)
def generate_evangelization_synthesis(
    self: Task,
    user_id: str,
    target_city: str = 'rouen'
):
    """
    Génère la synthèse d'évangélisation pour un utilisateur.
    ✅ FIX: Passe target_city au pipeline pour le cache
    """
    try:
        from db_data.services.user_service import UserService
        from db_data.services.post_service import PostService
        from db_data.repositories.user_repository import UserRepository
        from db_data.repositories.post_repository import PostRepository
        from db_data.loader.data_loader import InstagramDataLoader, LoaderConfig, DatabaseConfig
        from db_data.database import get_database_config
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.utils.cache_manager import get_cache_manager
        
        cache_manager = get_cache_manager()
        
        # Setup
        db_config_dict = get_database_config()
        db_config = DatabaseConfig(**db_config_dict)
        loader_config = LoaderConfig(cache_enabled=True, database=db_config)
        data_loader = InstagramDataLoader(loader_config, cache_manager)
        
        user_service = UserService(repository=UserRepository(data_loader=data_loader))
        post_service = PostService(repository=PostRepository(data_loader=data_loader))
        
        # Récupération
        user = user_service.get_user(user_id)
        if not user:
            raise ValueError(f"Utilisateur {user_id} non trouvé")
        
        posts = post_service.get_user_posts(user_id)
        
        # Génération
        synthesis = scoring_pipeline.generate_synthesis_only(
            user=user,
            posts=posts,
            use_cache=True,
            target_city=target_city
        )
        
        # Mise à jour ville
        if 'location' in synthesis:
            synthesis['location']['target_city'] = target_city.replace('_', ' ').title()
        
        logger.info(f"✅ Synthèse générée pour {user_id}")
        return synthesis
        
    except Exception as exc:
        logger.error(f"❌ Erreur synthèse {user_id}: {str(exc)}")
        raise


@celery_scoring_manager.task(
    name='tasks.synthesis.collect_synthesis_results',
    bind=True,
    queue='fast'
)
def collect_synthesis_results(self: Task, results: list, user_ids: list):
    """
    Collecte les résultats de synthèses en batch.
    """
    try:
        logger.info(f"📊 Collecte synthèses: {len(results)} tâches")
        
        successful = []
        failed = []
        
        for user_id, res in zip(user_ids, results):
            if res and isinstance(res, dict) and not res.get('error'):
                successful.append(res)
            else:
                error_msg = res.get('error') if isinstance(res, dict) else str(res)
                failed.append({
                    'user_id': user_id,
                    'error': error_msg
                })
        
        # Statistiques
        priority_counts = {}
        profile_type_counts = {}
        
        for synthesis in successful:
            priority = synthesis.get('recommendation', {}).get('priority', 'UNKNOWN')
            priority_counts[priority] = priority_counts.get(priority, 0) + 1
            
            profile_type = synthesis.get('profile_type', 'UNKNOWN')
            profile_type_counts[profile_type] = profile_type_counts.get(profile_type, 0) + 1
        
        logger.info(
            f"✅ Synthèses collectées: {len(successful)} réussies, "
            f"{len(failed)} échecs"
        )
        
        return {
            'total_requested': len(user_ids),
            'successful': len(successful),
            'failed': len(failed),
            'syntheses': successful,
            'errors': failed,
            'statistics': {
                'priority_breakdown': priority_counts,
                'profile_type_breakdown': profile_type_counts
            },
            'status': 'completed'
        }
        
    except Exception as exc:
        logger.error(f"❌ Erreur collecte synthèses: {str(exc)}", exc_info=True)
        raise


@celery_scoring_manager.task(
    name='tasks.synthesis.generate_batch_synthesis_from_db',
    bind=True,
    queue='fast'
)
def generate_batch_synthesis_from_db(
    self: Task,
    limit: int = 500,
    offset: int = 0,
    target_city: str = 'rouen',
    batch_size: int = 50
):
    """
    Génère les synthèses pour un batch d'utilisateurs depuis la DB.
    """
    try:
        from db_data.services.user_service import UserService
        from db_data.repositories.user_repository import UserRepository
        from db_data.loader.data_loader import InstagramDataLoader, LoaderConfig, DatabaseConfig
        from db_data.database import get_database_config
        from src.utils.cache_manager import get_cache_manager
        
        cache_manager = get_cache_manager()
        
        # Setup
        db_config_dict = get_database_config()
        db_config = DatabaseConfig(**db_config_dict)
        loader_config = LoaderConfig(cache_enabled=True, database=db_config)
        data_loader = InstagramDataLoader(loader_config, cache_manager)
        user_service = UserService(repository=UserRepository(data_loader=data_loader))
        
        # Récupération utilisateurs
        users = user_service.list_users(limit=limit, offset=offset)
        user_ids = [u.id for u in users]
        
        logger.info(f"📊 Batch synthèse DB: {len(user_ids)} utilisateurs récupérés")
        
        # Lancer le chord pour traitement parallèle
        callback = collect_synthesis_results.s(user_ids=user_ids)
        
        job = chord(
            (generate_evangelization_synthesis.s(user_id, target_city) for user_id in user_ids),
            callback
        )
        
        result = job.apply_async()
        
        logger.info(f"🎵 Chord synthèse lancé: {result.id}")
        
        return {
            'batch_size': len(user_ids),
            'chord_id': result.id,
            'user_ids': user_ids,
            'target_city': target_city,
            'status': 'processing',
            'message': 'Utilisez chord_id pour récupérer les résultats'
        }
        
    except Exception as exc:
        logger.error(f"❌ Erreur batch synthèse DB: {str(exc)}")
        raise


@celery_scoring_manager.task(
    name='tasks.synthesis.generate_batch_synthesis',
    bind=True,
    queue='fast'
)
def generate_batch_synthesis(
    self: Task,
    user_ids: list,
    target_city: str = 'rouen'
):
    """
    Génère les synthèses pour un batch d'utilisateurs (user_ids fournis).
    
    Args:
        user_ids: Liste des IDs utilisateurs
        target_city: Ville cible
    
    Returns:
        Informations sur le chord lancé
    """
    try:
        logger.info(f"🚀 Batch synthèse: {len(user_ids)} utilisateurs")
        
        # Lancer le chord pour traitement parallèle
        callback = collect_synthesis_results.s(user_ids=user_ids)
        
        job = chord(
            (generate_evangelization_synthesis.s(user_id, target_city) 
             for user_id in user_ids),
            callback
        )
        
        result = job.apply_async()
        
        logger.info(f"🎵 Chord synthèse lancé: {result.id}")
        
        return {
            'batch_size': len(user_ids),
            'chord_id': result.id,
            'user_ids': user_ids,
            'target_city': target_city,
            'status': 'processing',
            'message': 'Utilisez chord_id pour récupérer les résultats'
        }
        
    except Exception as exc:
        logger.error(f"❌ Erreur batch synthèse: {str(exc)}")
        raise