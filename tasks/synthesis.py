"""
Tâches Celery pour la génération de synthèses.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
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
        posts = post_service.get_user_posts(user_id)
        
        # Génération
        synthesis = scoring_pipeline.generate_synthesis_only(
            user=user,
            posts=posts,
            use_cache=True
        )
        
        logger.info(f"✅ Synthèse générée pour {user_id}")
        return synthesis
        
    except Exception as exc:
        logger.error(f"❌ Erreur synthèse {user_id}: {str(exc)}")
        raise

