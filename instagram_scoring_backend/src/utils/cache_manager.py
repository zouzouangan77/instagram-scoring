"""
Gestionnaire de cache REDIS ONLY pour le système de scoring Instagram.
Version optimisée : pas de cache mémoire/fichier local.
"""

import json
import pickle
import hashlib
import time
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import threading
import logging
from dataclasses import dataclass
import os

logger = logging.getLogger(__name__)


@dataclass
class CacheStats:
    """Statistiques du cache."""
    
    def __init__(self):
        self.hits = 0
        self.misses = 0
        self.sets = 0
        self.deletes = 0
        self.start_time = datetime.now()
        self._lock = threading.Lock()
    
    def record_hit(self):
        with self._lock:
            self.hits += 1
    
    def record_miss(self):
        with self._lock:
            self.misses += 1
    
    def record_set(self):
        with self._lock:
            self.sets += 1
    
    def record_delete(self):
        with self._lock:
            self.deletes += 1
    
    def get_hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0
    
    def get_summary(self) -> Dict[str, Any]:
        return {
            'hits': self.hits,
            'misses': self.misses,
            'sets': self.sets,
            'deletes': self.deletes,
            'hit_rate': self.get_hit_rate(),
            'uptime_seconds': (datetime.now() - self.start_time).total_seconds()
        }


class CacheManager:
    """
    Gestionnaire de cache REDIS ONLY pour le système de scoring.
    
    ✅ Pas de cache mémoire locale
    ✅ Pas de cache fichier
    ✅ 100% Redis externalisé
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialise le gestionnaire de cache Redis.
        
        Args:
            config: Configuration du cache (Redis uniquement)
        """
        self.config = config or self._get_default_config()
        
        # Configuration
        self.default_ttl = self.config.get('default_ttl_seconds', 3600)
        
        # Statistiques
        self.stats = CacheStats()
        
        # Client Redis
        self._redis_client = None
        self._initialize_redis()
        
        logger.info("✅ CacheManager initialisé (Redis ONLY)")
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Configuration par défaut depuis variables d'environnement."""
        return {
            'default_ttl_seconds': int(os.getenv('CACHE_TTL', '3600')),
            'redis': {
                'host': os.getenv('REDIS_HOST', 'redis'),
                'port': int(os.getenv('REDIS_PORT', '6379')),
                'db': int(os.getenv('REDIS_DB', '0')),
                'password': os.getenv('REDIS_PASSWORD'),
                'decode_responses': False,
                'socket_connect_timeout': 5,
                'socket_timeout': 5,
                'retry_on_timeout': True,
                'health_check_interval': 30
            }
        }
    
    def _initialize_redis(self):
        """Initialise la connexion Redis."""
        try:
            import redis
            redis_config = self.config['redis']
            
            self._redis_client = redis.Redis(
                host=redis_config['host'],
                port=redis_config['port'],
                db=redis_config['db'],
                password=redis_config.get('password'),
                decode_responses=redis_config.get('decode_responses', False),
                socket_connect_timeout=redis_config.get('socket_connect_timeout', 5),
                socket_timeout=redis_config.get('socket_timeout', 5),
                retry_on_timeout=redis_config.get('retry_on_timeout', True),
                health_check_interval=redis_config.get('health_check_interval', 30)
            )
            
            # Test de connexion
            self._redis_client.ping()
            logger.info(f"✅ Redis connecté: {redis_config['host']}:{redis_config['port']}")
            
        except ImportError:
            logger.error("❌ Module 'redis' non installé: pip install redis")
            raise
        except Exception as e:
            logger.error(f"❌ Erreur connexion Redis: {str(e)}")
            raise
    
    def get(self, key: str) -> Optional[Any]:
        """
        Récupère une valeur depuis Redis.
        
        Args:
            key: Clé à chercher
            
        Returns:
            Valeur trouvée ou None
        """
        if not self._redis_client:
            logger.error("❌ Redis non disponible")
            self.stats.record_miss()
            return None
        
        try:
            full_key = f"scoring_cache:{key}"
            data = self._redis_client.get(full_key)
            
            if data:
                self.stats.record_hit()
                return pickle.loads(data)
            
            self.stats.record_miss()
            return None
            
        except Exception as e:
            logger.error(f"❌ Erreur Redis GET {key}: {str(e)}")
            self.stats.record_miss()
            return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        Stocke une valeur dans Redis.
        
        Args:
            key: Clé pour la valeur
            value: Valeur à stocker
            ttl: Temps de vie en secondes
            
        Returns:
            True si succès, False sinon
        """
        if not self._redis_client:
            logger.error("❌ Redis non disponible")
            return False
        
        ttl = ttl or self.default_ttl
        
        try:
            full_key = f"scoring_cache:{key}"
            data = pickle.dumps(value)
            
            result = self._redis_client.setex(full_key, ttl, data)
            
            if result:
                self.stats.record_set()
                logger.debug(f"✅ Cache SET: {key} (TTL: {ttl}s)")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"❌ Erreur Redis SET {key}: {str(e)}")
            return False
    
    def delete(self, key: str) -> bool:
        """
        Supprime une entrée du cache.
        
        Args:
            key: Clé à supprimer
            
        Returns:
            True si suppression réussie
        """
        if not self._redis_client:
            return False
        
        try:
            full_key = f"scoring_cache:{key}"
            result = bool(self._redis_client.delete(full_key))
            
            if result:
                self.stats.record_delete()
                logger.debug(f"✅ Cache DELETE: {key}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Erreur Redis DELETE {key}: {str(e)}")
            return False
    
    # Ajoutez ces méthodes à la classe CacheManager

    def sadd(self, key: str, *values: str) -> int:
        """
        Ajoute des éléments à un set Redis.
        
        Args:
            key: Clé du set
            values: Valeurs à ajouter
            
        Returns:
            Nombre d'éléments ajoutés
        """
        if not self._redis_client:
            logger.error("❌ Redis non disponible")
            return 0
        
        try:
            full_key = f"scoring_cache:{key}"
            result = self._redis_client.sadd(full_key, *values)
            logger.debug(f"✅ Redis SADD: {key} (+{result})")
            return result
        except Exception as e:
            logger.error(f"❌ Erreur Redis SADD {key}: {str(e)}")
            return 0


    def smembers(self, key: str) -> set:
        """
        Récupère tous les membres d'un set Redis.
        
        Args:
            key: Clé du set
            
        Returns:
            Set de valeurs (décodées en strings)
        """
        if not self._redis_client:
            logger.error("❌ Redis non disponible")
            return set()
        
        try:
            full_key = f"scoring_cache:{key}"
            members = self._redis_client.smembers(full_key)
            
            # Décoder les bytes en strings si nécessaire
            if members and isinstance(next(iter(members)), bytes):
                members = {m.decode('utf-8') for m in members}
            
            self.stats.record_hit()
            logger.debug(f"✅ Redis SMEMBERS: {key} ({len(members)} items)")
            return members
        except Exception as e:
            logger.error(f"❌ Erreur Redis SMEMBERS {key}: {str(e)}")
            self.stats.record_miss()
            return set()


    def srem(self, key: str, *values: str) -> int:
        """
        Supprime des éléments d'un set Redis.
        
        Args:
            key: Clé du set
            values: Valeurs à supprimer
            
        Returns:
            Nombre d'éléments supprimés
        """
        if not self._redis_client:
            logger.error("❌ Redis non disponible")
            return 0
        
        try:
            full_key = f"scoring_cache:{key}"
            result = self._redis_client.srem(full_key, *values)
            logger.debug(f"✅ Redis SREM: {key} (-{result})")
            return result
        except Exception as e:
            logger.error(f"❌ Erreur Redis SREM {key}: {str(e)}")
            return 0


    def keys(self, pattern: str) -> List[str]:
        """
        Récupère les clés correspondant à un pattern.
        
        Args:
            pattern: Pattern de recherche (ex: "schedule:*")
            
        Returns:
            Liste des clés trouvées
        """
        if not self._redis_client:
            logger.error("❌ Redis non disponible")
            return []
        
        try:
            full_pattern = f"scoring_cache:{pattern}"
            keys = self._redis_client.keys(full_pattern)
            
            # Enlever le prefix et décoder
            result = []
            for key in keys:
                if isinstance(key, bytes):
                    key = key.decode('utf-8')
                # Retirer le prefix "scoring_cache:"
                key = key.replace("scoring_cache:", "")
                result.append(key)
            
            logger.debug(f"✅ Redis KEYS: {pattern} ({len(result)} found)")
            return result
        except Exception as e:
            logger.error(f"❌ Erreur Redis KEYS {pattern}: {str(e)}")
            return []
    
    def clear(self):
        """Vide le cache Redis (toutes les clés scoring_cache:*)."""
        if not self._redis_client:
            return
        
        try:
            keys = self._redis_client.keys("scoring_cache:*")
            if keys:
                self._redis_client.delete(*keys)
                logger.info(f"✅ Cache vidé: {len(keys)} clés supprimées")
            
        except Exception as e:
            logger.error(f"❌ Erreur Redis CLEAR: {str(e)}")
    
    def get_multi(self, keys: List[str]) -> Dict[str, Any]:
        """
        Récupère plusieurs valeurs en une fois.
        
        Args:
            keys: Liste des clés à récupérer
            
        Returns:
            Dictionnaire clé -> valeur pour les clés trouvées
        """
        results = {}
        
        if not self._redis_client or not keys:
            return results
        
        try:
            # Préparer les clés complètes
            full_keys = [f"scoring_cache:{k}" for k in keys]
            
            # Récupération en batch
            values = self._redis_client.mget(full_keys)
            
            # Reconstruction du dictionnaire
            for key, value in zip(keys, values):
                if value:
                    results[key] = pickle.loads(value)
                    self.stats.record_hit()
                else:
                    self.stats.record_miss()
            
            return results
            
        except Exception as e:
            logger.error(f"❌ Erreur Redis MGET: {str(e)}")
            return results
    
    def set_multi(self, items: Dict[str, Any], ttl: Optional[int] = None) -> Dict[str, bool]:
        """
        Stocke plusieurs valeurs en une fois.
        
        Args:
            items: Dictionnaire clé -> valeur à stocker
            ttl: Temps de vie en secondes
            
        Returns:
            Dictionnaire clé -> succès pour chaque élément
        """
        results = {}
        ttl = ttl or self.default_ttl
        
        if not self._redis_client or not items:
            return results
        
        try:
            # Pipeline Redis pour efficacité
            pipe = self._redis_client.pipeline()
            
            for key, value in items.items():
                full_key = f"scoring_cache:{key}"
                data = pickle.dumps(value)
                pipe.setex(full_key, ttl, data)
            
            pipe_results = pipe.execute()
            
            for key, success in zip(items.keys(), pipe_results):
                results[key] = bool(success)
                if success:
                    self.stats.record_set()
            
            logger.debug(f"✅ Cache SET_MULTI: {len(items)} clés")
            return results
            
        except Exception as e:
            logger.error(f"❌ Erreur Redis MSET: {str(e)}")
            return {k: False for k in items.keys()}
    
    def has_key(self, key: str) -> bool:
        """
        Vérifie si une clé existe dans le cache.
        
        Args:
            key: Clé à vérifier
            
        Returns:
            True si la clé existe
        """
        if not self._redis_client:
            return False
        
        try:
            full_key = f"scoring_cache:{key}"
            return bool(self._redis_client.exists(full_key))
        except Exception as e:
            logger.error(f"❌ Erreur Redis EXISTS {key}: {str(e)}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Récupère les statistiques du cache.
        
        Returns:
            Dictionnaire avec toutes les statistiques
        """
        stats = self.stats.get_summary()
        
        if self._redis_client:
            try:
                info = self._redis_client.info()
                keys_count = len(self._redis_client.keys("scoring_cache:*"))
                
                stats['redis'] = {
                    'connected': True,
                    'connected_clients': info.get('connected_clients', 0),
                    'used_memory_human': info.get('used_memory_human', 'N/A'),
                    'used_memory_peak_human': info.get('used_memory_peak_human', 'N/A'),
                    'keyspace_hits': info.get('keyspace_hits', 0),
                    'keyspace_misses': info.get('keyspace_misses', 0),
                    'keys_count': keys_count,
                    'uptime_seconds': info.get('uptime_in_seconds', 0)
                }
            except Exception as e:
                stats['redis'] = {'connected': False, 'error': str(e)}
        else:
            stats['redis'] = {'connected': False}
        
        return stats
    
    def health_check(self) -> Dict[str, Any]:
        """
        Vérifie la santé de la connexion Redis.
        
        Returns:
            Statut de santé
        """
        health = {
            'healthy': False,
            'timestamp': datetime.now().isoformat()
        }
        
        if not self._redis_client:
            health['error'] = 'Redis client not initialized'
            return health
        
        try:
            # Test PING
            response = self._redis_client.ping()
            
            if response:
                health['healthy'] = True
                health['latency_ms'] = self._measure_latency()
                
                # Info Redis
                info = self._redis_client.info()
                health['redis_version'] = info.get('redis_version', 'unknown')
                health['uptime_seconds'] = info.get('uptime_in_seconds', 0)
                health['used_memory_human'] = info.get('used_memory_human', 'N/A')
            
        except Exception as e:
            health['error'] = str(e)
            logger.error(f"❌ Redis health check failed: {str(e)}")
        
        return health
    
    def _measure_latency(self) -> float:
        """Mesure la latence Redis en millisecondes."""
        try:
            start = time.time()
            self._redis_client.ping()
            latency = (time.time() - start) * 1000
            return round(latency, 2)
        except:
            return -1.0
    
    def __enter__(self):
        """Support du context manager."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Nettoyage lors de la sortie du context manager."""
        self.shutdown()
    
    @property
    def redis_client(self):
        """
        Expose le client Redis brut pour un accès direct.
        Utilisé pour éviter pickle quand on veut du JSON.
        """
        return self._redis_client
    
    def shutdown(self):
        """Arrête proprement le cache manager."""
        logger.info("🛑 Arrêt du CacheManager...")
        
        if self._redis_client:
            try:
                self._redis_client.close()
                logger.info("✅ Connexion Redis fermée")
            except Exception as e:
                logger.error(f"❌ Erreur fermeture Redis: {str(e)}")


# ==================== CONFIGURATION PAR DÉFAUT ====================

def create_cache_manager(config: Optional[Dict[str, Any]] = None) -> CacheManager:
    """
    Factory function pour créer un cache manager configuré.
    
    Args:
        config: Configuration du cache (utilise env vars si None)
        
    Returns:
        Instance configurée de CacheManager
    """
    return CacheManager(config)


# ==================== UTILITAIRES CLÉS DE CACHE ====================

class CacheKey:
    """Utilitaires pour la génération de clés de cache standardisées."""
    
    @staticmethod
    def user_scores(user_id: str) -> str:
        """Clé pour tous les scores d'un utilisateur."""
        return f"scores:user:{user_id}"
    
    @staticmethod
    def user_score(user_id: str, scorer_name: str) -> str:
        """Clé pour un score spécifique d'un utilisateur."""
        return f"score:user:{user_id}:{scorer_name}"
    
    @staticmethod
    def user_data(user_id: str) -> str:
        """Clé pour les données brutes d'un utilisateur."""
        return f"data:user:{user_id}"
    
    @staticmethod
    def batch_results(batch_id: str) -> str:
        """Clé pour les résultats d'un batch."""
        return f"batch:results:{batch_id}"
    
    @staticmethod
    def normalize(key: str) -> str:
        """Normalise une clé de cache."""
        # Suppression des caractères problématiques
        key = key.replace(" ", "_").replace("/", "_").replace("\\", "_")
        
        # Limitation de longueur
        if len(key) > 250:
            key_hash = hashlib.sha256(key.encode()).hexdigest()[:16]
            key = key[:200] + "..." + key_hash
        
        return key


# ==================== INSTANCE GLOBALE ====================

cache_manager = None


_cache_manager_instance: Optional[CacheManager] = None
_cache_manager_lock = threading.Lock()


def get_cache_manager() -> CacheManager:
    """
    Récupère l'instance globale du cache manager (lazy initialization).
    
    Returns:
        Instance du CacheManager
    
    Raises:
        RuntimeError: Si Redis n'est pas disponible
    """
    global _cache_manager_instance
    
    if _cache_manager_instance is None:
        with _cache_manager_lock:
            if _cache_manager_instance is None:
                _cache_manager_instance = create_cache_manager()
                logger.info("✅ Cache manager initialisé (lazy)")
    
    return _cache_manager_instance


def initialize_cache(config: Optional[Dict[str, Any]] = None):
    """
    Initialise le cache manager global avec une configuration spécifique.
    
    Args:
        config: Configuration du cache
    """
    global _cache_manager_instance
    
    with _cache_manager_lock:
        if _cache_manager_instance is not None:
            _cache_manager_instance.shutdown()
        
        _cache_manager_instance = create_cache_manager(config)
        logger.info("✅ Cache manager global initialisé")