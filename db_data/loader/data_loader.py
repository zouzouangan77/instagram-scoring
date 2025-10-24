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
