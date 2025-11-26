"""
Tâches Celery pour le calcul de scores individuels.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging

logger = logging.getLogger(__name__)


@celery_scoring_manager.task(
    name='tasks.scoring.calculate_user_score',
    bind=True,
    queue='scoring',
    max_retries=3,
    default_retry_delay=60
)
def calculate_user_score(self: Task, user_id: str, scorer_names: list = None):
    """
    Calcule les scores pour un utilisateur.
    
    Args:
        user_id: ID de l'utilisateur
        scorer_names: Liste des scorers à exécuter (None = tous)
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
        
        # Setup services
        db_config_dict = get_database_config()
        db_config = DatabaseConfig(**db_config_dict)
        loader_config = LoaderConfig(cache_enabled=True, database=db_config)
        data_loader = InstagramDataLoader(loader_config, cache_manager)
        
        user_service = UserService(repository=UserRepository(data_loader=data_loader))
        post_service = PostService(repository=PostRepository(data_loader=data_loader))
        
        # Récupération des données
        user = user_service.get_user(user_id)
        if not user:
            raise ValueError(f"Utilisateur {user_id} non trouvé")
        
        posts = post_service.get_user_posts(user_id)
        
        # Calcul des scores
        result = scoring_pipeline.calculate_scores(
            user=user,
            posts=posts,
            scorer_names=scorer_names,
            use_cache=True
        )
        
        logger.info(f"✅ Scores calculés pour {user_id}: {len(result['scores'])} scores")
        return result
        
    except Exception as exc:
        logger.error(f"❌ Erreur scoring {user_id}: {str(exc)}")
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))
