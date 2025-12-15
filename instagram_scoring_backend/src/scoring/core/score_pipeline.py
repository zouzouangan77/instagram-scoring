"""
Pipeline de scoring pour orchestrer l'exécution de tous les scorers.

Ce module gère l'exécution ordonnée des scorers, la gestion des erreurs,
le cache des résultats et la production du score final.

Pipeline de scoring avec MetricsManager persistant (Redis).

✅ REFACTORISATION MAJEURE :
- Remplacement des dictionnaires locaux par MetricsManager
- Métriques persistantes qui survivent aux redémarrages
- Métriques partagées entre workers Celery
- Métriques accessibles depuis l'API
"""

from typing import Dict, Any, Optional, List, Union
from datetime import datetime
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from collections import defaultdict
import threading

from src.utils.monitoring import format_execution_time
from src.scoring.core.metrics_manager import get_metrics_manager

from .score_registry import scorer_registry
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO
from ...utils.config_manager import config_manager
from ...utils.cache_manager import get_cache_manager

logger = logging.getLogger(__name__)
from src.scoring.synthesis.evangelization_synthesis import EvangelizationSynthesizer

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
            logger.info("Configuration de scoring chargée")
        except FileNotFoundError:
            logger.warning("Fichier scoring_config.yaml non trouvé, utilisation config par défaut")
            self.config = self._get_default_config()
        except Exception as e:
            logger.warning(f"Erreur chargement config: {e}, utilisation config par défaut")
            self.config = self._get_default_config()

        self.performance_config = self.config.get('performance', {})

         # Configuration performance (avec override depuis pipeline_config si disponible)
        self.cache_enabled = self.performance_config.get('cache_enabled', True)
        self.cache_ttl = self.performance_config.get('cache_ttl_seconds', 3600)
        self.parallel_enabled = self.performance_config.get('parallel_processing', True)
        self.max_workers = self.performance_config.get('max_workers', 4)
        self.timeout_seconds = self.performance_config.get('timeout_seconds', 300) # 5 minutes ✅ timeout_seconds: 300 = Filet de sécurité

        # Métriques de performance
        self.metrics_manager = get_metrics_manager()
        
        # Lock pour le cache thread-safe
        self._cache_lock = threading.Lock()
        self.synthesizer = None
        self._init_synthesizer()

        logger.info(f"ScoringPipeline initialisé (cache={self.cache_enabled}, parallel={self.parallel_enabled})")

    

    def _generate_cache_key(self, 
                       user_id: str,
                       scorer_names: Optional[List[str]] = None,
                       target_city: Optional[str] = None) -> str:
        """
        Génère une clé de cache unique basée sur user_id, scorers et target_city.
        
        ✅ FIX: Inclut target_city pour éviter conflit entre villes
        
        Args:
            user_id: ID utilisateur
            scorer_names: Liste des scorers (None = tous)
            target_city: Ville cible pour geographic scorer
            
        Returns:
            Clé de cache unique
            
        Examples:
            scores:john_doe:all:rouen
            scores:john_doe:geographic,student:toulouse
            scores:john_doe:influence,activity
        """
        # Base key
        key_parts = [f"scores:{user_id}"]
        
        # Ajouter les scorers (triés pour cohérence)
        if scorer_names and len(scorer_names) > 0:
            scorers_str = ','.join(sorted(scorer_names))
            key_parts.append(scorers_str)
        else:
            key_parts.append('all')
        
        # ✅ CRITIQUE : Ajouter target_city si présente
        if target_city:
            # Normaliser la ville (lowercase, sans espaces)
            normalized_city = target_city.lower().strip().replace(' ', '_')
            key_parts.append(normalized_city)
        
        cache_key = ':'.join(key_parts)
        
        logger.debug(f"🔑 Cache key généré: {cache_key}")
        
        return cache_key
    
    
    def _init_synthesizer(self):
        """Initialise le synthesizer d'évangélisation."""
        try:
            synthesis_config = self.config.get('evangelization_synthesis', {})
            
            if synthesis_config.get('enabled', False):
                target_city = synthesis_config.get('target_city', 'rouen')
                self.synthesizer = EvangelizationSynthesizer(target_city=target_city)
                logger.info(f"EvangelizationSynthesizer initialisé (ville: {target_city})")
            else:
                logger.info("EvangelizationSynthesizer désactivé dans la config")
        except Exception as e:
            logger.warning(f"Erreur initialisation synthesizer: {e}")
            self.synthesizer = None
    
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
                'timeout_seconds': 300 # 5 minutes timeout_seconds: 300 = Filet de sécurité
            },
            'monitoring': {
                'enabled': True,
                'metrics_retention_days': 30
            }
        }
    
    def calculate_scores(self, 
                        user: UserEntityDTO,
                        posts: Optional[List[PostEntityDTO]] = None,
                        scorer_names: Optional[List[str]] = None,
                        use_cache: Optional[bool] = None,
                        include_metadata: bool = False,
                        generate_synthesis: bool = False,
                        target_city: Optional[str] = None) -> Dict[str, Any]:
        """
        Calcule tous les scores pour un utilisateur.
        
        ✅ CORRECTIF : Ajouter automatiquement les scorers composites requis
        ✅ CORRECTIF : Prendre en compte target_city dans le cache
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts de l'utilisateur (optionnel)
            scorer_names: Liste des scorers à exécuter (tous si None)
            use_cache: Utiliser le cache (défaut: config)
            include_metadata: Inclure les métadonnées d'exécution
            generate_synthesis: Générer la synthèse d'évangélisation
            target_city: Ville cible (pour geographic scorer et cache)
            
        Returns:
            Dictionnaire avec tous les scores calculés
        """
        start_time = time.time()
        use_cache = use_cache if use_cache is not None else self.cache_enabled
        
        user_id = user.id or user.name
        
        # ✅ AJOUT : Si generate_synthesis=True, ajouter les composites requis
        if generate_synthesis:
            if scorer_names is None:
                scorer_names = scorer_registry.get_available_scorers(enabled_only=True)
            else:
                scorer_names = list(scorer_names)  # Copie pour ne pas modifier l'original
            
            # Ajouter gospel_receptivity s'il n'est pas déjà présent
            if 'gospel_receptivity' not in scorer_names:
                scorer_names.append('gospel_receptivity')
                logger.debug("✓ gospel_receptivity ajouté pour la synthèse")
            
            # Ajouter ses dépendances si manquantes
            for dep in ['religious', 'sentiment']:
                if dep not in scorer_names:
                    scorer_names.append(dep)
                    logger.debug(f"✓ {dep} ajouté (dépendance de gospel_receptivity)")
        
        # Détermination des scorers à exécuter
        if scorer_names is None or len(scorer_names) == 0:
            scorer_names = scorer_registry.get_available_scorers(enabled_only=True)
        
        if target_city and 'geographic' in scorer_names:
            geographic_scorer = scorer_registry.get_scorer('geographic')
            if geographic_scorer and hasattr(geographic_scorer, 'set_target_city'):
                try:
                    geographic_scorer.set_target_city(target_city)
                    logger.debug(f"🌍 GeographicScorer configuré pour: {target_city}")
                except ValueError as e:
                    logger.warning(f"⚠️ Impossible de configurer ville {target_city}: {e}")

        # Vérification du cache
        cached_scores = {}
        scorers_to_calculate = scorer_names.copy()
        
        if use_cache and user_id:
            cached_result = self._get_cached_scores(user_id, scorer_names, target_city)
            if cached_result:
                cached_scores = cached_result.get('scores', {})
                scorers_missing = cached_result.get('_scorers_missing', [])
                
                if not scorers_missing:
                    # ✅ FIX: Tous les scores sont en cache
                    logger.debug(f"✓ Tous les scores trouvés en cache pour {user_id}")
                    return cached_result
                
                # ✅ FIX: Cache partiel - ne calculer que les manquants
                scorers_to_calculate = scorers_missing
                logger.debug(
                    f"✓ Cache partiel pour {user_id}: "
                    f"{len(cached_scores)} scores en cache, "
                    f"{len(scorers_to_calculate)} à calculer"
                )
        
        try:
            # Validation des dépendances
            dependency_errors = scorer_registry.validate_dependencies()
            if dependency_errors:
                logger.warning(f"⚠ Erreurs de dépendances détectées: {dependency_errors}")
            
            # Ordre d'exécution optimal
            execution_order = scorer_registry.get_execution_order(scorers_to_calculate)
            logger.debug(f"Ordre d'exécution: {execution_order}")
            
            # ✅ FIX: Validation stricte des données requises
            validation_errors = self._validate_scorer_requirements(user, posts, execution_order)
            if validation_errors:
                logger.warning(f"⚠ Erreurs de validation: {validation_errors}")
            
            # Exécution des scorers
            new_scores = {}
            execution_metadata = {}
            
            if self.parallel_enabled and len(execution_order) > 1:
                new_scores, execution_metadata = self._execute_parallel(
                    user, posts, execution_order
                )
            else:
                new_scores, execution_metadata = self._execute_sequential(
                    user, posts, execution_order
                )
            
            # ✅ FIX: Fusion des scores cachés et nouveaux
            scores = {**cached_scores, **new_scores}
            
            # Calcul des scores composites
            composite_scores = self._calculate_composite_scores(scores, user, posts)
            scores.update(composite_scores)
            
            # Construction du résultat final
            result = {
                'user_id': user_id,
                'username': user.name,  # ✅ FIX: Utilisation cohérente de user.name
                'scores': scores,
                'timestamp': datetime.now().isoformat(),
                'version': self.config.get('global', {}).get('version', '1.0'),
                'execution_time_seconds': time.time() - start_time,
                'total_posts_analyzed': len(posts) if posts else 0
            }

            # ✅ AJOUT: Génération de la synthèse si demandée
            if generate_synthesis and self.synthesizer:
                try:
                    synthesis = self._generate_evangelization_synthesis(
                        user, posts, scores
                    )
                    result['evangelization_synthesis'] = synthesis
                    logger.info(f"✓ Synthèse générée pour {user_id}")
                except Exception as e:
                    logger.error(f"✗ Erreur génération synthèse: {str(e)}")
                    result['synthesis_error'] = str(e)

            # Métadonnées optionnelles
            if include_metadata:
                result['metadata'] = {
                    'execution_order': execution_order,
                    'scorer_metadata': execution_metadata,
                    'cache_hit': bool(cached_scores),
                    'cached_scorers': list(cached_scores.keys()),
                    'calculated_scorers': list(new_scores.keys()),
                    'parallel_execution': self.parallel_enabled,
                    'scorers_executed': len(scores),
                    'scorers_failed': len([m for m in execution_metadata.values() if not m.get('success', False)]),
                    'validation_errors': validation_errors
                }
            
            # ✅ FIX: Mise en cache thread-safe
            if use_cache and user_id and scores:
                with self._cache_lock:
                    self._cache_scores(
                        user_id,
                        result,
                        scorer_names=scorer_names,
                        target_city=target_city  
                    )
            
            # Mise à jour des métriques
            pipeline_duration = time.time() - start_time
            self.metrics_manager.record_execution('pipeline_execution', pipeline_duration)
            
            logger.info(
                f"✓ Scores calculés pour {user_id}: {len(scores)} scores en {format_execution_time(result['execution_time_seconds'])}"
            )
            
            return result
            
        except Exception as e:
            self.metrics_manager.increment_error('pipeline_errors')
            logger.error(f"✗ Erreur dans le pipeline de scoring: {str(e)}", exc_info=True)
            
            return {
                'user_id': user_id,
                'username': user.name,  # ✅ FIX
                'scores': cached_scores,  # ✅ FIX: Retourner au moins les scores cachés
                'error': str(e),
                'timestamp': datetime.now().isoformat(),
                'execution_time_seconds': time.time() - start_time
            }
    
    # ✅ NOUVELLE MÉTHODE
    def _generate_evangelization_synthesis(self,
                                          user: UserEntityDTO,
                                          posts: Optional[List[PostEntityDTO]],
                                          scores: Dict[str, float]) -> Dict[str, Any]:
        """
        Génère la synthèse d'évangélisation pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            scores: Scores calculés
            
        Returns:
            Synthèse d'évangélisation sous forme de dictionnaire
        """
        # Extraction des métriques additionnelles
        additional_metrics = self._extract_additional_metrics(user, posts, scores)
        
        # Génération de la synthèse
        synthesis = self.synthesizer.synthesize(
            user=user,
            scores=scores,
            additional_metrics=additional_metrics
        )
        
        # Conversion en dict
        return synthesis.to_dict()
    
    # ✅ NOUVELLE MÉTHODE
    def _extract_additional_metrics(self,
                                    user: UserEntityDTO,
                                    posts: Optional[List[PostEntityDTO]],
                                    scores: Dict[str, float]) -> Dict[str, Any]:
        """
        Extrait les métriques additionnelles nécessaires pour la synthèse.
        
        Args:
            user: DTO utilisateur
            posts: Liste des posts
            scores: Scores calculés
            
        Returns:
            Dictionnaire des métriques additionnelles
        """
        metrics = {}
        
        # Métriques de base du profil
        metrics['followers'] = user.nbFollowers or 0
        metrics['following'] = user.nbFollowings or 0
        metrics['has_url'] = bool(user.externalUrl)
        
        # Calcul du ratio
        if metrics['following'] > 0:
            metrics['ratio'] = metrics['followers'] / metrics['following']
        else:
            metrics['ratio'] = float('inf') if metrics['followers'] > 0 else 0
        
        # Posts per week (estimation)
        if posts and len(posts) > 1:
            # Calcul basé sur les dates des posts
            dates = [p.posted_at or p.createdAt for p in posts if p.posted_at or p.createdAt]
            if dates and len(dates) > 1:
                dates = sorted(dates)
                days_span = (dates[-1] - dates[0]).days or 1
                metrics['posts_per_week'] = (len(posts) / days_span) * 7
            else:
                metrics['posts_per_week'] = 0
        else:
            metrics['posts_per_week'] = 0
        
        # Extraction depuis json_data si disponible
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                metrics['is_verified'] = user_info.get('is_verified', False)
                metrics['is_business'] = user_info.get('is_business_account', False) or \
                                        user_info.get('is_professional_account', False)
                metrics['is_private'] = user_info.get('is_private', False)
            except (AttributeError, TypeError, KeyError):
                metrics['is_verified'] = False
                metrics['is_business'] = False
                metrics['is_private'] = False
        else:
            metrics['is_verified'] = False
            metrics['is_business'] = False
            metrics['is_private'] = False
        
        return metrics
    
    # ✅ NOUVELLE MÉTHODE
    def generate_synthesis_only(self,
                               user: UserEntityDTO,
                               posts: Optional[List[PostEntityDTO]] = None,
                               use_cache: bool = True,
                               target_city: Optional[str] = None) -> Dict[str, Any]:
        """
        Génère uniquement la synthèse d'évangélisation (calcule les scores si nécessaire).
        ✅ FIX: Passe target_city au calculate_scores pour le cache
        
        Args:
            user: DTO utilisateur
            posts: Liste des posts
            use_cache: Utiliser le cache pour les scores
            target_city: Ville cible pour le geographic scorer
            
        Returns:
            Synthèse d'évangélisation complète
        """
        if not self.synthesizer:
            raise ValueError("EvangelizationSynthesizer non initialisé")
        
        # Calcul de tous les scores nécessaires
        result = self.calculate_scores(
            user=user,
            posts=posts,
            use_cache=use_cache,
            generate_synthesis=False,  # On génère manuellement après
            target_city=target_city
        )
        
        scores = result.get('scores', {})
        
        # Génération de la synthèse
        synthesis = self._generate_evangelization_synthesis(user, posts, scores)
        
        return synthesis
    
    def calculate_single_score(self, 
                              user: UserEntityDTO,
                              posts: Optional[List[PostEntityDTO]] = None,
                              scorer_name: str = None,
                              use_cache: Optional[bool] = None) -> Optional[float]:
        """
        Calcule un score spécifique pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts (optionnel)
            scorer_name: Nom du scorer à exécuter
            use_cache: Utiliser le cache
            
        Returns:
            Score calculé ou None en cas d'erreur
        """
        use_cache = use_cache if use_cache is not None else self.cache_enabled
        user_id = user.id or user.name
        
        # Vérification cache
        if use_cache and user_id:
            with self._cache_lock:  # ✅ FIX: Thread-safe
                cached_score = self._get_cached_single_score(user_id, scorer_name)
                if cached_score is not None:
                    logger.debug(f"✓ Score {scorer_name} trouvé en cache pour {user_id}")
                    return cached_score
        
        # Récupération du scorer
        scorer = scorer_registry.get_scorer(scorer_name)
        if not scorer:
            logger.error(f"✗ Scorer non disponible: {scorer_name}")
            return None
        
        # Validation des requirements
        if scorer.REQUIRES_POSTS and (not posts or len(posts) == 0):
            logger.warning(f"⚠ {scorer_name} requiert des posts mais aucun fourni")
            return None
        
        # Calcul du score
        start_time = time.time()
        score = scorer.calculate_safe(user, posts)
        execution_time = time.time() - start_time
        
        # Mise en cache du score individuel
        if use_cache and user_id and score is not None:
            with self._cache_lock:  # ✅ FIX: Thread-safe
                self._cache_single_score(user_id, scorer_name, score)
        
        # Mise à jour des métriques
        self.metrics_manager.record_execution(f'{scorer_name}_execution', execution_time)
        
        logger.debug(f"✓ {scorer_name} calculé: {score:.4f} (temps d'execution:{format_execution_time(execution_time)})")
        
        return score
    
    def batch_calculate_scores(self, 
                              users: List[UserEntityDTO],
                              posts_by_user: Optional[Dict[str, List[PostEntityDTO]]] = None,
                              scorer_names: Optional[List[str]] = None,
                              batch_size: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Calcule les scores pour un batch d'utilisateurs.
        
        Args:
            users: Liste des DTOs utilisateurs
            posts_by_user: Dictionnaire {user_id: [posts]} (optionnel)
            scorer_names: Scorers à exécuter
            batch_size: Taille des sous-batches
            
        Returns:
            Liste des résultats de scoring
        """
        batch_size = batch_size or self.performance_config.get('batch_size', 100)
        results = []
        posts_by_user = posts_by_user or {}
        
        logger.info(f"📊 Traitement batch de {len(users)} utilisateurs")
        
        # Traitement par sous-batches
        for i in range(0, len(users), batch_size):
            batch = users[i:i + batch_size]
            batch_start_time = time.time()
            
            # Traitement parallèle du batch
            if self.parallel_enabled:
                with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                    futures = {}
                    for user in batch:
                        user_id = user.id or user.name
                        user_posts = posts_by_user.get(user_id, [])
                        future = executor.submit(
                            self.calculate_scores, 
                            user, 
                            user_posts,
                            scorer_names
                        )
                        futures[future] = user
                    
                    for future in as_completed(futures, timeout=self.timeout_seconds):
                        try:
                            result = future.result()
                            results.append(result)
                        except Exception as e:
                            user = futures[future]
                            user_id = user.id or user.name
                            logger.error(f"✗ Erreur traitement utilisateur {user_id}: {str(e)}")
                            self.metrics_manager.increment_error('batch_user_errors')
                            results.append({
                                'user_id': user_id,
                                'username': user.name,
                                'scores': {},
                                'error': str(e),
                                'timestamp': datetime.now().isoformat()
                            })
            else:
                # Traitement séquentiel
                for user in batch:
                    user_id = user.id or user.name
                    user_posts = posts_by_user.get(user_id, [])
                    result = self.calculate_scores(user, user_posts, scorer_names)
                    results.append(result)
            
            batch_time = time.time() - batch_start_time
            logger.debug(f"✓ Batch {i//batch_size + 1} traité en {batch_time:.3f}s")
        
        logger.info(f"✓ Batch complet traité: {len(results)} résultats")
        return results
    
    def _validate_scorer_requirements(self, 
                                     user: UserEntityDTO,
                                     posts: Optional[List[PostEntityDTO]],
                                     scorer_names: List[str]) -> List[str]:
        """
        Valide que les données requises sont disponibles pour les scorers.
        
        ✅ FIX: Retourne une liste d'erreurs au lieu de juste logger
        """
        errors = []
        
        for scorer_name in scorer_names:
            scorer = scorer_registry.get_scorer(scorer_name)
            if not scorer:
                continue
            
            # Vérification des champs utilisateur requis
            for field in scorer.REQUIRED_USER_FIELDS:
                if not hasattr(user, field):
                    error_msg = f"{scorer_name}: champ '{field}' manquant dans UserEntityDTO"
                    errors.append(error_msg)
                    logger.warning(f"⚠ {error_msg}")
                elif getattr(user, field) is None:
                    warning_msg = f"{scorer_name}: champ '{field}' est None"
                    logger.warning(f"⚠ {warning_msg}")
            
            # Vérification des posts si requis
            if scorer.REQUIRES_POSTS and (not posts or len(posts) == 0):
                warning_msg = f"{scorer_name}: requiert des posts mais aucun fourni"
                logger.warning(f"⚠ {warning_msg}")
        
        return errors
    
    def _execute_sequential(self, 
                       user: UserEntityDTO,
                       posts: Optional[List[PostEntityDTO]],
                       scorer_names: List[str]) -> tuple:
        """Exécute les scorers de façon séquentielle avec injection des dépendances."""
        scores = {}
        metadata = {}
        
        for scorer_name in scorer_names:
            start_time = time.time()
            
            scorer = scorer_registry.get_scorer(scorer_name)
            if not scorer:
                logger.warning(f"⚠ Scorer indisponible: {scorer_name}")
                continue
            
            # ✅ INJECTION des dépendances si nécessaire
            dependencies = scorer_registry._dependencies.get(scorer_name, set())
            if dependencies:
                dependency_scores = {
                    dep: scores.get(dep, 0.0)
                    for dep in dependencies
                }
                
                missing_deps = [dep for dep in dependencies if dep not in scores]
                if missing_deps:
                    logger.error(
                        f"❌ {scorer_name}: dépendances manquantes {missing_deps}"
                    )
                    self.metrics_manager.increment_error(f'{scorer_name}_dependency_errors')
                    metadata[scorer_name] = {
                        'execution_time': time.time() - start_time,
                        'success': False,
                        'error': f'Missing dependencies: {missing_deps}'
                    }
                    continue
                
                if hasattr(scorer, 'set_dependency_scores'):
                    scorer.set_dependency_scores(dependency_scores)
                    logger.debug(f"✓ Dépendances injectées dans {scorer_name}")
            
            # Calcul du score
            score = scorer.calculate_safe(user, posts)
            execution_time = time.time() - start_time
            
            if score is not None:
                scores[scorer_name] = score
                metadata[scorer_name] = {
                    'execution_time': execution_time,
                    'success': True,
                    'requires_posts': scorer.REQUIRES_POSTS,
                    'posts_provided': len(posts) if posts else 0,
                    'dependencies_injected': len(dependencies) > 0
                }
                logger.debug(f"✓ {scorer_name}: {score:.4f} ({execution_time:.3f}s)")
                self.metrics_manager.record_execution(f'{scorer_name}_execution', execution_time)
            else:
                metadata[scorer_name] = {
                    'execution_time': execution_time,
                    'success': False,
                    'error': 'Score calculation failed',
                    'requires_posts': scorer.REQUIRES_POSTS,
                    'posts_provided': len(posts) if posts else 0
                }
                self.metrics_manager.increment_error(f'{scorer_name}_errors')
                logger.warning(f"⚠ {scorer_name} a retourné None")  
        return scores, metadata
    

    def _fallback_composite_calculation(self,
                                   composite_name: str,
                                   component_weights: Dict[str, float],
                                   base_scores: Dict[str, float]) -> Optional[float]:
        """
        Calcul fallback d'un score composite si le scorer échoue.
        
        Args:
            composite_name: Nom du composite
            component_weights: Poids des composants
            base_scores: Scores disponibles
            
        Returns:
            Score composite calculé ou None
        """
        try:
            weighted_sum = 0.0
            total_weight = 0.0
            
            for component, weight in component_weights.items():
                if component in base_scores:
                    weighted_sum += base_scores[component] * weight
                    total_weight += weight
            
            if total_weight > 0:
                composite_score = weighted_sum / total_weight
                logger.debug(
                    f"✓ Score composite {composite_name}: {composite_score:.4f} "
                    f"(fallback calculation)"
                )
                return composite_score
            
            return None
            
        except Exception as e:
            logger.error(f"✗ Erreur fallback {composite_name}: {str(e)}")
            return None


    def _execute_parallel(self, 
                     user: UserEntityDTO,
                     posts: Optional[List[PostEntityDTO]],
                     scorer_names: List[str]) -> tuple:
        """
        Exécute les scorers en parallèle en respectant les dépendances.
        
        ✅ FIX: Les scorers dépendants reçoivent maintenant les scores calculés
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
        
        logger.debug(
            f"Exécution parallèle: {len(independent_scorers)} indépendants, "
            f"{len(dependent_scorers)} avec dépendances"
        )
        
        # Exécution parallèle des scorers indépendants
        if independent_scorers:
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_scorer = {
                    executor.submit(
                        self._execute_single_scorer, 
                        user, 
                        posts, 
                        name,
                        None  # Pas de dépendances pour ces scorers
                    ): name
                    for name in independent_scorers
                }
                
                for future in as_completed(future_to_scorer, timeout=self.timeout_seconds):
                    scorer_name = future_to_scorer[future]
                    try:
                        score, exec_time, scorer_info = future.result()
                        if score is not None:
                            scores[scorer_name] = score
                            metadata[scorer_name] = {
                                'execution_time': exec_time,
                                'success': True,
                                **scorer_info
                            }
                            logger.debug(f"✓ {scorer_name}: {score:.4f} (parallèle)")
                            self.metrics_manager.record_execution(f'{scorer_name}_execution', exec_time)
                        else:
                            metadata[scorer_name] = {
                                'execution_time': exec_time,
                                'success': False,
                                'error': 'Returned None',
                                **scorer_info
                            }
                            self.metrics_manager.increment_error(f'{scorer_name}_errors')
                    except Exception as e:
                        logger.error(f"✗ Erreur exécution parallèle {scorer_name}: {str(e)}")
                        metadata[scorer_name] = {
                            'execution_time': 0,
                            'success': False,
                            'error': str(e)
                        }
                        self.metrics_manager.increment_error(f'{scorer_name}_errors')
        
        # ✅ FIX CRITIQUE: Exécution séquentielle des scorers avec dépendances
        # MAINTENANT avec injection explicite des scores
        for scorer_name in dependent_scorers:
            # ✅ Récupérer le scorer
            scorer = scorer_registry.get_scorer(scorer_name)
            if not scorer:
                logger.warning(f"⚠ Scorer {scorer_name} non disponible")
                continue
            
            # ✅ INJECTION EXPLICITE des dépendances
            dependencies = scorer_registry._dependencies.get(scorer_name, set())
            dependency_scores = {
                dep: scores.get(dep, 0.0)  # Valeur par défaut si dépendance manquante
                for dep in dependencies
            }
            
            logger.debug(
                f"📥 Injection dépendances pour {scorer_name}: {dependency_scores}"
            )
            
            # ✅ Vérifier que toutes les dépendances sont disponibles
            missing_deps = [dep for dep in dependencies if dep not in scores]
            if missing_deps:
                logger.error(
                    f"❌ {scorer_name}: dépendances manquantes {missing_deps}. "
                    f"Scores disponibles: {list(scores.keys())}"
                )
                self.metrics_manager.increment_error(f'{scorer_name}_dependency_errors')
                metadata[scorer_name] = {
                    'execution_time': 0,
                    'success': False,
                    'error': f'Missing dependencies: {missing_deps}'
                }
                continue
            
            # ✅ APPEL de set_dependency_scores() AVANT calculate()
            if hasattr(scorer, 'set_dependency_scores'):
                scorer.set_dependency_scores(dependency_scores)
                logger.debug(f"✓ Dépendances injectées dans {scorer_name}")
            else:
                logger.warning(
                    f"⚠ {scorer_name} n'a pas de méthode set_dependency_scores()"
                )
            
            # Maintenant on peut calculer le score
            score, exec_time, scorer_info = self._execute_single_scorer(
                user, posts, scorer_name, available_scores=scores
            )
            
            if score is not None:
                scores[scorer_name] = score
                metadata[scorer_name] = {
                    'execution_time': exec_time,
                    'success': True,
                    'dependencies_injected': True,
                    **scorer_info
                }
                logger.debug(f"✓ {scorer_name}: {score:.4f} (séquentiel avec deps)")
                self.metrics_manager.record_execution(f'{scorer_name}_execution', exec_time)
            else:
                metadata[scorer_name] = {
                    'execution_time': exec_time,
                    'success': False,
                    'error': 'Returned None after dependency injection',
                    **scorer_info
                }
                self.metrics_manager.increment_error(f'{scorer_name}_errors')
        
        return scores, metadata
    
    def _execute_single_scorer(self, 
                            user: UserEntityDTO,
                            posts: Optional[List[PostEntityDTO]],
                            scorer_name: str,
                            available_scores: Optional[Dict[str, float]] = None) -> tuple:
        """
        Exécute un scorer individuel avec monitoring.
        
        ⚠️ NOTE: Cette méthode NE DOIT PAS appeler set_dependency_scores()
        car c'est fait AVANT dans _execute_parallel() ou _execute_sequential()
        
        Args:
            available_scores: Scores déjà calculés (pour référence, pas pour injection)
        """
        start_time = time.time()
        
        scorer = scorer_registry.get_scorer(scorer_name)
        if not scorer:
            return None, time.time() - start_time, {}
        
        # ⚠️ NE PLUS FAIRE L'INJECTION ICI
        # L'injection est maintenant faite dans _execute_parallel() ou _execute_sequential()
        # AVANT l'appel à _execute_single_scorer()
        
        score = scorer.calculate_safe(user, posts)
        execution_time = time.time() - start_time
        
        scorer_info = {
            'requires_posts': scorer.REQUIRES_POSTS,
            'posts_provided': len(posts) if posts else 0,
            'required_fields': scorer.REQUIRED_USER_FIELDS
        }
        
        self.metrics_manager.record_execution(f'{scorer_name}_execution', execution_time)
        
        return score, execution_time, scorer_info
    
    def _calculate_composite_scores(self, 
                               base_scores: Dict[str, float],
                               user: UserEntityDTO,
                               posts: Optional[List[PostEntityDTO]]) -> Dict[str, float]:
        """
        Calcule les scores composites basés sur les scores de base.
        
        ✅ CORRECTIF : Injection EXPLICITE des dépendances avant calculate()
        
        Args:
            base_scores: Scores de base calculés
            user: DTO utilisateur (pour contexte)
            posts: Posts (pour contexte)
            
        Returns:
            Dictionnaire des scores composites
        """
        composite_scores = {}
        
        try:
            weights_config = config_manager.get_weights_config()
            
            for composite_name, component_weights in weights_config.items():
                if not isinstance(component_weights, dict):
                    continue
                
                # ✅ AJOUT : Récupérer le scorer composite
                composite_scorer = scorer_registry.get_scorer(composite_name)
                if not composite_scorer:
                    logger.warning(f"⚠ Scorer composite {composite_name} non disponible")
                    continue
                
                # Préparation des scores de dépendances
                dependency_scores = {}
                missing_components = []
                
                for component, weight in component_weights.items():
                    if component in base_scores:
                        dependency_scores[component] = base_scores[component]
                    else:
                        missing_components.append(component)
                
                # ✅ INJECTION EXPLICITE des dépendances
                if dependency_scores and hasattr(composite_scorer, 'set_dependency_scores'):
                    composite_scorer.set_dependency_scores(dependency_scores)
                    logger.debug(
                        f"✓ Dépendances injectées dans {composite_name}: "
                        f"{list(dependency_scores.keys())}"
                    )
                
                # Calcul du score composite via la méthode du scorer
                if dependency_scores:
                    try:
                        composite_score = composite_scorer.calculate(user, posts)
                        composite_scores[composite_name] = composite_score
                        
                        logger.debug(
                            f"✓ Score composite {composite_name}: {composite_score:.4f} "
                            f"(via scorer.calculate())"
                        )
                        
                        if missing_components:
                            logger.debug(
                                f"  Composants manquants : {missing_components}"
                            )
                            
                    except Exception as e:
                        logger.error(
                            f"✗ Erreur calcul {composite_name} via scorer: {str(e)}"
                        )
                        # Fallback sur calcul manuel
                        composite_score = self._fallback_composite_calculation(
                            composite_name, component_weights, base_scores
                        )
                        if composite_score is not None:
                            composite_scores[composite_name] = composite_score
                else:
                    logger.warning(
                        f"⚠ Impossible de calculer {composite_name}: "
                        f"aucun composant disponible"
                    )
        
        except Exception as e:
            logger.error(f"✗ Erreur calcul scores composites: {str(e)}")
        
        return composite_scores
    
    def _get_cached_scores(self, 
                       user_id: str, 
                       scorer_names: Optional[List[str]],
                       target_city: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Récupère les scores mis en cache pour un utilisateur.
        
        ✅ FIX: Amélioration de la gestion du cache partiel
        ✅ FIX: Prise en compte de target_city dans la clé
        """
        if not hasattr(get_cache_manager(), 'get'):
            return None

        try:
            cache_key = self._generate_cache_key(user_id, scorer_names, target_city)
            cached_data = get_cache_manager().get(cache_key)
            
            if not cached_data:
                return None
            
            cached_scores = cached_data.get('scores', {})

            if scorer_names:
                # Identifier les scorers manquants
                scorers_missing = [s for s in scorer_names if s not in cached_scores]
                
                if not scorers_missing:
                    # Tous les scores demandés sont en cache
                    cached_data['metadata'] = cached_data.get('metadata', {})
                    cached_data['metadata']['cache_hit'] = True
                    cached_data['metadata']['cache_type'] = 'full'
                    return cached_data

                # Cache partiel
                partial_result = {
                    'user_id': cached_data.get('user_id'),
                    'username': cached_data.get('username'),
                    'scores': {s: cached_scores[s] for s in scorer_names if s in cached_scores},
                    'timestamp': cached_data.get('timestamp'),
                    'version': cached_data.get('version'),
                    'execution_time_seconds': 0,
                    'total_posts_analyzed': cached_data.get('total_posts_analyzed', 0),
                    'metadata': {
                        'cache_hit': True,
                        'cache_type': 'partial'
                    },
                    '_scorers_missing': scorers_missing
                }
                
                return partial_result
            
            # Pas de filtre sur les scorers → renvoyer tout
            cached_data['metadata'] = cached_data.get('metadata', {})
            cached_data['metadata']['cache_hit'] = True
            cached_data['metadata']['cache_type'] = 'full'
            return cached_data

        except Exception as e:
            logger.warning(f"⚠ Erreur accès cache pour {user_id}: {str(e)}")
            return None
    
    def _get_cached_single_score(self, user_id: str, scorer_name: str) -> Optional[float]:
        """Récupère un score individuel depuis le cache."""
        if not hasattr(get_cache_manager(), 'get'):
            return None
            
        try:
            cache_key = f"score:{user_id}:{scorer_name}"
            return get_cache_manager().get(cache_key)
        except Exception as e:
            logger.warning(f"⚠ Erreur accès cache score {scorer_name} pour {user_id}: {str(e)}")
            return None
    
    def _cache_scores(self, 
                 user_id: str, 
                 result: Dict[str, Any],
                 scorer_names: Optional[List[str]] = None,    # ✅ AJOUT
                 target_city: Optional[str] = None):           # ✅ AJOUT
        """
        Met en cache les scores calculés.
        
        ✅ FIX: Prise en compte de target_city dans la clé
        """
        if not hasattr(get_cache_manager(), 'set'):
            return
            
        try:
            # ✅ NOUVELLE CLÉ avec target_city
            cache_key = self._generate_cache_key(user_id, scorer_names, target_city)
            
            get_cache_manager().set(cache_key, result, ttl=self.cache_ttl)
            
            # Cache également les scores individuels
            for scorer_name, score in result.get('scores', {}).items():
                # ✅ Clé individuelle avec target_city
                individual_key = self._generate_cache_key(
                    user_id, 
                    [scorer_name],
                    target_city
                )
                get_cache_manager().set(individual_key, score, ttl=self.cache_ttl)
            
            logger.debug(f"✓ Scores mis en cache: {cache_key}")
                
        except Exception as e:
            logger.warning(f"⚠ Erreur mise en cache pour {user_id}: {str(e)}")
    
    def _cache_single_score(self, user_id: str, scorer_name: str, score: float):
        """Met en cache un score individuel."""
        if not hasattr(get_cache_manager(), 'set'):
            return
            
        try:
            cache_key = f"score:{user_id}:{scorer_name}"
            get_cache_manager().set(cache_key, score, ttl=self.cache_ttl)
        except Exception as e:
            logger.warning(f"⚠ Erreur cache score {scorer_name} pour {user_id}: {str(e)}")
    
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        Récupère les métriques de performance du pipeline.
        
        Returns:
            Dictionnaire avec toutes les métriques
        """
        all_metrics = self.metrics_manager.get_all_metrics()
        return {
            'execution_metrics': all_metrics.get('execution_metrics', {}),
            'error_metrics': all_metrics.get('error_metrics', {}),
            'configuration': {
                'cache_enabled': self.cache_enabled,
                'parallel_enabled': self.parallel_enabled,
                'max_workers': self.max_workers,
                'timeout_seconds': self.timeout_seconds
            },
            'timestamp': all_metrics.get('timestamp')
        }
        
    
    def reset_metrics(self):
        """Remet à zéro toutes les métriques."""
        self.metrics_manager.clear_all_metrics()
        logger.info("📊 Métriques du pipeline remises à zéro")
    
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
            
            # ✅ NOUVEAU : Check MetricsManager (Redis)
            metrics_health = self.metrics_manager.health_check()
            health_status['checks']['metrics_manager'] = {
                'status': 'ok' if metrics_health['healthy'] else 'error',
                'redis_connected': metrics_health['healthy'],
                'metrics_count': metrics_health.get('metrics_count', {})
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
                'status': 'ok' if not self.cache_enabled or hasattr(get_cache_manager(), 'get') else 'warning',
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
            logger.error(f"✗ Erreur health check: {str(e)}")
        
        return health_status
    
    def warm_up(self, 
                sample_user: Optional[UserEntityDTO] = None,
                sample_posts: Optional[List[PostEntityDTO]] = None):
        """
        Réchauffe le pipeline en initialisant tous les scorers.
        
        Args:
            sample_user: DTO utilisateur d'exemple pour le test
            sample_posts: Posts d'exemple pour le test
        """
        logger.info("🔥 Démarrage du réchauffement du pipeline...")
        
        start_time = time.time()
        
        # Réchauffement du registre
        scorer_names = scorer_registry.get_available_scorers(enabled_only=True)
        loaded_scorers = 0
        failed_scorers = []
        
        for scorer_name in scorer_names:
            try:
                scorer = scorer_registry.get_scorer(scorer_name)
                if scorer:
                    loaded_scorers += 1
                    logger.debug(f"✓ Scorer chargé: {scorer_name}")
                else:
                    failed_scorers.append(scorer_name)
            except Exception as e:
                failed_scorers.append(scorer_name)
                logger.warning(f"⚠ Erreur chargement scorer {scorer_name}: {str(e)}")
        
        # Test avec données d'exemple si fournies
        if sample_user:
            try:
                result = self.calculate_scores(
                    sample_user, 
                    sample_posts,
                    include_metadata=True
                )
                test_scores = len(result.get('scores', {}))
                logger.info(f"✓ Test avec données d'exemple: {test_scores} scores calculés")
            except Exception as e:
                logger.warning(f"⚠ Erreur test avec données d'exemple: {str(e)}")
        
        warmup_time = time.time() - start_time
        
        logger.info(
            f"✓ Réchauffement terminé: {loaded_scorers}/{len(scorer_names)} scorers chargés "
            f"en {warmup_time:.3f}s"
        )
        
        if failed_scorers:
            logger.warning(f"⚠ Scorers non chargés: {', '.join(failed_scorers)}")
        
        return {
            'total_scorers': len(scorer_names),
            'loaded_scorers': loaded_scorers,
            'failed_scorers': failed_scorers,
            'warmup_time_seconds': warmup_time
        }
    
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
    
    def get_scorer_requirements(self, scorer_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Récupère les requirements de tous les scorers (ou une liste spécifique).
        
        Args:
            scorer_names: Liste des scorers à analyser (tous si None)
            
        Returns:
            Dictionnaire avec les requirements de chaque scorer
        """
        if scorer_names is None or len(scorer_names) == 0:
            scorer_names = scorer_registry.get_available_scorers(enabled_only=True)
        
        requirements = {
            'scorers': {},
            'global_requirements': {
                'requires_posts': False,
                'required_user_fields': set()
            }
        }
        
        for scorer_name in scorer_names:
            scorer = scorer_registry.get_scorer(scorer_name)
            if not scorer:
                continue
            
            requirements['scorers'][scorer_name] = {
                'requires_posts': scorer.REQUIRES_POSTS,
                'required_user_fields': scorer.REQUIRED_USER_FIELDS,
                'enabled': scorer.enabled
            }
            
            # Agrégation des requirements globaux
            if scorer.REQUIRES_POSTS:
                requirements['global_requirements']['requires_posts'] = True
            
            for field in scorer.REQUIRED_USER_FIELDS:
                requirements['global_requirements']['required_user_fields'].add(field)
        
        # Conversion du set en liste pour la sérialisation JSON
        requirements['global_requirements']['required_user_fields'] = sorted(
            requirements['global_requirements']['required_user_fields']
        )
        
        return requirements
    
    def validate_user_data(self, 
                          user: UserEntityDTO,
                          posts: Optional[List[PostEntityDTO]] = None,
                          scorer_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Valide que les données utilisateur sont complètes pour les scorers.
        
        Args:
            user: DTO utilisateur à valider
            posts: Posts à valider
            scorer_names: Scorers à considérer (tous si None)
            
        Returns:
            Rapport de validation avec erreurs/warnings
        """
        if scorer_names is None or len(scorer_names) == 0:
            scorer_names = scorer_registry.get_available_scorers(enabled_only=True)
        
        validation_report = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'scorer_validations': {}
        }
        
        for scorer_name in scorer_names:
            scorer = scorer_registry.get_scorer(scorer_name)
            if not scorer:
                continue
            
            scorer_validation = {
                'valid': True,
                'missing_fields': [],
                'posts_issue': None
            }
            
            # Vérification des champs utilisateur
            for field in scorer.REQUIRED_USER_FIELDS:
                if not hasattr(user, field):
                    scorer_validation['missing_fields'].append(field)
                    scorer_validation['valid'] = False
                    validation_report['valid'] = False
                    validation_report['errors'].append(
                        f"{scorer_name}: champ '{field}' manquant dans UserEntityDTO"
                    )
                elif getattr(user, field) is None:
                    scorer_validation['missing_fields'].append(field)
                    validation_report['warnings'].append(
                        f"{scorer_name}: champ '{field}' est None"
                    )
            
            # Vérification des posts
            if scorer.REQUIRES_POSTS:
                if not posts or len(posts) == 0:
                    scorer_validation['posts_issue'] = 'no_posts_provided'
                    validation_report['warnings'].append(
                        f"{scorer_name}: requiert des posts mais aucun fourni"
                    )
                elif not all(isinstance(p, PostEntityDTO) for p in posts):
                    scorer_validation['posts_issue'] = 'invalid_post_type'
                    scorer_validation['valid'] = False
                    validation_report['valid'] = False
                    validation_report['errors'].append(
                        f"{scorer_name}: certains posts ne sont pas des PostEntityDTO"
                    )
            
            validation_report['scorer_validations'][scorer_name] = scorer_validation
        
        return validation_report
    
    def get_execution_plan(self, 
                          user: UserEntityDTO,
                          posts: Optional[List[PostEntityDTO]] = None,
                          scorer_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Génère un plan d'exécution détaillé avant de calculer les scores.
        
        Args:
            user: DTO utilisateur
            posts: Posts disponibles
            scorer_names: Scorers à exécuter
            
        Returns:
            Plan d'exécution avec ordre, requirements et validations
        """
        if scorer_names is None or len(scorer_names) == 0:
            scorer_names = scorer_registry.get_available_scorers(enabled_only=True)
        
        # Ordre d'exécution
        execution_order = scorer_registry.get_execution_order(scorer_names)
        
        # Validation des données
        validation_report = self.validate_user_data(user, posts, scorer_names)
        
        # Requirements
        requirements = self.get_scorer_requirements(scorer_names)
        
        # Estimation du temps
        estimated_time = self._estimate_execution_time(scorer_names)
        
        # Identification des scorers exécutables
        executable_scorers = []
        skipped_scorers = []
        
        for scorer_name in execution_order:
            scorer_validation = validation_report['scorer_validations'].get(scorer_name, {})
            if scorer_validation.get('valid', True) and not scorer_validation.get('posts_issue'):
                executable_scorers.append(scorer_name)
            else:
                skipped_scorers.append({
                    'name': scorer_name,
                    'reason': 'missing_requirements',
                    'details': scorer_validation
                })
        
        return {
            'execution_order': execution_order,
            'total_scorers': len(scorer_names),
            'executable_scorers': executable_scorers,
            'skipped_scorers': skipped_scorers,
            'validation_report': validation_report,
            'requirements': requirements,
            'estimated_execution_time_seconds': estimated_time,
            'parallel_execution': self.parallel_enabled,
            'will_use_cache': self.cache_enabled
        }
    
    def _estimate_execution_time(self, scorer_names: List[str]) -> float:
        """Estime le temps d'exécution basé sur l'historique."""
        estimated_time = 0.0
        
        for scorer_name in scorer_names:
            metric_key = f'{scorer_name}_execution'
            if metric_key in self.execution_metrics and self.execution_metrics[metric_key]:
                # Utiliser la médiane des temps passés
                import statistics
                estimated_time += statistics.median(self.execution_metrics[metric_key])
            else:
                # Estimation par défaut: 0.1s par scorer
                estimated_time += 0.1
        
        # Ajustement pour exécution parallèle
        if self.parallel_enabled and len(scorer_names) > 1:
            # Approximation: temps divisé par nombre de workers (max)
            estimated_time = estimated_time / min(self.max_workers, len(scorer_names))
        
        return estimated_time
    
    def clear_cache(self, user_id: Optional[str] = None):
        """
        Efface le cache des scores.
        
        Args:
            user_id: ID utilisateur spécifique (tous si None)
        """
        if not hasattr(get_cache_manager(), 'delete') and not hasattr(get_cache_manager(), 'clear'):
            logger.warning("⚠ Cache manager ne supporte pas la suppression")
            return
        
        try:
            if user_id:
                # Effacer le cache pour un utilisateur spécifique
                with self._cache_lock:  # ✅ FIX: Thread-safe
                    cache_key = f"scores:{user_id}"
                    if hasattr(get_cache_manager(), 'delete'):
                        get_cache_manager().delete(cache_key)
                logger.info(f"✓ Cache effacé pour {user_id}")
            else:
                # Effacer tout le cache
                with self._cache_lock:  # ✅ FIX: Thread-safe
                    if hasattr(get_cache_manager(), 'clear'):
                        get_cache_manager().clear()
                logger.info("✓ Tout le cache effacé")
        except Exception as e:
            logger.error(f"✗ Erreur lors de l'effacement du cache: {str(e)}")
    
    def export_scores(self, 
                     results: List[Dict[str, Any]],
                     format: str = 'json') -> str:
        """
        Exporte les résultats de scoring dans différents formats.
        
        Args:
            results: Liste des résultats à exporter
            format: Format d'export ('json', 'csv')
            
        Returns:
            Données exportées en format string
        """
        if format == 'json':
            import json
            return json.dumps(results, indent=2, default=str)
        
        elif format == 'csv':
            import csv
            from io import StringIO
            
            if not results:
                return ""
            
            output = StringIO()
            
            # Extraction des colonnes
            fieldnames = ['user_id', 'username', 'timestamp']
            if results[0].get('scores'):
                fieldnames.extend(results[0]['scores'].keys())
            
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            
            for result in results:
                row = {
                    'user_id': result.get('user_id'),
                    'username': result.get('username'),
                    'timestamp': result.get('timestamp')
                }
                row.update(result.get('scores', {}))
                writer.writerow(row)
            
            return output.getvalue()
        
        else:
            raise ValueError(f"Format d'export non supporté: {format}")
    
    def __repr__(self) -> str:
        return (
            f"ScoringPipeline("
            f"cache={'✓' if self.cache_enabled else '✗'}, "
            f"parallel={'✓' if self.parallel_enabled else '✗'}, "
            f"workers={self.max_workers})"
        )


# Instance globale du pipeline
scoring_pipeline = ScoringPipeline()


# ==================== Fonctions utilitaires ====================

def calculate_user_scores(user: UserEntityDTO,
                         posts: Optional[List[PostEntityDTO]] = None,
                         **kwargs) -> Dict[str, Any]:
    """
    Fonction utilitaire pour calculer les scores d'un utilisateur.
    
    Args:
        user: DTO utilisateur
        posts: Posts de l'utilisateur
        **kwargs: Arguments additionnels pour calculate_scores
        
    Returns:
        Résultats du scoring
    """
    return scoring_pipeline.calculate_scores(user, posts, **kwargs)


def batch_calculate_user_scores(users: List[UserEntityDTO],
                                posts_by_user: Optional[Dict[str, List[PostEntityDTO]]] = None,
                                **kwargs) -> List[Dict[str, Any]]:
    """
    Fonction utilitaire pour calculer les scores d'un batch d'utilisateurs.
    
    Args:
        users: Liste des DTOs utilisateurs
        posts_by_user: Dictionnaire {user_id: [posts]}
        **kwargs: Arguments additionnels pour batch_calculate_scores
        
    Returns:
        Liste des résultats de scoring
    """
    return scoring_pipeline.batch_calculate_scores(users, posts_by_user, **kwargs)


def get_pipeline_status() -> Dict[str, Any]:
    """
    Récupère le statut complet du pipeline.
    
    Returns:
        Statut avec health check, métriques et configuration
    """
    return {
        'health': scoring_pipeline.health_check(),
        'metrics': scoring_pipeline.get_performance_metrics(),
        'info': scoring_pipeline.get_pipeline_info()
    }