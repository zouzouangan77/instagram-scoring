"""
Scorer d'influence Instagram basé sur les métriques de base du profil.

Ce scorer évalue l'influence d'un compte Instagram en combinant:
- Nombre de followers
- Ratio followers/following
- Niveau d'activité (nombre de posts)
"""

import numpy as np
from typing import Dict, Any, List
import logging

from ..core.base_scorer import BaseScorer
from ..core.score_registry import register_scorer

logger = logging.getLogger(__name__)


@register_scorer(category='profile')
class InfluenceScorer(BaseScorer):
    """
    Scorer d'influence basé sur les métriques fondamentales Instagram.
    
    Combine trois dimensions principales:
    1. Taille de l'audience (followers)
    2. Sélectivité (ratio followers/following)  
    3. Productivité (nombre de posts)
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
    
    #REQUIRED_FIELDS = ['followers_count', 'following_count', 'posts_count']
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer d'influence.
        
        Args:
            config: Configuration contenant poids et paramètres
        """
        super().__init__(config)
        
        # Poids des composants (défaut si non spécifiés)
        self.weight_followers = self.weights.get('followers', 0.4)
        self.weight_ratio = self.weights.get('ratio', 0.3)
        self.weight_activity = self.weights.get('activity', 0.3)
        
        # Paramètres de normalisation
        self.params = config.get('parameters', {})
        self.max_followers_log = self.params.get('max_followers_log', 6.0)  # 10^6 = 1M
        self.max_ratio = self.params.get('max_ratio', 10.0)
        self.max_posts = self.params.get('max_posts', 1000)
        
        logger.debug(f"InfluenceScorer initialisé: poids=({self.weight_followers}, {self.weight_ratio}, {self.weight_activity})")
    
    def calculate(self, user_data: Dict[str, Any]) -> float:
        """
        Calcule le score d'influence pour un utilisateur.
        
        Args:
            user_data: Données de l'utilisateur contenant followers_count, following_count, posts_count
            
        Returns:
            Score d'influence entre 0 et 1
        """
       # Tentative d'extraction depuis la structure JSON complète d'abord
        user_json = self._safe_get(user_data, 'json', {})
        
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            followers = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)
            following = self._safe_get(user_info, 'edge_follow', {}).get('count', 0)
            posts = self._safe_get(user_info, 'edge_owner_to_timeline_media', {}).get('count', 0)

            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            followers = self._safe_get(user_data, 'nbFollowers', 0)
            following = self._safe_get(user_data, 'nbFollowings', 0)
            posts = self._safe_get(user_data, 'nbPublications', 0)
            
            logger.debug("Utilisation des champs directs (JSON non disponible)")
        
        # Extraction des métriques spécifiques Instagram
        followers = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)
        following = self._safe_get(user_info, 'edge_follow', {}).get('count', 0)
        posts = self._safe_get(user_info, 'edge_owner_to_timeline_media', {}).get('count', 0)
        
        # Calcul des scores composants
        follower_score = self._calculate_follower_score(followers)
        ratio_score = self._calculate_ratio_score(followers, following)
        activity_score = self._calculate_activity_score(posts)
        
        # Score composite pondéré
        influence_score = (
            self.weight_followers * follower_score +
            self.weight_ratio * ratio_score +
            self.weight_activity * activity_score
        )
        
        logger.debug(
            f"Influence calculée: followers={follower_score:.3f}, "
            f"ratio={ratio_score:.3f}, activity={activity_score:.3f} -> {influence_score:.3f}"
        )
        
        return influence_score
    
    def _calculate_follower_score(self, followers: int) -> float:
        """
        Calcule le score basé sur le nombre de followers.
        
        Utilise une échelle logarithmique pour gérer la grande variance
        des nombres de followers (de 0 à des millions).
        
        Args:
            followers: Nombre de followers
            
        Returns:
            Score normalisé entre 0 et 1
        """
        if followers <= 0:
            return 0.0
        
        # Échelle logarithmique: log10(followers + 1)
        log_followers = self._safe_log(followers + 1, base=10)
        
        # Normalisation par rapport au maximum configuré
        score = min(log_followers / self.max_followers_log, 1.0)
        
        return score
    
    def _calculate_ratio_score(self, followers: int, following: int) -> float:
        """
        Calcule le score basé sur le ratio followers/following.
        
        Un ratio élevé indique une sélectivité dans les comptes suivis,
        souvent corrélée avec l'influence et la qualité du contenu.
        
        Args:
            followers: Nombre de followers
            following: Nombre de comptes suivis
            
        Returns:
            Score normalisé entre 0 et 1
        """
        if following == 0:
            # Cas particulier: compte qui ne suit personne
            return 1.0 if followers > 0 else 0.0
        
        if followers == 0:
            return 0.0
        
        # Calcul du ratio avec protection contre division par zéro
        ratio = self._safe_divide(followers, following, default=0.0)
        
        # Normalisation avec saturation au maximum configuré
        score = min(ratio / self.max_ratio, 1.0)
        
        return score
    
    def _calculate_activity_score(self, posts: int) -> float:
        """
        Calcule le score basé sur le niveau d'activité (nombre de posts).
        
        Plus de posts indique un compte actif et engagé,
        mais avec saturation pour éviter de favoriser le spam.
        
        Args:
            posts: Nombre total de posts
            
        Returns:
            Score normalisé entre 0 et 1
        """
        if posts <= 0:
            return 0.0
        
        # Normalisation linéaire avec saturation
        score = min(posts / self.max_posts, 1.0)
        
        return score
    
    
    def get_score_breakdown(self, user_data: Dict[str, Any]) -> Dict[str, float]:
        """
        Fournit une décomposition détaillée du score d'influence.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Dictionnaire avec le détail de chaque composant
        """
        
        user_json = self._safe_get(user_data, 'json', {})
        
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            followers = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)
            following = self._safe_get(user_info, 'edge_follow', {}).get('count', 0)
            posts = self._safe_get(user_info, 'edge_owner_to_timeline_media', {}).get('count', 0)

            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            followers = self._safe_get(user_data, 'nbFollowers', 0)
            following = self._safe_get(user_data, 'nbFollowings', 0)
            posts = self._safe_get(user_data, 'nbPublications', 0)
            
            logger.debug("Utilisation des champs directs (JSON non disponible)")
        
        follower_score = self._calculate_follower_score(followers)
        ratio_score = self._calculate_ratio_score(followers, following)
        activity_score = self._calculate_activity_score(posts)
        
        final_score = (
            self.weight_followers * follower_score +
            self.weight_ratio * ratio_score +
            self.weight_activity * activity_score
        )
        
        return {
            'final_score': final_score,
            'components': {
                'follower_score': {
                    'raw_value': followers,
                    'normalized_score': follower_score,
                    'weight': self.weight_followers,
                    'weighted_contribution': self.weight_followers * follower_score
                },
                'ratio_score': {
                    'raw_ratio': self._safe_divide(followers, following) if following > 0 else float('inf'),
                    'normalized_score': ratio_score,
                    'weight': self.weight_ratio,
                    'weighted_contribution': self.weight_ratio * ratio_score
                },
                'activity_score': {
                    'raw_value': posts,
                    'normalized_score': activity_score,
                    'weight': self.weight_activity,
                    'weighted_contribution': self.weight_activity * activity_score
                }
            }
        }
    
    def analyze_influence_tier(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyse le niveau d'influence et fournit des insights.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Analyse détaillée du niveau d'influence
        """
        score = self.calculate_safe(user_data)
        if score is None:
            return {'error': 'Impossible de calculer le score'}
        
        breakdown = self.get_score_breakdown(user_data)
        user_json = self._safe_get(user_data, 'json', {})
        
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            followers = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)

            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            followers = self._safe_get(user_data, 'nbFollowers', 0)
            
            logger.debug("Utilisation des champs directs (JSON non disponible)")
        
        # Détermination du tier d'influence
        if score >= 0.8:
            tier = 'mega_influencer'
            description = 'Mega-influenceur avec très forte audience'
        elif score >= 0.6:
            tier = 'macro_influencer'  
            description = 'Macro-influenceur avec large audience'
        elif score >= 0.4:
            tier = 'micro_influencer'
            description = 'Micro-influenceur avec audience modérée'
        elif score >= 0.2:
            tier = 'emerging_influencer'
            description = 'Influenceur émergent'
        else:
            tier = 'regular_user'
            description = 'Utilisateur régulier'
        
        # Identification des forces et faiblesses
        components = breakdown.get('components', {})
        strengths = []
        weaknesses = []
        
        for component, data in components.items():
            normalized_score = data.get('normalized_score', 0)
            if normalized_score >= 0.7:
                strengths.append(component)
            elif normalized_score <= 0.3:
                weaknesses.append(component)
        
        # Recommandations d'amélioration
        recommendations = self._generate_recommendations(components)
        
        return {
            'influence_score': score,
            'tier': tier,
            'tier_description': description,
            'follower_count': followers,
            'score_breakdown': breakdown,
            'strengths': strengths,
            'weaknesses': weaknesses,
            'recommendations': recommendations,
            'percentile_estimate': self._estimate_percentile(score)
        }
    
    def _generate_recommendations(self, components: Dict[str, Dict[str, float]]) -> List[str]:
        """Génère des recommandations d'amélioration basées sur les scores."""
        recommendations = []
        
        follower_score = components.get('follower_score', {}).get('normalized_score', 0)
        ratio_score = components.get('ratio_score', {}).get('normalized_score', 0)
        activity_score = components.get('activity_score', {}).get('normalized_score', 0)
        
        if follower_score < 0.5:
            recommendations.append(
                "Développer la stratégie d'acquisition d'audience avec contenu de qualité et engagement"
            )
        
        if ratio_score < 0.5:
            recommendations.append(
                "Optimiser le ratio followers/following en étant plus sélectif dans les comptes suivis"
            )
        
        if activity_score < 0.5:
            recommendations.append(
                "Augmenter la fréquence de publication avec un calendrier éditorial régulier"
            )
        
        return recommendations
    
    def _estimate_percentile(self, score: float) -> int:
        """
        Estime le percentile du score par rapport à la population générale.
        
        Basé sur des observations empiriques de distribution des scores d'influence.
        """
        # Mapping approximatif score -> percentile
        if score >= 0.9:
            return 99
        elif score >= 0.8:
            return 95
        elif score >= 0.7:
            return 90
        elif score >= 0.6:
            return 80
        elif score >= 0.5:
            return 70
        elif score >= 0.4:
            return 60
        elif score >= 0.3:
            return 50
        elif score >= 0.2:
            return 40
        elif score >= 0.1:
            return 30
        else:
            return 20