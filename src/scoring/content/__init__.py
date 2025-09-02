"""
Module de scoring du contenu Instagram.

Ce module contient tous les scorers spécialisés dans l'analyse du contenu publié:
- ReligiousScorer: Analyse du contenu religieux et spirituel
- QualityScorer: Évaluation de la qualité rédactionnelle et linguistique  
- AuthenticityScorer: Détection d'authenticité vs contenu commercial/automatisé
- SentimentScorer: Analyse des émotions et du sentiment global

Chaque scorer hérite de BaseScorer et implémente sa propre logique d'analyse
tout en respectant l'interface commune du système de scoring.
"""

from .religious_scorer import ReligiousScorer
from .quality_scorer import QualityScorer
from .authenticity_scorer import AuthenticityScorer
from .sentiment_scorer import SentimentScorer

__all__ = [
    'ReligiousScorer',
    'QualityScorer', 
    'AuthenticityScorer',
    'SentimentScorer'
]

# Métadonnées du module
__version__ = '1.0.0'
__author__ = 'Instagram Scoring System'
__description__ = 'Content analysis scorers for Instagram profiles'

# Configuration des scorers disponibles
AVAILABLE_CONTENT_SCORERS = {
    'religious': {
        'class': ReligiousScorer,
        'description': 'Analyse la présence et l\'intensité du contenu religieux',
        'categories': ['religieux', 'spirituel', 'évangélisation'],
        'dependencies': [],
        'required_fields': ['bio', 'recent_posts']
    },
    'quality': {
        'class': QualityScorer,
        'description': 'Évalue la qualité linguistique et rédactionnelle du contenu',
        'categories': ['linguistique', 'rédaction', 'originalité'],
        'dependencies': [],
        'required_fields': ['bio', 'recent_posts']
    },
    'authenticity': {
        'class': AuthenticityScorer,
        'description': 'Détecte l\'authenticité vs contenu commercial/automatisé',
        'categories': ['authenticité', 'commercial', 'bot'],
        'dependencies': [],
        'required_fields': ['bio', 'recent_posts', 'follower_count', 'following_count']
    },
    'sentiment': {
        'class': SentimentScorer,
        'description': 'Analyse les émotions et le sentiment du contenu',
        'categories': ['émotion', 'sentiment', 'spirituel'],
        'dependencies': [],
        'required_fields': ['bio', 'recent_posts']
    }
}

def get_scorer_info(scorer_name: str) -> dict:
    """
    Récupère les informations d'un scorer de contenu.
    
    Args:
        scorer_name: Nom du scorer
        
    Returns:
        Dictionnaire avec les métadonnées du scorer
    """
    return AVAILABLE_CONTENT_SCORERS.get(scorer_name, {})

def list_content_scorers() -> list:
    """
    Retourne la liste des scorers de contenu disponibles.
    
    Returns:
        Liste des noms de scorers
    """
    return list(AVAILABLE_CONTENT_SCORERS.keys())

def validate_scorer_dependencies() -> dict:
    """
    Valide les dépendances de tous les scorers de contenu.
    
    Returns:
        Dictionnaire des erreurs de dépendances par scorer
    """
    errors = {}
    
    for scorer_name, scorer_info in AVAILABLE_CONTENT_SCORERS.items():
        scorer_errors = []
        
        # Validation des dépendances (actuellement aucune)
        dependencies = scorer_info.get('dependencies', [])
        for dep in dependencies:
            if dep not in AVAILABLE_CONTENT_SCORERS:
                scorer_errors.append(f"Dépendance manquante: {dep}")
        
        if scorer_errors:
            errors[scorer_name] = scorer_errors
    
    return errors