"""
Pipeline de scoring pour orchestrer l'exécution de tous les scorers.

Ce module gère l'exécution ordonnée des scorers, la gestion des erreurs,
le cache des résultats et la production du score final.
"""

from typing import Dict, Any, Optional, List, Union
from datetime import datetime
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from collections import defaultdict

from .score_registry import scorer_registry
from .base_scorer import BaseScorer
from ...utils.config_manager import config_manager
from ...utils.cache_manager import cache_manager

logger = logging.getLogger(__name__)


class ScoringPipeline:
    """
    Pipeline principal pour l'exécution des scorers.
    
    Fonctionnalités:
    - Exécution ordonnée selon les dépendances
    - Traitement parallèle quand possible
    - Gestion du cache des résultats
    - Monitoring des performances
    - Gestion des erreurs et fallbacks
    """

    def __init__(self):
        """Initialise le pipeline de scoring."""
        try:
            self.config = config_manager.get_scoring_config()
            logger.info("✅ Configuration de scoring chargée")
        except FileNotFoundError:
            logger.warning("⚠️ Fichier scoring_config.yaml non trouvé, utilisation config par défaut")
            self.config = self._get_default_config()
        except Exception as e:
            logger.warning(f"⚠️ Erreur chargement config: {e}, utilisation config par défaut")
            self.config = self._get_default_config()

        self.performance_config = self.config.get('performance', {})

        # Configuration performance
        self.cache_enabled = self.performance_config.get('cache_enabled', True)
        self.cache_ttl = self.performance_config.get('cache_ttl_seconds', 3600)
        self.parallel_enabled = self.performance_config.get('parallel_processing', True)
        self.max_workers = self.performance_config.get('max_workers', 4)
        self.timeout_seconds = self.performance_config.get('timeout_seconds', 30)

        # Métriques de performance
        self.execution_metrics = defaultdict(list)
        self.error_metrics = defaultdict(int)

        logger.info(f"ScoringPipeline initialisé (cache={self.cache_enabled}, parallel={self.parallel_enabled})")

    def _get_default_config(self) -> Dict[str, Any]:
        """Configuration par défaut si le fichier n'existe pas."""
        return {
            'global': {
                'version': '1.0',
                'environment': 'development',
                'logging_level': 'INFO'
            },
            'scorers': {},
            'performance': {
                'cache_enabled': True,
                'cache_ttl_seconds': 3600,
                'parallel_processing': True,
                'max_workers': 4,
                'batch_size': 100,
                'timeout_seconds': 30
            },
            'monitoring': {
                'enabled': True,
                'metrics_retention_days': 30
            }
        }
    
    def calculate_scores(self, user_data: Dict[str, Any], 
                        scorer_names: Optional[List[str]] = None,
                        use_cache: Optional[bool] = None,
                        include_metadata: bool = False) -> Dict[str, Any]:
        """
        Calcule tous les scores pour un utilisateur.
        
        Args:
            user_data: Données de l'utilisateur
            scorer_names: Liste des scorers à exécuter (tous si None)
            use_cache: Utiliser le cache (défaut: config)
            include_metadata: Inclure les métadonnées d'exécution
            
        Returns:
            Dictionnaire avec tous les scores calculés
        """
        start_time = time.time()
        use_cache = use_cache if use_cache is not None else self.cache_enabled
        
        # Extraction de l'ID utilisateur pour le cache
        user_id = self._extract_user_id(user_data)
        
        # Vérification du cache
        if use_cache and user_id:
            cached_result = self._get_cached_scores(user_id, scorer_names)
            if cached_result:
                logger.debug(f"Scores trouvés en cache pour {user_id}")
                return cached_result
        
        try:
            # Détermination des scorers à exécuter
            if scorer_names is None:
                scorer_names = scorer_registry.get_available_scorers(enabled_only=True)
            
            # Validation des dépendances
            dependency_errors = scorer_registry.validate_dependencies()
            if dependency_errors:
                logger.warning(f"Erreurs de dépendances détectées: {dependency_errors}")
            
            # Ordre d'exécution optimal
            execution_order = scorer_registry.get_execution_order(scorer_names)
            logger.debug(f"Ordre d'exécution: {execution_order}")
            
            # Exécution des scorers
            scores = {}
            execution_metadata = {}
            
            if self.parallel_enabled:
                scores, execution_metadata = self._execute_parallel(
                    user_data, execution_order
                )
            else:
                scores, execution_metadata = self._execute_sequential(
                    user_data, execution_order
                )
            
            # Calcul des scores composites
            composite_scores = self._calculate_composite_scores(scores, user_data)
            scores.update(composite_scores)
            
            # Construction du résultat final
            result = {
                'user_id': user_id,
                'scores': scores,
                'timestamp': datetime.now().isoformat(),
                'version': self.config.get('global', {}).get('version', '1.0'),
                'execution_time_seconds': time.time() - start_time
            }
            
            # Métadonnées optionnelles
            if include_metadata:
                result['metadata'] = {
                    'execution_order': execution_order,
                    'scorer_metadata': execution_metadata,
                    'cache_hit': False,
                    'parallel_execution': self.parallel_enabled
                }
            
            # Mise en cache
            if use_cache and user_id and scores:
                self._cache_scores(user_id, result)
            
            # Mise à jour des métriques
            self._update_metrics('pipeline_execution', time.time() - start_time)
            
            logger.info(
                f"Scores calculés pour {user_id}: {len(scores)} scores en {result['execution_time_seconds']:.3f}s"
            )
            
            return result
            
        except Exception as e:
            self.error_metrics['pipeline_errors'] += 1
            logger.error(f"Erreur dans le pipeline de scoring: {str(e)}", exc_info=True)
            
            return {
                'user_id': user_id,
                'scores': {},
                'error': str(e),
                'timestamp': datetime.now().isoformat(),
                'execution_time_seconds': time.time() - start_time
            }
    
    def calculate_single_score(self, user_data: Dict[str, Any], 
                             scorer_name: str,
                             use_cache: Optional[bool] = None) -> Optional[float]:
        """
        Calcule un score spécifique pour un utilisateur.
        
        Args:
            user_data: Données de l'utilisateur
            scorer_name: Nom du scorer à exécuter
            use_cache: Utiliser le cache
            
        Returns:
            Score calculé ou None en cas d'erreur
        """
        use_cache = use_cache if use_cache is not None else self.cache_enabled
        user_id = self._extract_user_id(user_data)
        
        # Vérification cache
        if use_cache and user_id:
            cached_score = self._get_cached_single_score(user_id, scorer_name)
            if cached_score is not None:
                return cached_score
        
        # Récupération du scorer
        scorer = scorer_registry.get_scorer(scorer_name)
        if not scorer:
            logger.error(f"Scorer non disponible: {scorer_name}")
            return None
        
        # Calcul du score
        start_time = time.time()
        score = scorer.calculate_safe(user_data)
        execution_time = time.time() - start_time
        
        # Mise en cache du score individuel
        if use_cache and user_id and score is not None:
            self._cache_single_score(user_id, scorer_name, score)
        
        # Mise à jour des métriques
        self._update_metrics(f'{scorer_name}_execution', execution_time)
        
        return score
    
    def batch_calculate_scores(self, users_data: List[Dict[str, Any]],
                             scorer_names: Optional[List[str]] = None,
                             batch_size: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Calcule les scores pour un batch d'utilisateurs.
        
        Args:
            users_data: Liste des données utilisateurs
            scorer_names: Scorers à exécuter
            batch_size: Taille des sous-batches
            
        Returns:
            Liste des résultats de scoring
        """
        batch_size = batch_size or self.performance_config.get('batch_size', 100)
        results = []
        
        logger.info(f"Traitement batch de {len(users_data)} utilisateurs")
        
        # Traitement par sous-batches
        for i in range(0, len(users_data), batch_size):
            batch = users_data[i:i + batch_size]
            batch_start_time = time.time()
            
            # Traitement parallèle du batch
            if self.parallel_enabled:
                with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                    futures = {
                        executor.submit(self.calculate_scores, user_data, scorer_names): user_data
                        for user_data in batch
                    }
                    
                    for future in as_completed(futures, timeout=self.timeout_seconds):
                        try:
                            result = future.result()
                            results.append(result)
                        except Exception as e:
                            user_data = futures[future]
                            user_id = self._extract_user_id(user_data)
                            logger.error(f"Erreur traitement utilisateur {user_id}: {str(e)}")
                            results.append({
                                'user_id': user_id,
                                'scores': {},
                                'error': str(e),
                                'timestamp': datetime.now().isoformat()
                            })
            else:
                # Traitement séquentiel
                for user_data in batch:
                    result = self.calculate_scores(user_data, scorer_names)
                    results.append(result)
            
            batch_time = time.time() - batch_start_time
            logger.debug(f"Batch {i//batch_size + 1} traité en {batch_time:.3f}s")
        
        logger.info(f"Batch complet traité: {len(results)} résultats")
        return results
    
    def _execute_sequential(self, user_data: Dict[str, Any], 
                           scorer_names: List[str]) -> tuple:
        """Exécute les scorers de façon séquentielle."""
        scores = {}
        metadata = {}
        
        for scorer_name in scorer_names:
            start_time = time.time()
            
            scorer = scorer_registry.get_scorer(scorer_name)
            if not scorer:
                logger.warning(f"Scorer indisponible: {scorer_name}")
                continue
            
            # Ajout des scores précédemment calculés aux données
            enhanced_data = {**user_data, '_previous_scores': scores}
            
            score = scorer.calculate_safe(enhanced_data)
            execution_time = time.time() - start_time
            
            if score is not None:
                scores[scorer_name] = score
                metadata[scorer_name] = {
                    'execution_time': execution_time,
                    'success': True
                }
                logger.debug(f"{scorer_name}: {score:.4f} ({execution_time:.3f}s)")
            else:
                metadata[scorer_name] = {
                    'execution_time': execution_time,
                    'success': False,
                    'error': 'Score calculation failed'
                }
                self.error_metrics[f'{scorer_name}_errors'] += 1
            
            self._update_metrics(f'{scorer_name}_execution', execution_time)
        
        return scores, metadata
    
    def _execute_parallel(self, user_data: Dict[str, Any], 
                         scorer_names: List[str]) -> tuple:
        """
        Exécute les scorers en parallèle en respectant les dépendances.
        
        Note: Implémentation simplifiée - version complète nécessiterait
        un graphe de dépendances plus sophistiqué.
        """
        scores = {}
        metadata = {}
        
        # Identification des scorers sans dépendances (niveau 0)
        independent_scorers = [
            name for name in scorer_names 
            if not scorer_registry._dependencies.get(name, set())
        ]
        
        dependent_scorers = [
            name for name in scorer_names
            if name not in independent_scorers
        ]
        
        # Exécution parallèle des scorers indépendants
        if independent_scorers:
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_scorer = {
                    executor.submit(self._execute_single_scorer, user_data, name): name
                    for name in independent_scorers
                }
                
                for future in as_completed(future_to_scorer, timeout=self.timeout_seconds):
                    scorer_name = future_to_scorer[future]
                    try:
                        score, exec_time = future.result()
                        if score is not None:
                            scores[scorer_name] = score
                            metadata[scorer_name] = {
                                'execution_time': exec_time,
                                'success': True
                            }
                    except Exception as e:
                        logger.error(f"Erreur exécution parallèle {scorer_name}: {str(e)}")
                        metadata[scorer_name] = {
                            'execution_time': 0,
                            'success': False,
                            'error': str(e)
                        }
        
        # Exécution séquentielle des scorers avec dépendances
        for scorer_name in dependent_scorers:
            enhanced_data = {**user_data, '_previous_scores': scores}
            score, exec_time = self._execute_single_scorer(enhanced_data, scorer_name)
            
            if score is not None:
                scores[scorer_name] = score
                metadata[scorer_name] = {
                    'execution_time': exec_time,
                    'success': True
                }
        
        return scores, metadata
    
    def _execute_single_scorer(self, user_data: Dict[str, Any], 
                              scorer_name: str) -> tuple:
        """Exécute un scorer individuel avec monitoring."""
        start_time = time.time()
        
        scorer = scorer_registry.get_scorer(scorer_name)
        if not scorer:
            return None, time.time() - start_time
        
        score = scorer.calculate_safe(user_data)
        execution_time = time.time() - start_time
        
        self._update_metrics(f'{scorer_name}_execution', execution_time)
        
        return score, execution_time
    
    def _calculate_composite_scores(self, base_scores: Dict[str, float],
                                  user_data: Dict[str, Any]) -> Dict[str, float]:
        """
        Calcule les scores composites basés sur les scores de base.
        
        Args:
            base_scores: Scores de base calculés
            user_data: Données utilisateur originales
            
        Returns:
            Dictionnaire des scores composites
        """
        composite_scores = {}
        
        try:
            weights_config = config_manager.get_weights_config()
            
            for composite_name, component_weights in weights_config.items():
                if not isinstance(component_weights, dict):
                    continue
                
                # Calcul du score composite pondéré
                weighted_sum = 0.0
                total_weight = 0.0
                
                for component, weight in component_weights.items():
                    if component in base_scores:
                        weighted_sum += base_scores[component] * weight
                        total_weight += weight
                
                # Score composite normalisé
                if total_weight > 0:
                    composite_score = weighted_sum / total_weight
                    composite_scores[composite_name] = composite_score
                    
                    logger.debug(
                        f"Score composite {composite_name}: {composite_score:.4f}"
                    )
        
        except Exception as e:
            logger.error(f"Erreur calcul scores composites: {str(e)}")
        
        return composite_scores
    
    def _extract_user_id(self, user_data: Dict[str, Any]) -> Optional[str]:
        """Extrait l'ID utilisateur des données."""
        for key in ['user_id', 'id', 'username', 'pk']:
            if key in user_data and user_data[key]:
                return str(user_data[key])
        return None
    
    def _get_cached_scores(self, user_id: str, scorer_names: Optional[List[str]]) -> Optional[Dict[str, Any]]:
        """Récupère les scores depuis le cache."""
        if not hasattr(cache_manager, 'get'):
            return None
            
        try:
            cache_key = f"scores:{user_id}"
            cached_data = cache_manager.get(cache_key)
            
            if cached_data and scorer_names:
                # Vérifier que tous les scores demandés sont présents
                cached_scores = cached_data.get('scores', {})
                if all(scorer_name in cached_scores for scorer_name in scorer_names):
                    cached_data['metadata'] = cached_data.get('metadata', {})
                    cached_data['metadata']['cache_hit'] = True
                    return cached_data
            
            return cached_data
            
        except Exception as e:
            logger.warning(f"Erreur accès cache pour {user_id}: {str(e)}")
            return None
    
    def _get_cached_single_score(self, user_id: str, scorer_name: str) -> Optional[float]:
        """Récupère un score individuel depuis le cache."""
        if not hasattr(cache_manager, 'get'):
            return None
            
        try:
            cache_key = f"score:{user_id}:{scorer_name}"
            return cache_manager.get(cache_key)
        except Exception as e:
            logger.warning(f"Erreur accès cache score {scorer_name} pour {user_id}: {str(e)}")
            return None
    
    def _cache_scores(self, user_id: str, result: Dict[str, Any]):
        """Met en cache les scores calculés."""
        if not hasattr(cache_manager, 'set'):
            return
            
        try:
            cache_key = f"scores:{user_id}"
            cache_manager.set(cache_key, result, ttl=self.cache_ttl)
            
            # Cache également les scores individuels
            for scorer_name, score in result.get('scores', {}).items():
                individual_key = f"score:{user_id}:{scorer_name}"
                cache_manager.set(individual_key, score, ttl=self.cache_ttl)
                
        except Exception as e:
            logger.warning(f"Erreur mise en cache pour {user_id}: {str(e)}")
    
    def _cache_single_score(self, user_id: str, scorer_name: str, score: float):
        """Met en cache un score individuel."""
        if not hasattr(cache_manager, 'set'):
            return
            
        try:
            cache_key = f"score:{user_id}:{scorer_name}"
            cache_manager.set(cache_key, score, ttl=self.cache_ttl)
        except Exception as e:
            logger.warning(f"Erreur cache score {scorer_name} pour {user_id}: {str(e)}")
    
    def _update_metrics(self, metric_name: str, value: float):
        """Met à jour les métriques de performance."""
        self.execution_metrics[metric_name].append(value)
        
        # Limitation de l'historique des métriques
        if len(self.execution_metrics[metric_name]) > 1000:
            self.execution_metrics[metric_name] = self.execution_metrics[metric_name][-500:]
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        Récupère les métriques de performance du pipeline.
        
        Returns:
            Dictionnaire avec toutes les métriques
        """
        metrics = {
            'execution_metrics': {},
            'error_metrics': dict(self.error_metrics),
            'configuration': {
                'cache_enabled': self.cache_enabled,
                'parallel_enabled': self.parallel_enabled,
                'max_workers': self.max_workers,
                'timeout_seconds': self.timeout_seconds
            }
        }
        
        # Calcul des statistiques pour chaque métrique
        for metric_name, values in self.execution_metrics.items():
            if values:
                import statistics
                metrics['execution_metrics'][metric_name] = {
                    'count': len(values),
                    'mean': statistics.mean(values),
                    'median': statistics.median(values),
                    'min': min(values),
                    'max': max(values),
                    'p95': sorted(values)[int(len(values) * 0.95)] if len(values) > 20 else max(values)
                }
        
        return metrics
    
    def reset_metrics(self):
        """Remet à zéro toutes les métriques."""
        self.execution_metrics.clear()
        self.error_metrics.clear()
        logger.info("Métriques du pipeline remises à zéro")
    
    def health_check(self) -> Dict[str, Any]:
        """
        Vérifie l'état de santé du pipeline.
        
        Returns:
            Statut de santé avec détails
        """
        health_status = {
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'checks': {}
        }
        
        try:
            # Vérification du registre des scorers
            registry_summary = scorer_registry.get_registry_summary()
            health_status['checks']['scorer_registry'] = {
                'status': 'ok' if not registry_summary['has_dependency_errors'] else 'warning',
                'enabled_scorers': registry_summary['total_enabled'],
                'dependency_errors': registry_summary['dependency_errors']
            }
            
            # Vérification de la configuration
            config_summary = config_manager.get_config_summary()
            validation_errors = config_summary.get('validation_errors', {})
            health_status['checks']['configuration'] = {
                'status': 'ok' if not validation_errors else 'error',
                'loaded_configs': len(config_summary['loaded_configs']),
                'validation_errors': validation_errors
            }
            
            # Vérification du cache
            health_status['checks']['cache'] = {
                'status': 'ok' if not self.cache_enabled or hasattr(cache_manager, 'get') else 'warning',
                'enabled': self.cache_enabled
            }
            
            # Vérification des métriques de performance
            metrics = self.get_performance_metrics()
            pipeline_metrics = metrics['execution_metrics'].get('pipeline_execution', {})
            
            if pipeline_metrics:
                avg_execution_time = pipeline_metrics.get('mean', 0)
                p95_execution_time = pipeline_metrics.get('p95', 0)
                
                performance_status = 'ok'
                if p95_execution_time > self.timeout_seconds * 0.8:
                    performance_status = 'warning'
                elif avg_execution_time > self.timeout_seconds * 0.5:
                    performance_status = 'warning'
                
                health_status['checks']['performance'] = {
                    'status': performance_status,
                    'avg_execution_time': avg_execution_time,
                    'p95_execution_time': p95_execution_time,
                    'total_executions': pipeline_metrics.get('count', 0)
                }
            
            # Statut global
            all_statuses = [check['status'] for check in health_status['checks'].values()]
            if 'error' in all_statuses:
                health_status['status'] = 'error'
            elif 'warning' in all_statuses:
                health_status['status'] = 'warning'
            
        except Exception as e:
            health_status['status'] = 'error'
            health_status['error'] = str(e)
            logger.error(f"Erreur health check: {str(e)}")
        
        return health_status
    
    def warm_up(self, sample_user_data: Optional[Dict[str, Any]] = None):
        """
        Réchauffe le pipeline en initialisant tous les scorers.
        
        Args:
            sample_user_data: Données d'exemple pour le test
        """
        logger.info("Démarrage du réchauffement du pipeline...")
        
        start_time = time.time()
        
        # Réchauffement du registre
        scorer_names = scorer_registry.get_available_scorers(enabled_only=True)
        loaded_scorers = 0
        
        for scorer_name in scorer_names:
            try:
                scorer = scorer_registry.get_scorer(scorer_name)
                if scorer:
                    loaded_scorers += 1
                    logger.debug(f"Scorer chargé: {scorer_name}")
            except Exception as e:
                logger.warning(f"Erreur chargement scorer {scorer_name}: {str(e)}")
        
        # Test avec données d'exemple si fournies
        if sample_user_data:
            try:
                result = self.calculate_scores(sample_user_data, include_metadata=True)
                test_scores = len(result.get('scores', {}))
                logger.info(f"Test avec données d'exemple: {test_scores} scores calculés")
            except Exception as e:
                logger.warning(f"Erreur test avec données d'exemple: {str(e)}")
        
        warmup_time = time.time() - start_time
        logger.info(
            f"Réchauffement terminé: {loaded_scorers}/{len(scorer_names)} scorers chargés en {warmup_time:.3f}s"
        )
    
    def get_pipeline_info(self) -> Dict[str, Any]:
        """
        Récupère les informations complètes du pipeline.
        
        Returns:
            Informations détaillées du pipeline
        """
        return {
            'pipeline_config': {
                'cache_enabled': self.cache_enabled,
                'cache_ttl_seconds': self.cache_ttl,
                'parallel_enabled': self.parallel_enabled,
                'max_workers': self.max_workers,
                'timeout_seconds': self.timeout_seconds
            },
            'scorer_registry': scorer_registry.get_registry_summary(),
            'performance_metrics': self.get_performance_metrics(),
            'health_status': self.health_check(),
            'configuration': config_manager.get_config_summary()
        }


# Instance globale du pipeline
scoring_pipeline = ScoringPipeline()