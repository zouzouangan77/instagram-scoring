"""
Classe de base pour tous les scorers du système de scoring Instagram.

Cette classe définit l'interface commune et les fonctionnalités de base
pour tous les scorers spécialisés, en utilisant les DTOs typés.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
import numpy as np
from datetime import datetime
import logging
import inspect

from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

logger = logging.getLogger(__name__)


class BaseScorer(ABC):
    """
    Classe abstraite de base pour tous les scorers.
    
    Fournit l'interface commune et les utilitaires de base pour:
    - Calcul des scores avec DTOs typés
    - Normalisation
    - Validation
    - Gestion des erreurs
    - Logging et monitoring
    """
    
    # Champs requis par défaut (à override dans les classes filles)
    REQUIRED_USER_FIELDS: List[str] = []
    REQUIRES_POSTS: bool = False
    
    # Plage de sortie du score
    OUTPUT_RANGE: tuple = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer avec sa configuration.
        
        Args:
            config: Configuration du scorer contenant poids, paramètres, etc.
        """
        self.config = config
        self.name = self._extract_scorer_name()
        self.version = config.get('version', '1.0.0')
        self.weights = config.get('weights', {})
        self.enabled = config.get('enabled', True)
        
        # Paramètres de normalisation
        self.min_score = config.get('min_score', 0.0)
        self.max_score = config.get('max_score', 1.0)
        self.normalization_method = config.get('normalization', 'minmax')
        
        # Métriques de monitoring
        self._calculation_count = 0
        self._error_count = 0
        self._last_calculation_time = None
        self._total_calculation_time = 0.0
        
        logger.info(f"✓ {self.name} v{self.version} initialisé")
    
    def _extract_scorer_name(self) -> str:
        """Extrait le nom du scorer depuis le nom de classe."""
        name = self.__class__.__name__
        if name.endswith('Scorer'):
            name = name[:-6]
        return name.lower()
    
    @abstractmethod
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score pour un utilisateur donné.
        
        Args:
            user: DTO de l'utilisateur avec toutes ses données
            posts: Liste optionnelle des posts de l'utilisateur
            
        Returns:
            Score brut calculé (sera normalisé automatiquement)
            
        Raises:
            NotImplementedError: Doit être implémentée par les classes filles
            ScoreCalculationError: Si erreur durant le calcul
        """
        raise NotImplementedError(f"{self.name} doit implémenter calculate()")
    
    def calculate_safe(self, 
                       user: UserEntityDTO, 
                       posts: Optional[List[PostEntityDTO]] = None) -> Optional[float]:
        """
        Version sécurisée du calcul de score avec gestion d'erreurs complète.
        
        Args:
            user: DTO de l'utilisateur
            posts: Posts de l'utilisateur (optionnel)
            
        Returns:
            Score normalisé entre 0 et 1, ou None en cas d'erreur
        """
        if not self.enabled:
            logger.debug(f"⊘ {self.name} est désactivé")
            return None
        
        start_time = datetime.now()
        
        try:
            # Validation des données d'entrée
            if not self._validate_input(user, posts):
                logger.warning(f"⚠ Données invalides pour {self.name}")
                self._error_count += 1
                return None
            
            # Calcul du score brut
            raw_score = self.calculate(user, posts)
            
            if raw_score is None:
                logger.warning(f"⚠ {self.name} a retourné None")
                return None
            
            # Normalisation du score
            normalized_score = self.normalize(raw_score)
            
            # Validation du score final
            if not self._validate_score(normalized_score):
                logger.error(f"✗ Score invalide généré par {self.name}: {normalized_score}")
                self._error_count += 1
                return None
            
            # Mise à jour des métriques
            self._update_metrics(start_time)
            
            logger.debug(
                f"✓ {self.name}: {normalized_score:.4f} "
                f"(brut: {raw_score:.4f}, durée: {self._get_last_duration():.3f}s)"
            )
            
            return normalized_score
            
        except ScoreCalculationError as e:
            self._error_count += 1
            logger.error(f"✗ Erreur métier dans {self.name}: {str(e)}")
            return None
            
        except Exception as e:
            self._error_count += 1
            logger.error(f"✗ Erreur inattendue dans {self.name}: {str(e)}", exc_info=True)
            return None
    
    def _validate_input(self, 
                       user: UserEntityDTO, 
                       posts: Optional[List[PostEntityDTO]]) -> bool:
        """
        Valide les données d'entrée nécessaires au calcul.
        
        Args:
            user: DTO utilisateur
            posts: Liste des posts
            
        Returns:
            True si les données sont valides
        """
        # Vérification basique
        if not isinstance(user, UserEntityDTO):
            logger.error(f"user doit être un UserEntityDTO, reçu: {type(user)}")
            return False
        
        # Vérification des champs requis
        for field in self.REQUIRED_USER_FIELDS:
            value = getattr(user, field, None)
            if value is None:
                logger.warning(f"Champ requis manquant: {field}")
                return False
        
        # Vérification des posts si requis
        if self.REQUIRES_POSTS:
            if posts is None or len(posts) == 0:
                logger.warning(f"{self.name} requiert des posts")
                return False
            
            # Validation du type des posts
            if not all(isinstance(p, PostEntityDTO) for p in posts):
                logger.error("Tous les posts doivent être des PostEntityDTO")
                return False
        
        return True
    
    def normalize(self, score: float) -> float:
        """
        Normalise un score selon la méthode configurée.
        
        Args:
            score: Score brut à normaliser
            
        Returns:
            Score normalisé entre 0 et 1
        """
        if score is None or np.isnan(score):
            return 0.0
        
        try:
            if self.normalization_method == 'minmax':
                normalized = self._normalize_minmax(score)
                
            elif self.normalization_method == 'sigmoid':
                normalized = self._normalize_sigmoid(score)
                
            elif self.normalization_method == 'tanh':
                normalized = self._normalize_tanh(score)
                
            elif self.normalization_method == 'log':
                normalized = self._normalize_log(score)
                
            elif self.normalization_method == 'none':
                normalized = score
                
            else:
                logger.warning(
                    f"Méthode de normalisation inconnue: {self.normalization_method}, "
                    f"utilisation de minmax"
                )
                normalized = self._normalize_minmax(score)
            
            # Clamp entre 0 et 1
            return np.clip(normalized, 0.0, 1.0)
            
        except Exception as e:
            logger.error(f"Erreur normalisation: {e}")
            return 0.0
    
    def _normalize_minmax(self, score: float) -> float:
        """Normalisation Min-Max."""
        if self.max_score == self.min_score:
            return 0.0
        return (score - self.min_score) / (self.max_score - self.min_score)
    
    def _normalize_sigmoid(self, score: float) -> float:
        """Normalisation sigmoïde (pour scores non bornés)."""
        return 1.0 / (1.0 + np.exp(-score))
    
    def _normalize_tanh(self, score: float) -> float:
        """Normalisation tanh."""
        return (np.tanh(score) + 1.0) / 2.0
    
    def _normalize_log(self, score: float) -> float:
        """Normalisation logarithmique."""
        if score <= 0:
            return 0.0
        return np.log1p(score) / np.log1p(self.max_score)
    
    def _validate_score(self, score: float) -> bool:
        """
        Valide qu'un score est dans les bornes acceptables.
        
        Args:
            score: Score à valider
            
        Returns:
            True si le score est valide
        """
        if score is None:
            return False
        
        if not isinstance(score, (int, float)):
            return False
        
        if np.isnan(score) or np.isinf(score):
            return False
        
        if not (0.0 <= score <= 1.0):
            logger.warning(f"Score hors bornes [0,1]: {score}")
            return False
        
        return True
    
    def _update_metrics(self, start_time: datetime):
        """Met à jour les métriques de performance."""
        self._calculation_count += 1
        self._last_calculation_time = datetime.now()
        duration = (self._last_calculation_time - start_time).total_seconds()
        self._total_calculation_time += duration
    
    def _get_last_duration(self) -> float:
        """Retourne la durée du dernier calcul."""
        if self._last_calculation_time and self._calculation_count > 0:
            return self._total_calculation_time / self._calculation_count
        return 0.0
    
    # ==================== Méthodes utilitaires ====================
    
    def safe_divide(self, numerator: float, denominator: float, 
                    default: float = 0.0) -> float:
        """
        Division sécurisée évitant la division par zéro.
        
        Args:
            numerator: Numérateur
            denominator: Dénominateur  
            default: Valeur par défaut si division par zéro
            
        Returns:
            Résultat de la division ou valeur par défaut
        """
        try:
            if denominator == 0 or np.isnan(denominator) or np.isinf(denominator):
                return default
            
            result = numerator / denominator
            
            if np.isnan(result) or np.isinf(result):
                return default
            
            return result
        except:
            return default
    
    def safe_log(self, value: float, base: float = np.e) -> float:
        """
        Logarithme sécurisé évitant les valeurs négatives et nulles.
        
        Args:
            value: Valeur pour le logarithme
            base: Base du logarithme
            
        Returns:
            Logarithme de la valeur ou 0 si valeur <= 0
        """
        try:
            if value <= 0 or np.isnan(value) or np.isinf(value):
                return 0.0
            
            if base == np.e:
                return np.log(value)
            else:
                return np.log(value) / np.log(base)
        except:
            return 0.0
    
    def calculate_growth_rate(self, current: float, previous: float) -> float:
        """
        Calcule le taux de croissance entre deux valeurs.
        
        Args:
            current: Valeur actuelle
            previous: Valeur précédente
            
        Returns:
            Taux de croissance (0 si previous = 0)
        """
        if previous == 0:
            return 0.0 if current == 0 else 1.0
        return (current - previous) / previous
    
    # ==================== Métriques et monitoring ====================
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Retourne les métriques du scorer.
        
        Returns:
            Dictionnaire avec les métriques de performance
        """
        avg_duration = self.safe_divide(
            self._total_calculation_time, 
            self._calculation_count
        )
        
        return {
            'name': self.name,
            'version': self.version,
            'enabled': self.enabled,
            'normalization_method': self.normalization_method,
            'output_range': self.OUTPUT_RANGE,
            'calculation_count': self._calculation_count,
            'error_count': self._error_count,
            'error_rate': self.safe_divide(self._error_count, self._calculation_count),
            'avg_calculation_time': avg_duration,
            'total_calculation_time': self._total_calculation_time,
            'last_calculation_time': (
                self._last_calculation_time.isoformat() 
                if self._last_calculation_time else None
            ),
            'requires_posts': self.REQUIRES_POSTS,
            'required_fields': self.REQUIRED_USER_FIELDS
        }
    
    def reset_metrics(self):
        """Remet à zéro les métriques de monitoring."""
        self._calculation_count = 0
        self._error_count = 0
        self._last_calculation_time = None
        self._total_calculation_time = 0.0
        logger.info(f"📊 Métriques remises à zéro pour {self.name}")
    
    def __repr__(self) -> str:
        status = "✓" if self.enabled else "✗"
        return (
            f"{status} {self.name}("
            f"v{self.version}, "
            f"calc={self._calculation_count}, "
            f"err={self._error_count})"
        )
    
    def __str__(self) -> str:
        return f"{self.name} Scorer v{self.version}"


class ScoreCalculationError(Exception):
    """Exception spécialisée pour les erreurs de calcul de score."""
    
    def __init__(self, scorer_name: str, message: str, original_error: Optional[Exception] = None):
        self.scorer_name = scorer_name
        self.original_error = original_error
        super().__init__(f"[{scorer_name}] {message}")