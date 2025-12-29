"""
Gestionnaire de métriques persistantes avec Redis.

Ce module fournit un système de métriques persistantes qui survit aux redémarrages
et est partagé entre tous les workers Celery.
"""

import logging
import time
import statistics
import threading
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from collections import defaultdict
import os

logger = logging.getLogger(__name__)


class MetricsManager:
    """
    Gestionnaire de métriques avec persistance Redis.
    
    Fonctionnalités:
    - Enregistrement des temps d'exécution
    - Comptage des erreurs
    - Statistiques agrégées (mean, median, p95, etc.)
    - Persistance dans Redis
    - Thread-safe
    """
    
    def __init__(self, redis_client=None, prefix: str = "metrics"):
        """
        Initialise le gestionnaire de métriques.
        
        Args:
            redis_client: Client Redis (créé automatiquement si None)
            prefix: Préfixe pour les clés Redis
        """
        self.prefix = prefix
        self._local_lock = threading.Lock()
        
        # Initialiser Redis
        if redis_client is None:
            self._redis_client = self._create_redis_client()
        else:
            self._redis_client = redis_client
        
        # Buffer local pour réduire les appels Redis
        self._local_buffer = defaultdict(list)
        self._buffer_size = 100
        self._last_flush = time.time()
        self._flush_interval = 10  # secondes
        
        logger.info(f"✅ MetricsManager initialisé (prefix={prefix})")
    
    def _create_redis_client(self):
        try:
            import redis
            
            # 1. Récupérer le password
            redis_password = os.getenv('REDIS_PASSWORD')
            
            # 2. Config de base SANS password
            redis_config = {
                'host': os.getenv('REDIS_HOST', 'redis'),
                'port': int(os.getenv('REDIS_PORT', '6379')),
                'db': int(os.getenv('REDIS_METRICS_DB', '3')),
                'decode_responses': False,
                'socket_connect_timeout': 5,
                'socket_timeout': 5,
                'retry_on_timeout': True
            }
            
            # 3. Ajouter password SEULEMENT s'il existe
            if redis_password and redis_password.strip():
                redis_config['password'] = redis_password
                logger.info("🔐 MetricsManager: Connexion Redis avec authentification")
            else:
                logger.info("🔓 MetricsManager: Connexion Redis SANS authentification")
            
            # 4. Créer et tester
            client = redis.Redis(**redis_config)
            client.ping()
            
            logger.info(f"✅ Redis connecté pour métriques: ...")
            return client
            
        except redis.exceptions.AuthenticationError as e:
            logger.error(f"❌ Erreur authentification Redis métriques: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"❌ Erreur connexion Redis métriques: {str(e)}")
            raise
    
    def record_execution(self, metric_name: str, duration: float):
        """
        Enregistre un temps d'exécution.
        
        Args:
            metric_name: Nom de la métrique (ex: 'religious_execution')
            duration: Durée en secondes
        """
        with self._local_lock:
            self._local_buffer[f"execution:{metric_name}"].append(duration)
            
            # Flush si buffer plein ou intervalle écoulé
            if (len(self._local_buffer[f"execution:{metric_name}"]) >= self._buffer_size or 
                time.time() - self._last_flush > self._flush_interval):
                self._flush_buffer(metric_name)
    
    def increment_error(self, error_type: str, count: int = 1):
        """
        Incrémente un compteur d'erreurs.
        
        Args:
            error_type: Type d'erreur (ex: 'religious_errors')
            count: Nombre à incrémenter
        """
        try:
            key = f"{self.prefix}:errors:{error_type}"
            self._redis_client.incrby(key, count)
            
            # TTL de 7 jours pour les compteurs d'erreurs
            self._redis_client.expire(key, 7 * 24 * 3600)
            
        except Exception as e:
            logger.error(f"❌ Erreur increment_error {error_type}: {str(e)}")
    
    def _flush_buffer(self, metric_name: str):
        """Flush le buffer local vers Redis."""
        buffer_key = f"execution:{metric_name}"
        
        if buffer_key not in self._local_buffer or not self._local_buffer[buffer_key]:
            return
        
        try:
            # Récupérer les valeurs à flush
            values = self._local_buffer[buffer_key]
            self._local_buffer[buffer_key] = []
            
            # Clé Redis pour la liste des temps d'exécution
            key = f"{self.prefix}:execution:{metric_name}"
            
            # Pipeline pour efficacité
            pipe = self._redis_client.pipeline()
            
            # Ajouter les valeurs
            for value in values:
                pipe.rpush(key, value)
            
            # Limiter la taille de la liste (garder les 10000 dernières valeurs)
            pipe.ltrim(key, -10000, -1)
            
            # TTL de 7 jours
            pipe.expire(key, 7 * 24 * 3600)
            
            pipe.execute()
            
            self._last_flush = time.time()
            
        except Exception as e:
            logger.error(f"❌ Erreur flush buffer {metric_name}: {str(e)}")
    
    def get_execution_stats(self, metric_name: str) -> Dict[str, Any]:
        """
        Récupère les statistiques d'exécution pour une métrique.
        
        Args:
            metric_name: Nom de la métrique
            
        Returns:
            Statistiques (count, mean, median, min, max, p95, p99)
        """
        try:
            # Flush le buffer local d'abord
            with self._local_lock:
                self._flush_buffer(metric_name)
            
            key = f"{self.prefix}:execution:{metric_name}"
            
            # Récupérer toutes les valeurs
            raw_values = self._redis_client.lrange(key, 0, -1)
            
            if not raw_values:
                return {
                    'count': 0,
                    'mean': 0.0,
                    'median': 0.0,
                    'min': 0.0,
                    'max': 0.0,
                    'p95': 0.0,
                    'p99': 0.0
                }
            
            # Conversion en float
            values = [float(v) for v in raw_values]
            sorted_values = sorted(values)
            
            return {
                'count': len(values),
                'mean': statistics.mean(values),
                'median': statistics.median(values),
                'min': min(values),
                'max': max(values),
                'p95': sorted_values[int(len(sorted_values) * 0.95)] if len(sorted_values) > 20 else max(values),
                'p99': sorted_values[int(len(sorted_values) * 0.99)] if len(sorted_values) > 20 else max(values)
            }
            
        except Exception as e:
            logger.error(f"❌ Erreur get_execution_stats {metric_name}: {str(e)}")
            return {
                'count': 0,
                'mean': 0.0,
                'median': 0.0,
                'min': 0.0,
                'max': 0.0,
                'p95': 0.0,
                'p99': 0.0
            }
    
    def get_error_count(self, error_type: str) -> int:
        """
        Récupère le nombre d'erreurs pour un type donné.
        
        Args:
            error_type: Type d'erreur
            
        Returns:
            Nombre d'erreurs
        """
        try:
            key = f"{self.prefix}:errors:{error_type}"
            count = self._redis_client.get(key)
            return int(count) if count else 0
        except Exception as e:
            logger.error(f"❌ Erreur get_error_count {error_type}: {str(e)}")
            return 0
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """
        Récupère toutes les métriques disponibles.
        
        Returns:
            Dictionnaire avec toutes les métriques
        """
        try:
            # Flush tous les buffers locaux
            with self._local_lock:
                for metric_name in list(self._local_buffer.keys()):
                    if metric_name.startswith("execution:"):
                        clean_name = metric_name.replace("execution:", "")
                        self._flush_buffer(clean_name)
            
            metrics = {
                'execution_metrics': {},
                'error_metrics': {},
                'timestamp': datetime.now().isoformat()
            }
            
            # Récupérer toutes les clés d'exécution
            exec_keys = self._redis_client.keys(f"{self.prefix}:execution:*")
            
            for key in exec_keys:
                metric_name = key.decode('utf-8').replace(f"{self.prefix}:execution:", "")
                metrics['execution_metrics'][metric_name] = self.get_execution_stats(metric_name)
            
            # Récupérer toutes les clés d'erreurs
            error_keys = self._redis_client.keys(f"{self.prefix}:errors:*")
            
            for key in error_keys:
                error_type = key.decode('utf-8').replace(f"{self.prefix}:errors:", "")
                metrics['error_metrics'][error_type] = self.get_error_count(error_type)
            
            return metrics
            
        except Exception as e:
            logger.error(f"❌ Erreur get_all_metrics: {str(e)}")
            return {
                'execution_metrics': {},
                'error_metrics': {},
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
    
    def clear_all_metrics(self):
        """Supprime toutes les métriques."""
        try:
            # Flush les buffers locaux d'abord
            with self._local_lock:
                self._local_buffer.clear()
            
            # Supprimer toutes les clés Redis
            keys = self._redis_client.keys(f"{self.prefix}:*")
            
            if keys:
                self._redis_client.delete(*keys)
                logger.info(f"✅ {len(keys)} métriques supprimées")
            else:
                logger.info("ℹ️ Aucune métrique à supprimer")
                
        except Exception as e:
            logger.error(f"❌ Erreur clear_all_metrics: {str(e)}")
    
    def health_check(self) -> Dict[str, Any]:
        """
        Vérifie la santé du système de métriques.
        
        Returns:
            Statut de santé
        """
        health = {
            'healthy': False,
            'timestamp': datetime.now().isoformat()
        }
        
        try:
            # Test PING
            self._redis_client.ping()
            
            # Compter les métriques
            exec_keys = self._redis_client.keys(f"{self.prefix}:execution:*")
            error_keys = self._redis_client.keys(f"{self.prefix}:errors:*")
            
            health['healthy'] = True
            health['metrics_count'] = {
                'execution': len(exec_keys),
                'errors': len(error_keys),
                'total': len(exec_keys) + len(error_keys)
            }
            health['buffer_size'] = sum(len(v) for v in self._local_buffer.values())
            
        except Exception as e:
            health['error'] = str(e)
            logger.error(f"❌ Health check failed: {str(e)}")
        
        return health
    
    def get_recent_executions(self, metric_name: str, count: int = 100) -> List[float]:
        """
        Récupère les N dernières exécutions pour une métrique.
        
        Args:
            metric_name: Nom de la métrique
            count: Nombre de valeurs à récupérer
            
        Returns:
            Liste des temps d'exécution
        """
        try:
            key = f"{self.prefix}:execution:{metric_name}"
            raw_values = self._redis_client.lrange(key, -count, -1)
            return [float(v) for v in raw_values]
        except Exception as e:
            logger.error(f"❌ Erreur get_recent_executions {metric_name}: {str(e)}")
            return []
    
    def shutdown(self):
        """Arrête proprement le gestionnaire de métriques."""
        logger.info("🛑 Arrêt du MetricsManager...")
        
        # Flush tous les buffers
        with self._local_lock:
            for metric_name in list(self._local_buffer.keys()):
                if metric_name.startswith("execution:"):
                    clean_name = metric_name.replace("execution:", "")
                    self._flush_buffer(clean_name)
        
        # Fermer Redis
        if self._redis_client:
            try:
                self._redis_client.close()
                logger.info("✅ Connexion Redis métriques fermée")
            except Exception as e:
                logger.error(f"❌ Erreur fermeture Redis: {str(e)}")


# ==================== INSTANCE GLOBALE ====================

_metrics_manager_instance: Optional[MetricsManager] = None
_metrics_manager_lock = threading.Lock()


def get_metrics_manager() -> MetricsManager:
    """
    Récupère l'instance globale du gestionnaire de métriques.
    
    Returns:
        Instance du MetricsManager
    """
    global _metrics_manager_instance
    
    if _metrics_manager_instance is None:
        with _metrics_manager_lock:
            if _metrics_manager_instance is None:
                _metrics_manager_instance = MetricsManager()
                logger.info("✅ MetricsManager global initialisé")
    
    return _metrics_manager_instance


def initialize_metrics_manager(redis_client=None, prefix: str = "metrics") -> MetricsManager:
    """
    Initialise le gestionnaire de métriques global.
    
    Args:
        redis_client: Client Redis personnalisé
        prefix: Préfixe pour les clés Redis
        
    Returns:
        Instance du MetricsManager
    """
    global _metrics_manager_instance
    
    with _metrics_manager_lock:
        if _metrics_manager_instance is not None:
            _metrics_manager_instance.shutdown()
        
        _metrics_manager_instance = MetricsManager(redis_client, prefix)
        logger.info("✅ MetricsManager global réinitialisé")
    
    return _metrics_manager_instance