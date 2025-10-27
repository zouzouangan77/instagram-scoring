"""
Scorer d'influence Instagram basé sur les métriques de base du profil.
Version refactorisée utilisant les DTOs UserEntityDTO et PostEntityDTO.

Ce scorer évalue l'influence d'un compte Instagram en combinant:
- Nombre de followers
- Ratio followers/following
- Niveau d'activité (nombre de posts)
"""

import numpy as np
from typing import Dict, Any, List, Optional
import logging

from src.scoring.core.score_registry import register_scorer

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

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
    
    # Champs requis du DTO
    REQUIRED_USER_FIELDS = ['nbFollowers', 'nbFollowings', 'nbPublications']
    REQUIRES_POSTS = False  # Les métriques sont dans le user, pas besoin des posts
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
        self.max_followers_log = self. config.get('max_followers_log', 0.6)  # 10^6 = 1M
        self.max_ratio = self.config.get('max_ratio', 10.0)
        self.max_posts = self.config.get('max_posts', 1000)
        
        logger.info(
            f"✓ InfluenceScorer initialisé: poids=(followers={self.weight_followers}, "
            f"ratio={self.weight_ratio}, activity={self.weight_activity})"
        )
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score d'influence pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur avec métriques Instagram
            posts: Liste des posts (non utilisée pour ce scorer)
            
        Returns:
            Score d'influence brut (sera normalisé par BaseScorer)
            
        Raises:
            ScoreCalculationError: Si erreur durant le calcul
        """
        try:
            # Extraction des métriques depuis le DTO
            followers = self._extract_followers_count(user)
            following = self._extract_following_count(user)
            posts_count = self._extract_posts_count(user)
            
            # Calcul des scores composants
            follower_score = self._calculate_follower_score(followers)
            ratio_score = self._calculate_ratio_score(followers, following)
            activity_score = self._calculate_activity_score(posts_count)
            
            # Score composite pondéré
            influence_score = (
                self.weight_followers * follower_score +
                self.weight_ratio * ratio_score +
                self.weight_activity * activity_score
            )
            
            logger.debug(
                f"Influence: followers={follower_score:.3f}, "
                f"ratio={ratio_score:.3f}, activity={activity_score:.3f} -> {influence_score:.3f}"
            )
            
            return influence_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul influence: {str(e)}",
                e
            )
    
    def _extract_followers_count(self, user: UserEntityDTO) -> int:
        """
        Extrait le nombre de followers depuis le DTO.
        Essaie d'abord nbFollowers, puis json_data si disponible.
        
        Args:
            user: DTO de l'utilisateur
            
        Returns:
            Nombre de followers
        """
        # Priorité aux champs directs
        if user.nbFollowers is not None and user.nbFollowers > 0:
            return user.nbFollowers
        
        # Fallback sur json_data si disponible
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                followers = user_info.get('edge_followed_by', {}).get('count', 0)
                if followers > 0:
                    return followers
            except (AttributeError, TypeError):
                pass
        
        return 0
    
    def _extract_following_count(self, user: UserEntityDTO) -> int:
        """
        Extrait le nombre de comptes suivis depuis le DTO.
        
        Args:
            user: DTO de l'utilisateur
            
        Returns:
            Nombre de comptes suivis
        """
        # Priorité aux champs directs
        if user.nbFollowings is not None and user.nbFollowings > 0:
            return user.nbFollowings
        
        # Fallback sur json_data si disponible
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                following = user_info.get('edge_follow', {}).get('count', 0)
                if following > 0:
                    return following
            except (AttributeError, TypeError):
                pass
        
        return 0
    
    def _extract_posts_count(self, user: UserEntityDTO) -> int:
        """
        Extrait le nombre de posts depuis le DTO.
        
        Args:
            user: DTO de l'utilisateur
            
        Returns:
            Nombre de posts
        """
        # Priorité aux champs directs
        if user.nbPublications is not None and user.nbPublications > 0:
            return user.nbPublications
        
        # Fallback sur json_data si disponible
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                posts = user_info.get('edge_owner_to_timeline_media', {}).get('count', 0)
                if posts > 0:
                    return posts
            except (AttributeError, TypeError):
                pass
        
        return 0
    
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
        log_followers = np.log10(followers + 1)
        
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
        ratio = self.safe_divide(followers, following)
        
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
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_influence_breakdown(self, 
                               user: UserEntityDTO,
                               posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score d'influence.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts (non utilisée)
            
        Returns:
            Analyse détaillée de l'influence avec tous les composants
        """
        # Extraction des métriques
        followers = self._extract_followers_count(user)
        following = self._extract_following_count(user)
        posts_count = self._extract_posts_count(user)
        
        # Calcul des scores composants
        follower_score = self._calculate_follower_score(followers)
        ratio_score = self._calculate_ratio_score(followers, following)
        activity_score = self._calculate_activity_score(posts_count)
        
        # Score final
        final_score = (
            self.weight_followers * follower_score +
            self.weight_ratio * ratio_score +
            self.weight_activity * activity_score
        )
        
        # Calcul du ratio réel
        actual_ratio = self.safe_divide(followers, following) if following > 0 else float('inf')
        
        return {
            'final_score': final_score,
            'component_scores': {
                'follower_score': {
                    'raw_value': followers,
                    'normalized_score': follower_score,
                    'weight': self.weight_followers,
                    'contribution': self.weight_followers * follower_score,
                    'description': 'Score basé sur la taille de l\'audience'
                },
                'ratio_score': {
                    'raw_ratio': actual_ratio,
                    'normalized_score': ratio_score,
                    'weight': self.weight_ratio,
                    'contribution': self.weight_ratio * ratio_score,
                    'description': 'Score basé sur le ratio followers/following'
                },
                'activity_score': {
                    'raw_value': posts_count,
                    'normalized_score': activity_score,
                    'weight': self.weight_activity,
                    'contribution': self.weight_activity * activity_score,
                    'description': 'Score basé sur le nombre de posts'
                }
            },
            'metrics': {
                'followers': followers,
                'following': following,
                'posts': posts_count,
                'ratio': actual_ratio
            },
            'influence_assessment': self._assess_influence_level(final_score, followers),
            'user_info': {
                'username': user.name,
                'has_category': user.category is not None,
                'category': user.category
            }
        }
    
    def _assess_influence_level(self, score: float, followers: int) -> Dict[str, Any]:
        """
        Évalue le niveau d'influence basé sur le score et les followers.
        
        Args:
            score: Score d'influence (0-1)
            followers: Nombre de followers
            
        Returns:
            Dictionnaire avec niveau et description
        """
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
        
        # Classification additionnelle par nombre de followers
        if followers >= 1_000_000:
            follower_tier = 'mega'
        elif followers >= 100_000:
            follower_tier = 'macro'
        elif followers >= 10_000:
            follower_tier = 'micro'
        elif followers >= 1_000:
            follower_tier = 'nano'
        else:
            follower_tier = 'regular'
        
        return {
            'tier': tier,
            'description': description,
            'follower_tier': follower_tier,
            'percentile_estimate': self._estimate_percentile(score)
        }
    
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