"""
Tâches Celery pour le calcul de scores individuels.
"""
from tasks.celery_scoring_manager import celery_scoring_manager
from celery import Task
import logging
import numpy as np

logger = logging.getLogger(__name__)


def _convert_to_native_types(obj):
    """
    Convertit récursivement les types numpy/pandas en types Python natifs.
    Essentiel pour la sérialisation Celery/Redis.
    """
    import numpy as np
    
    if obj is None:
        return None
    elif isinstance(obj, dict):
        # ✅ NE PAS perdre les clés pendant la conversion
        result = {}
        for k, v in obj.items():
            try:
                result[k] = _convert_to_native_types(v)
            except Exception as e:
                logger.warning(f"⚠️ Erreur conversion clé {k}: {e}")
                result[k] = v  # Garder la valeur originale en cas d'erreur
        return result
    elif isinstance(obj, list):
        return [_convert_to_native_types(item) for item in obj]
    elif isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif hasattr(obj, 'item'):  # numpy scalar
        return obj.item()
    elif isinstance(obj, (int, float, str, bool)):
        return obj
    else:
        # ✅ Log pour debug
        logger.debug(f"Type non converti: {type(obj)}")
        return obj


@celery_scoring_manager.task(
    name='tasks.scoring.calculate_user_score',
    bind=True,
    queue='scoring',
    max_retries=3,
    default_retry_delay=60
)
def calculate_user_score(self: Task, user_id: str, scorer_names: list = None,target_city: str = None):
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
        
        # ✅ LOG AVANT CALCUL
        logger.info(f"📊 Calcul pour {user_id} avec scorers: {scorer_names}")
        
        # Calcul des scores
        result = scoring_pipeline.calculate_scores(
            user=user,
            posts=posts,
            scorer_names=scorer_names,
            use_cache=True,
            target_city=target_city 
        )
        
        # ✅ LOG APRÈS CALCUL (AVANT CONVERSION)
        logger.info(f"📊 Scores AVANT conversion pour {user_id}: {result.get('scores', {})}")
        
        # 🔥 FIX CRITIQUE : Conversion en types natifs Python
        # IMPORTANT : Convertir CHAQUE score individuellement
        if 'scores' in result and isinstance(result['scores'], dict):
            converted_scores = {}
            for scorer_name, score_value in result['scores'].items():
                try:
                    converted_scores[scorer_name] = _convert_single_value(score_value)
                except Exception as e:
                    logger.error(f"❌ Erreur conversion score {scorer_name}: {e}")
                    converted_scores[scorer_name] = float(score_value) if score_value is not None else 0.0
            
            result['scores'] = converted_scores
        
        # Convertir le reste du résultat
        result = _convert_to_native_types(result)
        
        # ✅ LOG APRÈS CONVERSION
        logger.info(f"📊 Scores APRÈS conversion pour {user_id}: {result.get('scores', {})}")
        logger.info(f"✅ Résultat final type: {type(result)}, keys: {result.keys()}")
        
        return result
        
    except Exception as exc:
        logger.error(f"❌ Erreur scoring {user_id}: {str(exc)}", exc_info=True)
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))


def _convert_single_value(value):
    """Convertit une valeur unique en type natif Python."""
    import numpy as np
    
    if value is None:
        return 0.0
    elif isinstance(value, (np.integer, np.int64, np.int32)):
        return int(value)
    elif isinstance(value, (np.floating, np.float64, np.float32)):
        return float(value)
    elif isinstance(value, np.ndarray):
        return float(value.item()) if value.size == 1 else value.tolist()
    elif hasattr(value, 'item'):
        return value.item()
    elif isinstance(value, (int, float)):
        return value
    else:
        logger.warning(f"⚠️ Type inconnu pour conversion: {type(value)}, valeur: {value}")
        return float(value)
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
        
        # 🔥 FIX CRITIQUE : Conversion en types natifs Python
        result = _convert_to_native_types(result)
        
        logger.info(f"✅ Scores calculés pour {user_id}: {len(result.get('scores', {}))} scores")
        logger.debug(f"📊 Scores bruts: {result.get('scores', {})}")
        
        return result
        
    except Exception as exc:
        logger.error(f"❌ Erreur scoring {user_id}: {str(exc)}")
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))