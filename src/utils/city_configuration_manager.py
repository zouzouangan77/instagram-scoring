"""
Gestionnaire de configuration multi-villes pour le système de scoring géographique.

Ce module permet de gérer plusieurs configurations de villes et de basculer
dynamiquement entre elles sans modifier le code du scorer.
"""

from typing import Dict, Any, Optional, List
import logging
from pathlib import Path
import yaml

from src.scoring.core.keywords import CityIndicators

logger = logging.getLogger(__name__)


class CityConfigurationManager:
    """
    Gestionnaire centralisé des configurations de villes.
    
    Permet de :
    - Lister les villes disponibles
    - Charger une configuration de ville spécifique
    - Basculer entre plusieurs villes
    - Créer des configurations personnalisées
    """
    
    def __init__(self):
        """Initialise le gestionnaire de configuration des villes."""
        self._current_city = None
        self._available_cities = CityIndicators.get_all_cities()
        
        logger.info(
            f"✓ CityConfigurationManager initialisé avec {len(self._available_cities)} villes"
        )
    
    def get_available_cities(self) -> List[str]:
        """
        Retourne la liste des villes disponibles.
        
        Returns:
            Liste des noms de villes configurées
        """
        return self._available_cities.copy()
    
    def get_city_config(self, city_name: str) -> Optional[Dict[str, Any]]:
        """
        Récupère la configuration complète d'une ville.
        
        Args:
            city_name: Nom de la ville (ex: 'rouen', 'toulouse', 'le_havre')
            
        Returns:
            Configuration de la ville ou None si non trouvée
        """
        city_name = city_name.lower()
        
        if city_name not in self._available_cities:
            logger.error(
                f"✗ Ville '{city_name}' non disponible. "
                f"Villes disponibles: {', '.join(self._available_cities)}"
            )
            return None
        
        config = CityIndicators.get_city_config(city_name)
        
        if config:
            logger.debug(f"✓ Configuration chargée pour {config['name']}")
        
        return config
    
    def set_current_city(self, city_name: str) -> bool:
        """
        Définit la ville actuelle pour le scoring.
        
        Args:
            city_name: Nom de la ville
            
        Returns:
            True si la ville a été définie avec succès
        """
        city_name = city_name.lower()
        
        if city_name not in self._available_cities:
            logger.error(f"✗ Impossible de définir la ville '{city_name}'")
            return False
        
        self._current_city = city_name
        logger.info(f"✓ Ville active définie: {city_name}")
        return True
    
    def get_current_city(self) -> Optional[str]:
        """
        Retourne la ville actuellement configurée.
        
        Returns:
            Nom de la ville ou None si non définie
        """
        return self._current_city
    
    def get_city_info(self, city_name: str) -> Dict[str, Any]:
        """
        Récupère les informations principales d'une ville.
        
        Args:
            city_name: Nom de la ville
            
        Returns:
            Informations résumées de la ville
        """
        config = self.get_city_config(city_name)
        
        if not config:
            return {
                'error': f"Ville '{city_name}' non trouvée",
                'available_cities': self._available_cities
            }
        
        return {
            'name': config['name'],
            'region': config['region'],
            'department': config['department'],
            'num_landmarks': len(config['landmarks']),
            'num_universities': len(config['universities']),
            'num_neighborhoods': len(config['neighborhoods']),
            'num_hashtags': len(config['hashtags']),
            'postal_codes_range': f"{min(config.get('postal_codes', []))}-{max(config.get('postal_codes', []))}" if config.get('postal_codes') else 'N/A'
        }
    
    def compare_cities(self, city1: str, city2: str) -> Dict[str, Any]:
        """
        Compare deux villes côte à côte.
        
        Args:
            city1: Première ville
            city2: Deuxième ville
            
        Returns:
            Comparaison des deux villes
        """
        config1 = self.get_city_config(city1)
        config2 = self.get_city_config(city2)
        
        if not config1 or not config2:
            return {
                'error': 'Une ou plusieurs villes non trouvées',
                'city1_found': config1 is not None,
                'city2_found': config2 is not None
            }
        
        return {
            'city1': {
                'name': config1['name'],
                'region': config1['region'],
                'landmarks': len(config1['landmarks']),
                'universities': len(config1['universities']),
                'neighborhoods': len(config1['neighborhoods'])
            },
            'city2': {
                'name': config2['name'],
                'region': config2['region'],
                'landmarks': len(config2['landmarks']),
                'universities': len(config2['universities']),
                'neighborhoods': len(config2['neighborhoods'])
            }
        }
    
    def create_scorer_config_for_city(
        self, 
        city_name: str,
        custom_weights: Optional[Dict[str, float]] = None,
        custom_params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Crée une configuration de scorer pour une ville spécifique.
        
        Args:
            city_name: Nom de la ville cible
            custom_weights: Poids personnalisés (optionnel)
            custom_params: Paramètres personnalisés (optionnel)
            
        Returns:
            Configuration complète pour le GeographicScorer
        """
        city_name = city_name.lower()
        
        if city_name not in self._available_cities:
            raise ValueError(
                f"Ville '{city_name}' non disponible. "
                f"Villes disponibles: {', '.join(self._available_cities)}"
            )
        
        # Poids par défaut
        default_weights = {
            'post_locations': 0.40,
            'bio_indicators': 0.25,
            'content_indicators': 0.25,
            'hashtags': 0.10
        }
        
        # Paramètres par défaut
        default_params = {
            'max_posts_analyze': 100,
            'fuzzy_match_threshold': 0.8
        }
        
        # Fusion avec les valeurs personnalisées
        weights = {**default_weights, **(custom_weights or {})}
        params = {**default_params, **(custom_params or {})}
        
        return {
            'enabled': True,
            'version': '1.0',
            'description': f'Score de géographie pour {city_name.title()}',
            'normalization': 'minmax',
            'min_score': 0.0,
            'max_score': 1.0,
            'target_city': city_name,
            'weights': weights,
            'parameters': params
        }
    
    def export_city_configs_to_yaml(self, output_file: Path) -> bool:
        """
        Exporte toutes les configurations de villes dans un fichier YAML.
        
        Args:
            output_file: Chemin du fichier de sortie
            
        Returns:
            True si l'export a réussi
        """
        try:
            all_configs = {}
            
            for city in self._available_cities:
                config = self.create_scorer_config_for_city(city)
                all_configs[f'geographic_{city}'] = config
            
            with open(output_file, 'w', encoding='utf-8') as f:
                yaml.dump(
                    {'cities_configs': all_configs},
                    f,
                    allow_unicode=True,
                    default_flow_style=False,
                    sort_keys=False
                )
            
            logger.info(f"✓ Configurations exportées vers {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"✗ Erreur export configurations: {str(e)}")
            return False
    
    def get_summary(self) -> Dict[str, Any]:
        """
        Retourne un résumé complet du gestionnaire.
        
        Returns:
            Résumé avec toutes les informations
        """
        cities_info = {}
        
        for city in self._available_cities:
            cities_info[city] = self.get_city_info(city)
        
        return {
            'total_cities': len(self._available_cities),
            'available_cities': self._available_cities,
            'current_city': self._current_city,
            'cities_details': cities_info
        }


# Instance globale du gestionnaire
city_config_manager = CityConfigurationManager()


# ==================== Fonctions utilitaires ====================

def get_geographic_scorer_config(city_name: str, **kwargs) -> Dict[str, Any]:
    """
    Fonction utilitaire pour créer une config de scorer géographique.
    
    Args:
        city_name: Nom de la ville
        **kwargs: Arguments additionnels (weights, parameters)
        
    Returns:
        Configuration pour GeographicScorer
        
    Example:
        >>> config = get_geographic_scorer_config('toulouse')
        >>> config = get_geographic_scorer_config('rouen', custom_weights={'post_locations': 0.5})
    """
    custom_weights = kwargs.get('custom_weights')
    custom_params = kwargs.get('custom_params')
    
    return city_config_manager.create_scorer_config_for_city(
        city_name,
        custom_weights,
        custom_params
    )


def list_available_cities() -> List[str]:
    """
    Fonction utilitaire pour lister les villes disponibles.
    
    Returns:
        Liste des noms de villes
        
    Example:
        >>> cities = list_available_cities()
        >>> print(cities)
        ['rouen', 'toulouse', 'le_havre']
    """
    return city_config_manager.get_available_cities()


def switch_city(city_name: str) -> bool:
    """
    Fonction utilitaire pour changer de ville active.
    
    Args:
        city_name: Nom de la ville
        
    Returns:
        True si le changement a réussi
        
    Example:
        >>> switch_city('toulouse')
        True
    """
    return city_config_manager.set_current_city(city_name)


def get_current_city() -> Optional[str]:
    """
    Fonction utilitaire pour obtenir la ville active.
    
    Returns:
        Nom de la ville ou None
        
    Example:
        >>> city = get_current_city()
        >>> print(f"Ville active: {city}")
        Ville active: rouen
    """
    return city_config_manager.get_current_city()