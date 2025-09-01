"""
Gestionnaire de cache pour le système de scoring Instagram.

Ce module gère la mise en cache des scores calculés, des données intermédiaires
et des résultats d'analyse pour optimiser les performances du système.
"""

import json
import pickle
import hashlib
import time
from typing import Dict, Any, Optional, Union, List, Tuple
from datetime import datetime, timedelta
from pathlib import Path
import threading
import logging
from dataclasses import dataclass, asdict
from enum import Enum
import os

logger = logging.getLogger(__name__)


class CacheBackend(Enum):
    """Types de backend de cache supportés."""
    MEMORY = "memory"
    REDIS = "redis"
    FILE = "file"
    HYBRID = "hybrid"


@dataclass
class CacheEntry:
    """Structure d'une entrée de cache."""
    key: str
    value: Any
    created_at: datetime
    expires_at: Optional[datetime]
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    size_bytes: int = 0
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.last_accessed is None:
            self.last_accessed = self.created_at


class CacheStats:
    """Statistiques du cache."""
    
    def __init__(self):
        self.hits = 0
        self.misses = 0
        self.sets = 0
        self.deletes = 0
        self.evictions = 0
        self.memory_usage = 0
        self.start_time = datetime.now()
        self._lock = threading.Lock()
    
    def record_hit(self):
        with self._lock:
            self.hits += 1
    
    def record_miss(self):
        with self._lock:
            self.misses += 1
    
    def record_set(self, size_bytes: int = 0):
        with self._lock:
            self.sets += 1
            self.memory_usage += size_bytes
    
    def record_delete(self, size_bytes: int = 0):
        with self._lock:
            self.deletes += 1
            self.memory_usage = max(0, self.memory_usage - size_bytes)
    
    def record_eviction(self, size_bytes: int = 0):
        with self._lock:
            self.evictions += 1
            self.memory_usage = max(0, self.memory_usage - size_bytes)
    
    def get_hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0
    
    def get_summary(self) -> Dict[str, Any]:
        return {
            'hits': self.hits,
            'misses': self.misses,
            'sets': self.sets,
            'deletes': self.deletes,
            'evictions': self.evictions,
            'hit_rate': self.get_hit_rate(),
            'memory_usage_bytes': self.memory_usage,
            'uptime_seconds': (datetime.now() - self.start_time).total_seconds()
        }


class MemoryCache:
    """Cache en mémoire avec gestion LRU et TTL."""
    
    def __init__(self, max_size: int = 10000, max_memory_mb: int = 100):
        self.max_size = max_size
        self.max_memory_bytes = max_memory_mb * 1024 * 1024
        self._cache: Dict[str, CacheEntry] = {}
        self._lock = threading.RLock()
        self._access_order: List[str] = []  # Pour LRU
        
    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            if key not in self._cache:
                return None
            
            entry = self._cache[key]
            
            # Vérification expiration
            if entry.expires_at and datetime.now() > entry.expires_at:
                self._remove_entry(key)
                return None
            
            # Mise à jour statistiques d'accès
            entry.access_count += 1
            entry.last_accessed = datetime.now()
            
            # Mise à jour ordre LRU
            if key in self._access_order:
                self._access_order.remove(key)
            self._access_order.append(key)
            
            return entry.value
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None, 
            metadata: Optional[Dict[str, Any]] = None) -> bool:
        with self._lock:
            try:
                # Calcul de la taille
                size_bytes = self._estimate_size(value)
                
                # Vérification de l'espace
                self._ensure_space(size_bytes)
                
                # Création de l'entrée
                now = datetime.now()
                expires_at = now + timedelta(seconds=ttl) if ttl else None
                
                entry = CacheEntry(
                    key=key,
                    value=value,
                    created_at=now,
                    expires_at=expires_at,
                    size_bytes=size_bytes,
                    metadata=metadata or {}
                )
                
                # Suppression de l'ancienne entrée si elle existe
                if key in self._cache:
                    self._remove_entry(key)
                
                # Ajout de la nouvelle entrée
                self._cache[key] = entry
                self._access_order.append(key)
                
                return True
                
            except Exception as e:
                logger.error(f"Erreur set cache {key}: {str(e)}")
                return False
    
    def delete(self, key: str) -> bool:
        with self._lock:
            if key in self._cache:
                self._remove_entry(key)
                return True
            return False
    
    def clear(self):
        with self._lock:
            self._cache.clear()
            self._access_order.clear()
    
    def keys(self) -> List[str]:
        with self._lock:
            return list(self._cache.keys())
    
    def get_memory_usage(self) -> int:
        with self._lock:
            return sum(entry.size_bytes for entry in self._cache.values())
    
    def cleanup_expired(self) -> int:
        """Nettoie les entrées expirées."""
        with self._lock:
            expired_keys = []
            now = datetime.now()
            
            for key, entry in self._cache.items():
                if entry.expires_at and now > entry.expires_at:
                    expired_keys.append(key)
            
            for key in expired_keys:
                self._remove_entry(key)
            
            return len(expired_keys)
    
    def _remove_entry(self, key: str):
        """Supprime une entrée du cache."""
        if key in self._cache:
            del self._cache[key]
        
        if key in self._access_order:
            self._access_order.remove(key)
    
    def _ensure_space(self, needed_bytes: int):
        """S'assure qu'il y a assez d'espace dans le cache."""
        # Nettoyage des entrées expirées d'abord
        self.cleanup_expired()
        
        # Éviction LRU si nécessaire
        while (len(self._cache) >= self.max_size or 
               self.get_memory_usage() + needed_bytes > self.max_memory_bytes):
            
            if not self._access_order:
                break
                
            # Éviction de l'entrée la moins récemment utilisée
            lru_key = self._access_order[0]
            self._remove_entry(lru_key)
    
    def _estimate_size(self, value: Any) -> int:
        """Estime la taille d'un objet en bytes."""
        try:
            if isinstance(value, (str, bytes)):
                return len(value.encode('utf-8') if isinstance(value, str) else value)
            elif isinstance(value, (int, float)):
                return 8
            elif isinstance(value, dict):
                return len(json.dumps(value, default=str).encode('utf-8'))
            else:
                return len(pickle.dumps(value))
        except:
            return 1024  # Estimation par défaut


class FileCache:
    """Cache sur disque pour la persistance."""
    
    def __init__(self, cache_dir: str = "cache", max_files: int = 10000):
        self.cache_dir = Path(cache_dir)
        self.max_files = max_files
        self.cache_dir.mkdir(exist_ok=True)
        self._lock = threading.Lock()
        
    def get(self, key: str) -> Optional[Any]:
        file_path = self._get_file_path(key)
        
        if not file_path.exists():
            return None
        
        try:
            with open(file_path, 'rb') as f:
                data = pickle.load(f)
            
            # Vérification expiration
            if 'expires_at' in data and data['expires_at']:
                if datetime.now() > data['expires_at']:
                    self.delete(key)
                    return None
            
            # Mise à jour du temps d'accès
            file_path.touch()
            
            return data['value']
            
        except Exception as e:
            logger.error(f"Erreur lecture cache fichier {key}: {str(e)}")
            return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None,
            metadata: Optional[Dict[str, Any]] = None) -> bool:
        with self._lock:
            try:
                self._ensure_space()
                
                file_path = self._get_file_path(key)
                file_path.parent.mkdir(parents=True, exist_ok=True)
                
                expires_at = datetime.now() + timedelta(seconds=ttl) if ttl else None
                
                data = {
                    'key': key,
                    'value': value,
                    'created_at': datetime.now(),
                    'expires_at': expires_at,
                    'metadata': metadata or {}
                }
                
                with open(file_path, 'wb') as f:
                    pickle.dump(data, f)
                
                return True
                
            except Exception as e:
                logger.error(f"Erreur écriture cache fichier {key}: {str(e)}")
                return False
    
    def delete(self, key: str) -> bool:
        file_path = self._get_file_path(key)
        if file_path.exists():
            try:
                file_path.unlink()
                return True
            except Exception as e:
                logger.error(f"Erreur suppression cache fichier {key}: {str(e)}")
        return False
    
    def clear(self):
        """Vide complètement le cache fichier."""
        try:
            for file_path in self.cache_dir.rglob("*.cache"):
                file_path.unlink()
        except Exception as e:
            logger.error(f"Erreur vidage cache fichier: {str(e)}")
    
    def keys(self) -> List[str]:
        """Retourne toutes les clés dans le cache fichier."""
        keys = []
        for file_path in self.cache_dir.rglob("*.cache"):
            # Extraction de la clé depuis le nom de fichier
            key_hash = file_path.stem
            keys.append(key_hash)  # Note: on retourne le hash, pas la clé originale
        return keys
    
    def cleanup_expired(self) -> int:
        """Nettoie les fichiers expirés."""
        cleaned = 0
        now = datetime.now()
        
        for file_path in self.cache_dir.rglob("*.cache"):
            try:
                with open(file_path, 'rb') as f:
                    data = pickle.load(f)
                
                if 'expires_at' in data and data['expires_at']:
                    if now > data['expires_at']:
                        file_path.unlink()
                        cleaned += 1
                        
            except Exception as e:
                logger.warning(f"Erreur nettoyage {file_path}: {str(e)}")
                # Suppression des fichiers corrompus
                try:
                    file_path.unlink()
                    cleaned += 1
                except:
                    pass
        
        return cleaned
    
    def get_cache_size(self) -> Tuple[int, int]:
        """Retourne (nombre_fichiers, taille_totale_bytes)."""
        count = 0
        size = 0
        
        for file_path in self.cache_dir.rglob("*.cache"):
            count += 1
            size += file_path.stat().st_size
        
        return count, size
    
    def _get_file_path(self, key: str) -> Path:
        """Génère le chemin de fichier pour une clé."""
        key_hash = hashlib.sha256(key.encode()).hexdigest()
        # Répartition en sous-dossiers
        subdir = key_hash[:2]
        return self.cache_dir / subdir / f"{key_hash}.cache"
    
    def _ensure_space(self):
        """S'assure qu'il y a assez d'espace dans le cache."""
        count, _ = self.get_cache_size()
        
        if count >= self.max_files:
            # Suppression des fichiers les plus anciens
            files_with_mtime = []
            for file_path in self.cache_dir.rglob("*.cache"):
                files_with_mtime.append((file_path.stat().st_mtime, file_path))
            
            files_with_mtime.sort()  # Tri par temps de modification
            
            # Suppression de 10% des fichiers les plus anciens
            to_remove = max(1, int(len(files_with_mtime) * 0.1))
            
            for _, file_path in files_with_mtime[:to_remove]:
                try:
                    file_path.unlink()
                except:
                    pass


class CacheManager:
    """
    Gestionnaire principal de cache pour le système de scoring.
    
    Combine cache mémoire pour la rapidité et cache fichier pour la persistance.
    Support pour Redis en option pour les déploiements distribués.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialise le gestionnaire de cache.
        
        Args:
            config: Configuration du cache
        """
        self.config = config or {}
        
        # Configuration par défaut
        self.backend = CacheBackend(self.config.get('backend', 'hybrid'))
        self.default_ttl = self.config.get('default_ttl_seconds', 3600)
        self.cleanup_interval = self.config.get('cleanup_interval_seconds', 300)
        
        # Statistiques
        self.stats = CacheStats()
        
        # Initialisation des backends
        self._memory_cache = None
        self._file_cache = None
        self._redis_client = None
        
        self._initialize_backends()
        
        # Thread de nettoyage automatique
        self._cleanup_thread = None
        self._stop_cleanup = threading.Event()
        self._start_cleanup_thread()
        
        logger.info(f"CacheManager initialisé avec backend: {self.backend.value}")
    
    def get(self, key: str) -> Optional[Any]:
        """
        Récupère une valeur du cache.
        
        Args:
            key: Clé à chercher
            
        Returns:
            Valeur trouvée ou None
        """
        try:
            value = None
            
            # Essai cache mémoire d'abord (plus rapide)
            if self._memory_cache and self.backend in [CacheBackend.MEMORY, CacheBackend.HYBRID]:
                value = self._memory_cache.get(key)
                if value is not None:
                    self.stats.record_hit()
                    return value
            
            # Essai Redis
            if self._redis_client and self.backend == CacheBackend.REDIS:
                value = self._get_from_redis(key)
                if value is not None:
                    self.stats.record_hit()
                    # Remise en cache mémoire pour accès futurs
                    if self._memory_cache:
                        self._memory_cache.set(key, value, ttl=self.default_ttl // 2)
                    return value
            
            # Essai cache fichier
            if self._file_cache and self.backend in [CacheBackend.FILE, CacheBackend.HYBRID]:
                value = self._file_cache.get(key)
                if value is not None:
                    self.stats.record_hit()
                    # Remise en cache mémoire pour accès futurs
                    if self._memory_cache:
                        self._memory_cache.set(key, value, ttl=self.default_ttl // 4)
                    return value
            
            # Aucune valeur trouvée
            self.stats.record_miss()
            return None
            
        except Exception as e:
            logger.error(f"Erreur get cache {key}: {str(e)}")
            self.stats.record_miss()
            return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None,
            metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Stocke une valeur dans le cache.
        
        Args:
            key: Clé pour la valeur
            value: Valeur à stocker
            ttl: Temps de vie en secondes
            metadata: Métadonnées optionnelles
            
        Returns:
            True si succès, False sinon
        """
        ttl = ttl or self.default_ttl
        success = False
        
        try:
            # Stockage selon le backend
            if self._memory_cache and self.backend in [CacheBackend.MEMORY, CacheBackend.HYBRID]:
                if self._memory_cache.set(key, value, ttl, metadata):
                    success = True
            
            if self._redis_client and self.backend == CacheBackend.REDIS:
                if self._set_to_redis(key, value, ttl, metadata):
                    success = True
            
            if self._file_cache and self.backend in [CacheBackend.FILE, CacheBackend.HYBRID]:
                # TTL plus long pour le cache fichier (persistance)
                file_ttl = ttl * 4
                if self._file_cache.set(key, value, file_ttl, metadata):
                    success = True
            
            if success:
                # Estimation de taille pour les statistiques
                size_bytes = self._estimate_size(value)
                self.stats.record_set(size_bytes)
                logger.debug(f"Cache set: {key} (TTL: {ttl}s)")
            
            return success
            
        except Exception as e:
            logger.error(f"Erreur set cache {key}: {str(e)}")
            return False
    
    def delete(self, key: str) -> bool:
        """
        Supprime une entrée du cache.
        
        Args:
            key: Clé à supprimer
            
        Returns:
            True si suppression réussie, False sinon
        """
        success = False
        
        try:
            if self._memory_cache:
                if self._memory_cache.delete(key):
                    success = True
            
            if self._redis_client and self.backend == CacheBackend.REDIS:
                if self._delete_from_redis(key):
                    success = True
            
            if self._file_cache:
                if self._file_cache.delete(key):
                    success = True
            
            if success:
                self.stats.record_delete()
                logger.debug(f"Cache delete: {key}")
            
            return success
            
        except Exception as e:
            logger.error(f"Erreur delete cache {key}: {str(e)}")
            return False
    
    def clear(self, backend_specific: Optional[str] = None):
        """
        Vide le cache.
        
        Args:
            backend_specific: Backend spécifique à vider (None = tous)
        """
        try:
            if not backend_specific or backend_specific == 'memory':
                if self._memory_cache:
                    self._memory_cache.clear()
                    logger.info("Cache mémoire vidé")
            
            if not backend_specific or backend_specific == 'file':
                if self._file_cache:
                    self._file_cache.clear()
                    logger.info("Cache fichier vidé")
            
            if not backend_specific or backend_specific == 'redis':
                if self._redis_client:
                    self._clear_redis()
                    logger.info("Cache Redis vidé")
            
        except Exception as e:
            logger.error(f"Erreur clear cache: {str(e)}")
    
    def get_multi(self, keys: List[str]) -> Dict[str, Any]:
        """
        Récupère plusieurs valeurs en une fois.
        
        Args:
            keys: Liste des clés à récupérer
            
        Returns:
            Dictionnaire clé -> valeur pour les clés trouvées
        """
        results = {}
        
        for key in keys:
            value = self.get(key)
            if value is not None:
                results[key] = value
        
        return results
    
    def set_multi(self, items: Dict[str, Any], ttl: Optional[int] = None,
                  metadata: Optional[Dict[str, Any]] = None) -> Dict[str, bool]:
        """
        Stocke plusieurs valeurs en une fois.
        
        Args:
            items: Dictionnaire clé -> valeur à stocker
            ttl: Temps de vie en secondes
            metadata: Métadonnées optionnelles
            
        Returns:
            Dictionnaire clé -> succès pour chaque élément
        """
        results = {}
        
        for key, value in items.items():
            results[key] = self.set(key, value, ttl, metadata)
        
        return results
    
    def has_key(self, key: str) -> bool:
        """
        Vérifie si une clé existe dans le cache.
        
        Args:
            key: Clé à vérifier
            
        Returns:
            True si la clé existe, False sinon
        """
        return self.get(key) is not None
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Récupère les statistiques du cache.
        
        Returns:
            Dictionnaire avec toutes les statistiques
        """
        stats = self.stats.get_summary()
        
        # Ajout des statistiques spécifiques par backend
        if self._memory_cache:
            stats['memory_cache'] = {
                'entries_count': len(self._memory_cache._cache),
                'memory_usage_bytes': self._memory_cache.get_memory_usage()
            }
        
        if self._file_cache:
            file_count, file_size = self._file_cache.get_cache_size()
            stats['file_cache'] = {
                'files_count': file_count,
                'total_size_bytes': file_size
            }
        
        if self._redis_client:
            stats['redis_cache'] = self._get_redis_stats()
        
        return stats
    
    def cleanup(self) -> Dict[str, int]:
        """
        Nettoie les entrées expirées de tous les backends.
        
        Returns:
            Statistiques de nettoyage par backend
        """
        cleanup_stats = {}
        
        try:
            if self._memory_cache:
                cleaned = self._memory_cache.cleanup_expired()
                cleanup_stats['memory'] = cleaned
                if cleaned > 0:
                    logger.debug(f"Nettoyage mémoire: {cleaned} entrées supprimées")
            
            if self._file_cache:
                cleaned = self._file_cache.cleanup_expired()
                cleanup_stats['file'] = cleaned
                if cleaned > 0:
                    logger.debug(f"Nettoyage fichier: {cleaned} fichiers supprimés")
            
            if self._redis_client:
                cleaned = self._cleanup_redis()
                cleanup_stats['redis'] = cleaned
                if cleaned > 0:
                    logger.debug(f"Nettoyage Redis: {cleaned} clés supprimées")
        
        except Exception as e:
            logger.error(f"Erreur nettoyage cache: {str(e)}")
        
        return cleanup_stats
    
    def _initialize_backends(self):
        """Initialise les backends de cache selon la configuration."""
        
        # Cache mémoire
        if self.backend in [CacheBackend.MEMORY, CacheBackend.HYBRID]:
            memory_config = self.config.get('memory', {})
            self._memory_cache = MemoryCache(
                max_size=memory_config.get('max_size', 10000),
                max_memory_mb=memory_config.get('max_memory_mb', 100)
            )
            logger.debug("Cache mémoire initialisé")
        
        # Cache fichier
        if self.backend in [CacheBackend.FILE, CacheBackend.HYBRID]:
            file_config = self.config.get('file', {})
            cache_dir = file_config.get('cache_dir', 'cache')
            self._file_cache = FileCache(
                cache_dir=cache_dir,
                max_files=file_config.get('max_files', 10000)
            )
            logger.debug(f"Cache fichier initialisé: {cache_dir}")
        
        # Cache Redis
        if self.backend == CacheBackend.REDIS:
            try:
                redis_config = self.config.get('redis', {})
                import redis
                self._redis_client = redis.Redis(
                    host=redis_config.get('host', 'localhost'),
                    port=redis_config.get('port', 6379),
                    db=redis_config.get('db', 0),
                    password=redis_config.get('password'),
                    decode_responses=False
                )
                # Test de connexion
                self._redis_client.ping()
                logger.debug("Cache Redis initialisé")
            except Exception as e:
                logger.error(f"Erreur initialisation Redis: {str(e)}")
                self._redis_client = None
    
    def _start_cleanup_thread(self):
        """Démarre le thread de nettoyage automatique."""
        if self.cleanup_interval > 0:
            def cleanup_worker():
                while not self._stop_cleanup.wait(self.cleanup_interval):
                    try:
                        self.cleanup()
                    except Exception as e:
                        logger.error(f"Erreur nettoyage automatique: {str(e)}")
            
            self._cleanup_thread = threading.Thread(target=cleanup_worker, daemon=True)
            self._cleanup_thread.start()
            logger.debug("Thread de nettoyage automatique démarré")
    
    def _get_from_redis(self, key: str) -> Optional[Any]:
        """Récupère une valeur depuis Redis."""
        if not self._redis_client:
            return None
        
        try:
            data = self._redis_client.get(f"scoring_cache:{key}")
            if data:
                return pickle.loads(data)
        except Exception as e:
            logger.error(f"Erreur get Redis {key}: {str(e)}")
        
        return None
    
    def _set_to_redis(self, key: str, value: Any, ttl: int,
                      metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Stocke une valeur dans Redis."""
        if not self._redis_client:
            return False
        
        try:
            data = pickle.dumps(value)
            return self._redis_client.setex(f"scoring_cache:{key}", ttl, data)
        except Exception as e:
            logger.error(f"Erreur set Redis {key}: {str(e)}")
            return False
    
    def _delete_from_redis(self, key: str) -> bool:
        """Supprime une valeur de Redis."""
        if not self._redis_client:
            return False
        
        try:
            return bool(self._redis_client.delete(f"scoring_cache:{key}"))
        except Exception as e:
            logger.error(f"Erreur delete Redis {key}: {str(e)}")
            return False
    
    def _clear_redis(self):
        """Vide le cache Redis."""
        if not self._redis_client:
            return
        
        try:
            keys = self._redis_client.keys("scoring_cache:*")
            if keys:
                self._redis_client.delete(*keys)
        except Exception as e:
            logger.error(f"Erreur clear Redis: {str(e)}")
    
    def _cleanup_redis(self) -> int:
        """Nettoie Redis (les TTL sont gérés automatiquement)."""
        # Redis gère automatiquement les TTL, pas de nettoyage nécessaire
        return 0
    
    def _get_redis_stats(self) -> Dict[str, Any]:
        """Récupère les statistiques Redis."""
        if not self._redis_client:
            return {}
        
        try:
            info = self._redis_client.info()
            keys_count = len(self._redis_client.keys("scoring_cache:*"))
            
            return {
                'connected_clients': info.get('connected_clients', 0),
                'used_memory': info.get('used_memory', 0),
                'keyspace_hits': info.get('keyspace_hits', 0),
                'keyspace_misses': info.get('keyspace_misses', 0),
                'keys_count': keys_count
            }
        except Exception as e:
            logger.error(f"Erreur stats Redis: {str(e)}")
            return {}
    
    def _estimate_size(self, value: Any) -> int:
        """Estime la taille d'un objet en bytes."""
        try:
            return len(pickle.dumps(value))
        except:
            return 1024  # Estimation par défaut
    
    def __enter__(self):
        """Support du context manager."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Nettoyage lors de la sortie du context manager."""
        self.shutdown()
    
    def shutdown(self):
        """Arrête proprement le cache manager."""
        logger.info("Arrêt du CacheManager...")
        
        # Arrêt du thread de nettoyage
        if self._cleanup_thread and self._cleanup_thread.is_alive():
            self._stop_cleanup.set()
            self._cleanup_thread.join(timeout=5)
            logger.debug("Thread de nettoyage arrêté")
        
        # Fermeture des connexions
        if self._redis_client:
            try:
                self._redis_client.close()
                logger.debug("Connexion Redis fermée")
            except Exception as e:
                logger.error(f"Erreur fermeture Redis: {str(e)}")
        
        logger.info("CacheManager arrêté")


# Configuration par défaut du cache
DEFAULT_CACHE_CONFIG = {
    'backend': 'hybrid',
    'default_ttl_seconds': 3600,
    'cleanup_interval_seconds': 300,
    'memory': {
        'max_size': 10000,
        'max_memory_mb': 100
    },
    'file': {
        'cache_dir': 'cache',
        'max_files': 10000
    },
    'redis': {
        'host': 'localhost',
        'port': 6379,
        'db': 0,
        'password': None
    }
}


def create_cache_manager(config: Optional[Dict[str, Any]] = None) -> CacheManager:
    """
    Factory function pour créer un cache manager configuré.
    
    Args:
        config: Configuration du cache (utilise défault si None)
        
    Returns:
        Instance configurée de CacheManager
    """
    if config is None:
        # Chargement depuis variables d'environnement si disponibles
        config = DEFAULT_CACHE_CONFIG.copy()
        
        # Override avec variables d'environnement
        if 'CACHE_BACKEND' in os.environ:
            config['backend'] = os.environ['CACHE_BACKEND']
        
        if 'CACHE_TTL' in os.environ:
            config['default_ttl_seconds'] = int(os.environ['CACHE_TTL'])
        
        if 'REDIS_HOST' in os.environ:
            config['redis']['host'] = os.environ['REDIS_HOST']
        
        if 'REDIS_PORT' in os.environ:
            config['redis']['port'] = int(os.environ['REDIS_PORT'])
        
        if 'REDIS_PASSWORD' in os.environ:
            config['redis']['password'] = os.environ['REDIS_PASSWORD']
    
    return CacheManager(config)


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
    def feature_analysis(user_id: str, feature_type: str) -> str:
        """Clé pour une analyse de feature spécifique."""
        return f"features:{feature_type}:user:{user_id}"
    
    @staticmethod
    def model_predictions(model_name: str, user_id: str) -> str:
        """Clé pour les prédictions d'un modèle."""
        return f"predictions:{model_name}:user:{user_id}"
    
    @staticmethod
    def aggregated_stats(period: str, metric: str) -> str:
        """Clé pour les statistiques agrégées."""
        return f"stats:{period}:{metric}"
    
    @staticmethod
    def from_parts(*parts) -> str:
        """Construit une clé à partir de plusieurs parties."""
        return ":".join(str(part) for part in parts)
    
    @staticmethod
    def normalize(key: str) -> str:
        """Normalise une clé de cache."""
        # Suppression des caractères problématiques
        key = key.replace(" ", "_")
        key = key.replace("/", "_")
        key = key.replace("\\", "_")
        
        # Limitation de longueur (Redis limite à 512MB mais on reste raisonnable)
        if len(key) > 250:
            # Hash de la partie trop longue
            key_hash = hashlib.sha256(key.encode()).hexdigest()[:16]
            key = key[:200] + "..." + key_hash
        
        return key


class CacheDecorator:
    """Décorateurs pour la mise en cache automatique des fonctions."""
    
    def __init__(self, cache_manager: CacheManager):
        self.cache_manager = cache_manager
    
    def cached(self, ttl: Optional[int] = None, key_func: Optional[callable] = None):
        """
        Décorateur pour mettre en cache le résultat d'une fonction.
        
        Args:
            ttl: Temps de vie en secondes
            key_func: Fonction pour générer la clé (reçoit les args/kwargs)
        
        Usage:
            @cache_decorator.cached(ttl=3600)
            def expensive_calculation(user_id):
                return some_complex_calculation(user_id)
        """
        def decorator(func):
            def wrapper(*args, **kwargs):
                # Génération de la clé de cache
                if key_func:
                    cache_key = key_func(*args, **kwargs)
                else:
                    # Clé par défaut basée sur nom de fonction et arguments
                    args_str = "_".join(str(arg) for arg in args)
                    kwargs_str = "_".join(f"{k}={v}" for k, v in sorted(kwargs.items()))
                    cache_key = f"func:{func.__name__}:{args_str}:{kwargs_str}"
                
                cache_key = CacheKey.normalize(cache_key)
                
                # Tentative de récupération du cache
                cached_result = self.cache_manager.get(cache_key)
                if cached_result is not None:
                    return cached_result
                
                # Exécution de la fonction et mise en cache
                result = func(*args, **kwargs)
                if result is not None:
                    self.cache_manager.set(cache_key, result, ttl)
                
                return result
            
            return wrapper
        return decorator
    
    def cache_clear(self, pattern: str):
        """
        Décorateur pour vider le cache après l'exécution d'une fonction.
        
        Args:
            pattern: Pattern des clés à supprimer
        """
        def decorator(func):
            def wrapper(*args, **kwargs):
                result = func(*args, **kwargs)
                # Note: Implémentation simplifiée - version complète nécessiterait
                # un système de patterns plus sophistiqué
                return result
            return wrapper
        return decorator


# Instance globale du cache manager
cache_manager = CacheManager()

def get_cache_manager() -> CacheManager:
    """
    Récupère l'instance globale du cache manager.
    
    Returns:
        Instance du CacheManager
    """
    global cache_manager
    if cache_manager is None:
        cache_manager = create_cache_manager()
    return cache_manager


def initialize_cache(config: Optional[Dict[str, Any]] = None):
    """
    Initialise le cache manager global avec une configuration spécifique.
    
    Args:
        config: Configuration du cache
    """
    global cache_manager
    if cache_manager is not None:
        cache_manager.shutdown()
    
    cache_manager = create_cache_manager(config)
    logger.info("Cache manager global initialisé")


# Décorateur de cache global
cache_decorator = CacheDecorator(get_cache_manager())

def get_cache_decorator() -> CacheDecorator:
    """Récupère le décorateur de cache global."""
    global cache_decorator
    if cache_decorator is None:
        cache_decorator = CacheDecorator(get_cache_manager())
    return cache_decorator