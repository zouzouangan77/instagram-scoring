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
import os

# Import de la configuration centralisée
try:
    from database import get_database_config
    HAS_CENTRALIZED_CONFIG = True
except ImportError:
    HAS_CENTRALIZED_CONFIG = False
    logging.warning("Configuration centralisée non disponible, utilisation des variables d'environnement")


@dataclass
class DatabaseConfig:
    """Configuration pour la connexion à la base de données."""
    type: str = 'postgresql'
    host: str = 'localhost'
    port: int = 5434
    database: str = 'instagram_scoring'
    username: str = 'postgres'
    password: str = 'postgres'
    sqlite_path: str = 'instagram.db'
    
    @classmethod
    def from_env(cls):
        """
        Crée une configuration depuis les variables d'environnement.
        Utilise la config centralisée si disponible.
        """
        if HAS_CENTRALIZED_CONFIG:
            config_dict = get_database_config()
            # ✅ CORRECTION: S'assurer que tous les champs requis sont présents
            return cls(
                type=config_dict.get('type', 'postgresql'),
                host=config_dict.get('host', 'localhost'),
                port=config_dict.get('port', 5434),
                database=config_dict.get('database', 'instagram_scoring'),
                username=config_dict.get('username', 'postgres'),
                password=config_dict.get('password', 'postgres'),
                sqlite_path=config_dict.get('sqlite_path', 'instagram.db')
            )
        else:
            return cls(
                type=os.environ.get('DB_TYPE', 'postgresql'),
                host=os.environ.get('DB_HOST', 'localhost'),
                port=int(os.environ.get('DB_PORT', 5434)),
                database=os.environ.get('DB_NAME', 'instagram_scoring'),
                username=os.environ.get('DB_USER', 'postgres'),
                password=os.environ.get('DB_PASSWORD', 'postgres'),
                sqlite_path=os.environ.get('SQLITE_PATH', 'instagram.db')
            )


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
            self.database = DatabaseConfig.from_env()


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

       # ✅ CORRECTION: Gérer le cas où cache_manager est une fonction
        if cache_manager is not None:
            # Si c'est une fonction, l'appeler pour obtenir l'instance
            if callable(cache_manager):
                self.cache_manager = cache_manager()
            else:
                self.cache_manager = cache_manager
        else:
            self.cache_manager = None

        # Logger
        self.logger = logger or self._setup_logger()

        # État interne
        self._last_query_time = None
        self._connection_pool = {}

        # ✅ LOG DIAGNOSTIQUE: Afficher la config utilisée
        self.log_info(
            f"InstagramDataLoader initialisé - "
            f"DB: {self.config.database.database}@{self.config.database.host}:{self.config.database.port} "
            f"User: {self.config.database.username}"
        )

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

    def _load_from_postgresql(self, query: str, db_config: Dict, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """Charge depuis PostgreSQL avec autocommit (multi-worker safe)"""
        conn = None
        try:
            self.log_info(
                f"Connexion PostgreSQL - "
                f"Host: {db_config['host']}:{db_config['port']} "
                f"DB: {db_config['database']} "
                f"User: {db_config['username']}"
            )
            
            conn = psycopg2.connect(
                host=db_config['host'],
                port=db_config['port'],
                database=db_config['database'],
                user=db_config['username'],
                password=db_config['password'],
                connect_timeout=self.config.timeout_seconds,
            )
            
            # ✅ AUTOCOMMIT - Essentiel pour l'architecture multi-worker
            conn.autocommit = True

            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params or ())
                
                # Récupérer les résultats si disponibles
                if cursor.description:
                    results = cursor.fetchall()
                    datas = [dict(row) for row in results]
                else:
                    datas = []

            self.log_info(f"✅ Requête réussie - {len(datas)} résultats")
            return datas

        except Exception as e:
            self.log_error(f"❌ Erreur PostgreSQL: {e}")
            raise
        finally:
            if conn:
                conn.close()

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
            db_config: Configuration de la base de données (si None, utilise self.config.database)
            params: Paramètres pour la requête préparée

        Returns:
            Liste des utilisateurs Instagram
        """
        try:
            # ✅ CORRECTION: Utiliser la config correctement
            if db_config is None:
                db_config = {
                    'type': self.config.database.type,
                    'host': self.config.database.host,
                    'port': self.config.database.port,
                    'database': self.config.database.database,
                    'username': self.config.database.username,
                    'password': self.config.database.password,
                    'sqlite_path': self.config.database.sqlite_path
                }

            if db_config.get('type') == 'postgresql':
                return self._load_from_postgresql(query, db_config, params)
            elif db_config.get('type') == 'sqlite':
                return self._load_from_sqlite(query, db_config, params)
            else:
                raise ValueError(f"Type de base de données non supporté: {db_config.get('type')}")

        except Exception as e:
            self.log_error(f"Erreur lors du chargement depuis la DB: {e}")
            raise