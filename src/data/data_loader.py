"""
Chargeur de données Instagram pour le système de scoring.

Ce module gère le chargement des données Instagram depuis différentes sources:
- Base de données PostgreSQL/SQLite
- Fichiers JSON/CSV
- APIs externes
- Cache pour optimiser les performances
"""



from typing import Dict, List, Optional, Union, Any, Tuple
import logging
import psycopg2
from psycopg2.extras import RealDictCursor
import sqlite3

from dataclasses import dataclass


@dataclass
class DatabaseConfig:
    """Configuration pour la connexion à la base de données."""
    type: str = 'postgresql'  # postgresql, sqlite
    host: str = 'localhost'
    port: int = 5432
    database: str = 'instagram_analyzer'
    username: str = 'postgres'
    password: str = 'Sam7Zou2'
    sqlite_path: str = 'instagram.db'


@dataclass
class LoaderConfig:
    """Configuration générale du loader."""
    cache_enabled: bool = True
    cache_ttl_seconds: int = 3600
    batch_size: int = 1000
    max_retries: int = 3
    timeout_seconds: int = 30
    log_level: str = 'INFO'
    database: DatabaseConfig = None

    def __post_init__(self):
        if self.database is None:
            self.database = DatabaseConfig()


class InstagramDataLoader:

    """
    Chargeur de données Instagram avec support multi-sources et cache.
    
    Fonctionnalités:
    - Chargement depuis PostgreSQL/SQLite
    - Chargement depuis fichiers JSON/CSV
    - Cache intégré pour optimiser les performances
    - Logging détaillé des opérations
    - Gestion d'erreurs robuste
    - Support du chargement par batch
    """

    def __init__(self, config: Optional[Union[Dict, LoaderConfig]] = None, 
                 cache_manager=None, logger=None):
        """
        Initialise le chargeur de données Instagram.
        
        Args:
            config: Configuration du loader
            cache_manager: Gestionnaire de cache (optionnel)
            logger: Logger personnalisé (optionnel)
        """
        # Configuration
        if isinstance(config, dict):
            self.config = LoaderConfig(**config)
        elif isinstance(config, LoaderConfig):
            self.config = config
        else:
            self.config = LoaderConfig()
        
        # Cache manager
        self.cache_manager = cache_manager
        
        # Logger
        self.logger = logger or self._setup_logger()
        
        # État interne
        self._last_query_time = None
        self._connection_pool = {}
        
        self.log_info("InstagramDataLoader initialisé")
    
    def _setup_logger(self) -> logging.Logger:
        """Configure le logger pour le loader."""
        logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        logger.setLevel(getattr(logging, self.config.log_level))
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    def log_info(self, message: str):
        """Log un message d'information."""
        self.logger.info(message)
    
    def log_error(self, message: str):
        """Log un message d'erreur."""
        self.logger.error(message)
    
    def log_warning(self, message: str):
        """Log un message d'avertissement."""
        self.logger.warning(message)


    
    def get_followers(self, user_id: Union[str, int]) -> List[Dict[str, Any]]:
        """
        Charge la liste des followers d'un utilisateur spécifique.
        
        Args:
            user_id: ID de l'utilisateur (str ou int)
            
        Returns:
            Liste des followers de l'utilisateur
        """
        try:

            
            query = """
                SELECT 
                    f.id as follower_id,
                    f.name as follower_username,
                    f."nbFollowers" as follower_followers_count,
                    f."nbFollowings" as follower_following_count,
                    f."nbPublications" as follower_posts_count,
                    f.category as follower_category,
                    f."profileUrl" as follower_profile_url,
                    f."instagramId" as follower_instagram_id,
                    f."createdAt" as follower_created_at,
                    f."updatedAt" as follower_updated_at,
                    f.enable as follower_enable
                FROM public."user_followers" uf
                JOIN public."user" f ON uf.follower_id = f.id
                WHERE uf.user_id = %s AND f.enable = %s
                ORDER BY f."createdAt" DESC
            """

            
            followers = self.load_from_database(query, params=(user_id, True))
            

            return followers
                
        except Exception as e:
            self.log_error(f"Erreur lors du chargement des followers pour l'utilisateur {user_id}: {e}")
            raise

    
    def get_followings(self, user_id: Union[str, int]) -> List[Dict[str, Any]]:
        """
        Charge la liste des followings d'un utilisateur spécifique.
        
        Args:
            user_id: ID de l'utilisateur (str ou int)
            
        Returns:
            Liste des followings de l'utilisateur
        """
        try:

            
            query = """
                SELECT 
                    f.id as following_id,
                    f.name as following_username,
                    f."nbFollowers" as following_followers_count,
                    f."nbFollowings" as following_following_count,
                    f."nbPublications" as following_posts_count,
                    f.category as following_category,
                    f."profileUrl" as following_profile_url,
                    f."instagramId" as following_instagram_id,
                    f."createdAt" as following_created_at,
                    f."updatedAt" as following_updated_at,
                    f.enable as following_enable
                FROM public."user_followings" uf
                JOIN public."user" f ON uf.following_id = f.id
                WHERE uf.user_id = %s AND f.enable = %s
                ORDER BY f."createdAt" DESC
            """

            
            followings = self.load_from_database(query, params=(user_id, True))
            

            return followings
                
        except Exception as e:
            self.log_error(f"Erreur lors du chargement des followings pour l'utilisateur {user_id}: {e}")
            raise

    

    def load_hobby_keywords_by_hobby_id(self,hobby_id: Union[str, int]) -> List[Dict[str, Any]]:
        """
        Charge les mots-clés associés à un hobby donné (ex: 1=chrétien, 2=université, 3=rouen, 4=highschool, 5=le_havre.)
        
        Returns:
            Liste des mots-clés associés au hobby
        """
        try:
            self.log_info("📥 Chargement des mots-clés de hobby depuis la base de données")
            
            query = """
                SELECT keyword
                FROM hobby_keywords
                WHERE hobby_id = %s
            """
          
            
            # Chargement avec paramètres préparés
            rows  = self.load_from_database(query, params=(hobby_id,))
            keywords = [row['keyword'] for row in rows]
            

            return keywords
        
                
        except Exception as e:
            self.log_error(f"Erreur lors du chargement des mots-clés de hobby: {e}")
            raise
   
     
  
    def load_user_ids_by_hobby(self,hobby_id: Union[str, int]) -> List[str]:
        """
        Charge les identifiants d'utilisateurs associés à un hobby donné (ex: 1=chrétien, 2=université, 3=rouen, 4=highschool, 5=le_havre.)
        
        Returns:
            Liste des comptes religieux Instagram
        """
        try:

            query = """
                SELECT DISTINCT user_id
                FROM user_hobby
                WHERE hobby_id = %s
            """
          
            
            # Chargement avec paramètres préparés
            rows  = self.load_from_database(query, params=(hobby_id,True))
            users = [str(row[0]) for row in rows]
            

            return users
        
                
        except Exception as e:
            self.log_error(f"Erreur lors du chargement des comptes religieux: {e}")
            raise

    def load_all_users(self, limit: Optional[int] = 10, 
                      order_by: str = '"nbFollowers" DESC') -> List[Dict[str, Any]]:
        """
        Charge tous les utilisateurs depuis la base de données PostgreSQL.
        
        Args:
            limit: Nombre maximum d'utilisateurs à charger
            order_by: Clause ORDER BY pour le tri (ATTENTION: doit inclure les guillemets pour PostgreSQL)
            
        Returns:
            Liste de tous les utilisateurs Instagram
        """
        try:

            
            # Construction de la requête avec paramètres préparés
            query = f"""
                SELECT 
                    id as user_id,
                    name as username,
                    biography as bio,
                    "nbFollowers" as followers_count,
                    "nbFollowings" as following_count,
                    "nbPublications" as posts_count,
                    category,
                    "externalUrl" as external_url,
                    "profileUrl" as profile_url,
                    "instagramId" as instagram_id,
                    "facebookId" as facebook_id,
                    "createdAt" as created_at,
                    "updatedAt" as updated_at,
                    enable,
                    "hasInfo" as has_info,
                    "hasFollowerProcess" as has_follower_process,
                    "hasFollowingProcess" as has_following_process,
                    "maxIdFollower" as max_id_follower,
                    "maxIdFollowing" as max_id_following,
                    json
                FROM public."user"
                WHERE enable = %s
                ORDER BY {order_by}
                LIMIT %s
            """
            
            # Chargement avec paramètres préparés
            users = self.load_from_database(query, params=(True, limit))
            

            return users
                
        except Exception as e:
            self.log_error(f"Erreur lors du chargement de tous les utilisateurs: {e}")
            raise

    def load_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        try:
            cache_key = f"user_data:{username}"
            if self.cache_manager:
                cached_user = self.cache_manager.get(cache_key)
                if cached_user:

                    return cached_user

            query = """
                SELECT 
                 id as user_id,
                    name as username,
                    biography as bio,
                    "nbFollowers" as followers_count,
                    "nbFollowings" as following_count,
                    "nbPublications" as posts_count,
                    category,
                    "externalUrl" as external_url,
                    "profileUrl" as profile_url,
                    "instagramId" as instagram_id,
                    "facebookId" as facebook_id,
                    "createdAt" as created_at,
                    "updatedAt" as updated_at,
                    enable,
                    "hasInfo" as has_info,
                    "hasFollowerProcess" as has_follower_process,
                    "hasFollowingProcess" as has_following_process,
                    "maxIdFollower" as max_id_follower,
                    "maxIdFollowing" as max_id_following,
                    json
                FROM public."user"
                WHERE id = %s AND enable = %s
            """
            users = self.load_from_database(query, params=(username, True))
            user = users[0] if users else None

            if user and self.cache_manager:
                self.cache_manager.set(cache_key, user, ttl=self.config.cache_ttl_seconds)


            return user

        except Exception as e:
            self.log_error(f"Erreur chargement utilisateur {username}: {e}")
            return None


    def get_posts(self, user_id: Union[str, int]) -> List[Dict[str, Any]]:
        """
        Récupère tous les posts d'un utilisateur donné (par son user_id)
        avec des alias propres en snake_case
        """
        try:
            query = """
                SELECT 
                    id as post_id,
                    caption,
                    hashtags,
                    "createdAt" as created_at,
                    "updatedAt" as updated_at,
                    shortcode,
                    "mediaType" as media_type,
                    "mediaUrl" as media_url,
                    "thumbnailUrl" as thumbnail_url,
                    "likesCount" as likes_count,
                    "commentsCount" as comments_count,
                    location,
                    mentions,
                    "isVideo" as is_video,
                    "videoDuration" as video_duration,
                    children,
                    "hasDetailedInfo" as has_detailed_info,
                    posted_at,
                    "instagramId" as instagram_id,
                    json,
                    "userId" as user_id,
                    "postId" as ig_post_id
                FROM public.post
                WHERE "userId" = %s
                ORDER BY posted_at DESC
            """
            
            posts = self.load_from_database(query, params=(str(user_id),))

            return posts
        
        except Exception as e:
            self.log_error(f"Erreur lors de la récupération des posts: {e}")

    
    def load_user_by_id(self, user_id: Optional[str]) -> Optional[Dict[str, Any]]:
        """
        Charge un utilisateur spécifique par son ID.
        
        Args:
            user_id: ID de l'utilisateur (str ou int)
            
        Returns:
            Données de l'utilisateur ou None si non trouvé
        """
        try:
            # Vérification du cache d'abord
            cache_key = f"user_data:{user_id}"
            if self.cache_manager:
                cached_user = self.cache_manager.get(cache_key)
                if cached_user:

                    return cached_user

            # Requête avec paramètre préparé (plus sûr contre l'injection SQL)
            query = """
                SELECT 
                    id as user_id,
                    name as username,
                    biography as bio,
                    "nbFollowers" as followers_count,
                    "nbFollowings" as following_count,
                    "nbPublications" as posts_count,
                    category,
                    "externalUrl" as external_url,
                    "profileUrl" as profile_url,
                    "instagramId" as instagram_id,
                    "facebookId" as facebook_id,
                    "createdAt" as created_at,
                    "updatedAt" as updated_at,
                    enable,
                    "hasInfo" as has_info,
                    "hasFollowerProcess" as has_follower_process,
                    "hasFollowingProcess" as has_following_process,
                    "maxIdFollower" as max_id_follower,
                    "maxIdFollowing" as max_id_following,
                    json
                FROM public."user"
                WHERE id = %s AND enable = %s
            """

            # Utilisation de paramètres préparés
            users = self.load_from_database(query, params=(user_id, True))
            user = users[0] if users else None

            if user and self.cache_manager:
                self.cache_manager.set(cache_key, user, ttl=self.config.cache_ttl_seconds)


            return user

        except Exception as e:
            self.log_error(f"Erreur chargement utilisateur {user_id}: {e}")
    



    def _load_from_postgresql(self, query: str, db_config: Dict, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """Charge depuis PostgreSQL"""
        try:
            conn = psycopg2.connect(
                host=db_config['host'],
                port=db_config['port'],
                database=db_config['database'],
                user=db_config['username'],
                password=db_config['password'],
                connect_timeout=self.config.timeout_seconds
            )

            with conn.cursor(cursor_factory=RealDictCursor) as cursor:

                cursor.execute(query, params or ())
                results = cursor.fetchall()
                datas = [dict(row) for row in results]

            conn.close()

            return datas

        except Exception as e:
            self.log_error(f"Erreur PostgreSQL: {e}")
            raise


    def _load_from_sqlite(self, query: str, db_config: Dict, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """Charge depuis SQLite"""
        try:
            db_path = db_config.get('sqlite_path', db_config.get('database', 'instagram.db'))
            conn = sqlite3.connect(db_path, timeout=self.config.timeout_seconds)
            conn.row_factory = sqlite3.Row

            with conn:
                cursor = conn.execute(query, params or ())
                results = cursor.fetchall()
                datas = [dict(row) for row in results]

            conn.close()

            return datas

        except Exception as e:
            self.log_error(f"Erreur SQLite: {e}")
            raise

    def load_from_database(self, query: str, db_config: Optional[Dict] = None, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """
        Charge les données depuis une base de données

        Args:
            query: Requête SQL
            db_config: Configuration de la base de données
            params: Paramètres pour la requête préparée

        Returns:
            Liste des utilisateurs Instagram
        """
        try:

            
            db_config = db_config or self.config.database.__dict__
            
            if db_config.get('type') == 'postgresql':
                return self._load_from_postgresql(query, db_config, params)
            elif db_config.get('type') == 'sqlite':
                return self._load_from_sqlite(query, db_config, params)
            else:
                raise ValueError(f"Type de base de données non supporté: {db_config.get('type')}")

        except Exception as e:
            self.log_error(f"Erreur lors du chargement depuis la DB: {e}")
            raise
