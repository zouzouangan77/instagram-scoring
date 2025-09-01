"""
Classe de base pour tous les scorers du système de scoring Instagram.

Cette classe définit l'interface commune et les fonctionnalités de base
pour tous les scorers spécialisés.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, Union, List
import numpy as np
import pandas as pd
from datetime import datetime
import logging
import warnings

logger = logging.getLogger(__name__)


class BaseScorer(ABC):
    """
    Classe abstraite de base pour tous les scorers.
    
    Fournit l'interface commune et les utilitaires de base pour:
    - Calcul des scores
    - Normalisation
    - Validation
    - Gestion des erreurs
    - Logging et monitoring
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer avec sa configuration.
        
        Args:
            config: Configuration du scorer contenant poids, paramètres, etc.
        """
        self.config = config
        self.name = self.__class__.__name__
        self.version = config.get('version', '1.0')
        self.weights = config.get('weights', {})
        self.enabled = config.get('enabled', True)
        
        # Paramètres de normalisation
        self.min_score = config.get('min_score', 0.0)
        self.max_score = config.get('max_score', 1.0)
        self.normalization_method = config.get('normalization', 'minmax')
        
        # Métriques de monitoring
        self.calculation_count = 0
        self.error_count = 0
        self.last_calculation_time = None
        
        logger.info(f"Initializing {self.name} v{self.version}")
    
    @abstractmethod
    def calculate(self, user_data: Dict[str, Any]) -> float:
        """
        Calcule le score pour un utilisateur donné.
        
        Args:
            user_data: Dictionnaire contenant toutes les données de l'utilisateur
            
        Returns:
            Score calculé (float entre 0 et 1 après normalisation)
            
        Raises:
            NotImplementedError: Doit être implémentée par les classes filles
        """
        pass
    
    def calculate_safe(self, user_data: Dict[str, Any]) -> Optional[float]:
        """
        Version sécurisée du calcul de score avec gestion d'erreurs.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Score calculé ou None en cas d'erreur
        """
        if not self.enabled:
            logger.debug(f"{self.name} est désactivé")
            return None
            
        try:
            start_time = datetime.now()
            
            # Validation des données d'entrée
            if not self._validate_input_data(user_data):
                logger.warning(f"Données invalides pour {self.name}")
                return None
            
            # Calcul du score
            raw_score = self.calculate(user_data)
            
            # Normalisation
            normalized_score = self.normalize(raw_score)
            
            # Validation du score final
            if not self.validate_score(normalized_score):
                logger.error(f"Score invalide généré par {self.name}: {normalized_score}")
                return None
            
            # Mise à jour des métriques
            self.calculation_count += 1
            self.last_calculation_time = datetime.now()
            calculation_duration = (self.last_calculation_time - start_time).total_seconds()
            
            logger.debug(
                f"{self.name} calculé en {calculation_duration:.3f}s: {normalized_score:.4f}"
            )
            
            return normalized_score
            
        except Exception as e:
            self.error_count += 1
            logger.error(f"Erreur dans {self.name}: {str(e)}", exc_info=True)
            return None
    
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
        
        if self.normalization_method == 'minmax':
            # Normalisation Min-Max
            if self.max_score == self.min_score:
                return 0.0
            normalized = (score - self.min_score) / (self.max_score - self.min_score)
            
        elif self.normalization_method == 'sigmoid':
            # Normalisation sigmoïde (good pour scores non bornés)
            normalized = 1 / (1 + np.exp(-score))
            
        elif self.normalization_method == 'tanh':
            # Normalisation tanh
            normalized = (np.tanh(score) + 1) / 2
            
        elif self.normalization_method == 'none':
            # Pas de normalisation
            normalized = score
            
        else:
            logger.warning(f"Méthode de normalisation inconnue: {self.normalization_method}")
            normalized = score
        
        # Clamp entre 0 et 1
        return max(0.0, min(1.0, normalized))
    
    def validate_score(self, score: float) -> bool:
        """
        Valide qu'un score est dans les bornes acceptables.
        
        Args:
            score: Score à valider
            
        Returns:
            True si le score est valide, False sinon
        """
        if score is None:
            return False
            
        if np.isnan(score) or np.isinf(score):
            return False
            
        if not (0.0 <= score <= 1.0):
            return False
            
        return True
    
    def _validate_input_data(self, user_data: Dict[str, Any]) -> bool:
        """
        Valide les données d'entrée nécessaires au calcul.
        
        Args:
            user_data: Données utilisateur à valider
            
        Returns:
            True si les données sont valides, False sinon
        """
        if not isinstance(user_data, dict):
            return False
        
        # Vérification des champs requis (à override dans les classes filles)
        required_fields = self.get_required_fields()
        
        for field in required_fields:
            if field not in user_data:
                logger.warning(f"Champ requis manquant: {field}")
                return False
                
            if user_data[field] is None:
                logger.warning(f"Champ requis None: {field}")
                return False
        
        return True
    
    def get_required_fields(self) -> List[str]:
        """
        Retourne la liste des champs requis dans user_data.
        
        À override dans les classes filles selon leurs besoins spécifiques.
        
        Returns:
            Liste des noms de champs requis
        """
        return []
    
    def get_score_metadata(self) -> Dict[str, Any]:
        """
        Retourne les métadonnées du scorer.
        
        Returns:
            Dictionnaire avec les informations du scorer
        """
        return {
            'name': self.name,
            'version': self.version,
            'enabled': self.enabled,
            'normalization_method': self.normalization_method,
            'min_score': self.min_score,
            'max_score': self.max_score,
            'calculation_count': self.calculation_count,
            'error_count': self.error_count,
            'last_calculation_time': self.last_calculation_time.isoformat() if self.last_calculation_time else None,
            'error_rate': self.error_count / max(1, self.calculation_count)
        }
    
    def reset_metrics(self):
        """Remet à zéro les métriques de monitoring."""
        self.calculation_count = 0
        self.error_count = 0
        self.last_calculation_time = None
        logger.info(f"Métriques remises à zéro pour {self.name}")
    
    def _safe_get(self, data: Dict[str, Any], key: str, default: Any = 0) -> Any:
        """
        Récupère une valeur de façon sécurisée avec valeur par défaut.
        
        Args:
            data: Dictionnaire de données
            key: Clé à récupérer
            default: Valeur par défaut si clé inexistante
            
        Returns:
            Valeur trouvée ou valeur par défaut
        """
        try:
            value = data.get(key, default)
            if value is None:
                return default
            return value
        except (KeyError, TypeError):
            return default
    
    def _safe_divide(self, numerator: float, denominator: float, default: float = 0.0) -> float:
        """
        Division sécurisée évitant la division par zéro.
        
        Args:
            numerator: Numérateur
            denominator: Dénominateur  
            default: Valeur par défaut si division par zéro
            
        Returns:
            Résultat de la division ou valeur par défaut
        """
        if denominator == 0 or np.isnan(denominator) or np.isinf(denominator):
            return default
        
        result = numerator / denominator
        
        if np.isnan(result) or np.isinf(result):
            return default
            
        return result
    
    def _safe_log(self, value: float, base: float = np.e) -> float:
        """
        Logarithme sécurisé évitant les valeurs négatives et nulles.
        
        Args:
            value: Valeur pour le logarithme
            base: Base du logarithme (défaut: e)
            
        Returns:
            Logarithme de la valeur ou 0 si valeur <= 0
        """
        if value <= 0 or np.isnan(value) or np.isinf(value):
            return 0.0
        
        try:
            if base == np.e:
                return np.log(value)
            else:
                return np.log(value) / np.log(base)
        except:
            return 0.0
    
    def __repr__(self) -> str:
        return f"{self.name}(version={self.version}, enabled={self.enabled})"


class ScoreCalculationError(Exception):
    """Exception spécialisée pour les erreurs de calcul de score."""
    pass