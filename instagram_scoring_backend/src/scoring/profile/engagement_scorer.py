"""
Scorer d'engagement Instagram basé sur les métriques d'interaction avec l'audience.
Version refactorisée utilisant les DTOs UserEntityDTO et PostEntityDTO.

Ce scorer évalue la qualité de l'engagement d'un compte en analysant:
- Ratio likes/followers
- Ratio commentaires/followers
- Cohérence et régularité de l'engagement
- Qualité des interactions (profondeur des commentaires)
"""

import numpy as np
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import logging
from statistics import mean, median, stdev

from src.scoring.core.score_registry import register_scorer

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

logger = logging.getLogger(__name__)

@register_scorer(category='profile')
class EngagementScorer(BaseScorer):
    """
    Scorer d'engagement basé sur les métriques d'interaction Instagram.
    
    Analyse trois dimensions principales:
    1. Engagement en likes (ratio likes/followers moyen)
    2. Engagement en commentaires (ratio commentaires/followers)
    3. Consistance de l'engagement (régularité, variance)
    
    Score final: combinaison pondérée avec normalisation sigmoid pour gérer les outliers
    """
    
    # Champs requis du DTO
    REQUIRED_USER_FIELDS = ['nbFollowers']
    REQUIRES_POSTS = True  # Nécessite les posts pour calculer l'engagement
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer d'engagement.
        
        Args:
            config: Configuration contenant poids et paramètres
        """
        super().__init__(config)
        
        # Poids des composants
        self.weight_likes_ratio = self.weights.get('likes_ratio', 0.4)
        self.weight_comments_ratio = self.weights.get('comments_ratio', 0.4)
        self.weight_consistency = self.weights.get('consistency', 0.2)
        
        # Paramètres d'analyse
        self.min_posts_for_analysis = self.config.get('min_posts_for_analysis', 5)
        self.engagement_window_days = self.config.get('engagement_window_days', 30)
        self.outlier_threshold = self.config.get('outlier_threshold', 3.0)  # écarts-types
        
        # Seuils de référence pour l'engagement (basés sur benchmarks industrie)
        self.engagement_benchmarks = {
            'excellent_likes_ratio': 0.05,    # 5% des followers
            'good_likes_ratio': 0.03,         # 3% des followers
            'average_likes_ratio': 0.015,     # 1.5% des followers
            'excellent_comments_ratio': 0.005, # 0.5% des followers
            'good_comments_ratio': 0.003,     # 0.3% des followers
            'average_comments_ratio': 0.001   # 0.1% des followers
        }
        
        logger.info(
            f"✓ EngagementScorer initialisé: min_posts={self.min_posts_for_analysis}, "
            f"window={self.engagement_window_days} jours"
        )
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score d'engagement pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur avec métriques
            posts: Liste des posts récents de l'utilisateur
            
        Returns:
            Score d'engagement brut (sera normalisé par BaseScorer)
            
        Raises:
            ScoreCalculationError: Si erreur durant le calcul
        """
        try:
            # Validation des données
            if not posts or len(posts) < self.min_posts_for_analysis:
                logger.debug(
                    f"Pas assez de posts: {len(posts) if posts else 0} < {self.min_posts_for_analysis}"
                )
                return 0.0
            
            # Extraction du nombre de followers
            followers_count = self._extract_followers_count(user)
            
            if followers_count <= 0:
                logger.debug("Pas de followers, engagement non calculable")
                return 0.0
            
            # Filtrage des posts dans la fenêtre temporelle
            recent_posts = self._filter_recent_posts(posts, self.engagement_window_days)
            
            if len(recent_posts) < self.min_posts_for_analysis:
                logger.debug(f"Pas assez de posts récents: {len(recent_posts)}")
                return 0.0
            
            # Calcul des métriques d'engagement
            likes_ratio = self._calculate_likes_engagement_ratio(recent_posts, followers_count)
            comments_ratio = self._calculate_comments_engagement_ratio(recent_posts, followers_count)
            consistency_score = self._calculate_consistency_score(recent_posts, followers_count)
            
            # Score composite pondéré
            engagement_score = (
                self.weight_likes_ratio * likes_ratio +
                self.weight_comments_ratio * comments_ratio +
                self.weight_consistency * consistency_score
            )
            
            logger.debug(
                f"Engagement: likes={likes_ratio:.3f}, comments={comments_ratio:.3f}, "
                f"consistency={consistency_score:.3f} -> {engagement_score:.3f}"
            )
            
            return engagement_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul engagement: {str(e)}",
                e
            )
    
    def _extract_followers_count(self, user: UserEntityDTO) -> int:
        """
        Extrait le nombre de followers depuis le DTO.
        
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
    
    def _filter_recent_posts(self, 
                            posts: List[PostEntityDTO], 
                            days: int) -> List[PostEntityDTO]:
        """
        Filtre les posts dans la fenêtre temporelle spécifiée.
        
        Args:
            posts: Liste complète des posts
            days: Nombre de jours à considérer
            
        Returns:
            Posts dans la fenêtre temporelle
        """
        if not posts:
            return []
        
        # Si days <= 0, retourner tous les posts
        if days <= 0:
            return posts
        
        # Cutoff date avec timezone awareness
        from datetime import timezone as tz
        cutoff_date = datetime.now(tz.utc) - timedelta(days=days)
        
        recent_posts = []
        for post in posts:
            post_date = post.posted_at or post.createdAt
            
            if post_date:
                # Harmonisation des timezones
                if post_date.tzinfo is None:
                    # Si naive, considérer comme UTC
                    post_date = post_date.replace(tzinfo=tz.utc)
                elif cutoff_date.tzinfo is None:
                    cutoff_date = cutoff_date.replace(tzinfo=tz.utc)
                
                if post_date >= cutoff_date:
                    recent_posts.append(post)
        
        # Si aucun post avec date valide, retourner tous les posts
        return recent_posts if recent_posts else posts
    
    def _calculate_likes_engagement_ratio(self, 
                                         posts: List[PostEntityDTO], 
                                         followers_count: int) -> float:
        """
        Calcule le ratio d'engagement en likes.
        
        Args:
            posts: Posts à analyser
            followers_count: Nombre de followers
            
        Returns:
            Score normalisé d'engagement likes
        """
        likes_ratios = []
        
        for post in posts:
            likes_count = post.likesCount or 0
            if likes_count >= 0:
                ratio = likes_count / followers_count
                likes_ratios.append(ratio)
        
        if not likes_ratios:
            return 0.0
        
        # Suppression des outliers
        cleaned_ratios = self._remove_outliers(likes_ratios)
        if not cleaned_ratios:
            cleaned_ratios = likes_ratios
        
        # Ratio moyen
        avg_likes_ratio = mean(cleaned_ratios)
        
        # Normalisation basée sur les benchmarks
        return self._normalize_engagement_ratio(avg_likes_ratio, 'likes')
    
    def _calculate_comments_engagement_ratio(self, 
                                            posts: List[PostEntityDTO], 
                                            followers_count: int) -> float:
        """
        Calcule le ratio d'engagement en commentaires.
        
        Args:
            posts: Posts à analyser
            followers_count: Nombre de followers
            
        Returns:
            Score normalisé d'engagement commentaires
        """
        comments_ratios = []
        
        for post in posts:
            comments_count = post.commentsCount or 0
            if comments_count >= 0:
                ratio = comments_count / followers_count
                comments_ratios.append(ratio)
        
        if not comments_ratios:
            return 0.0
        
        # Suppression des outliers
        cleaned_ratios = self._remove_outliers(comments_ratios)
        if not cleaned_ratios:
            cleaned_ratios = comments_ratios
        
        # Ratio moyen
        avg_comments_ratio = mean(cleaned_ratios)
        
        # Normalisation basée sur les benchmarks
        return self._normalize_engagement_ratio(avg_comments_ratio, 'comments')
    
    def _calculate_consistency_score(self, 
                                    posts: List[PostEntityDTO], 
                                    followers_count: int) -> float:
        """
        Calcule le score de consistance de l'engagement.
        
        Args:
            posts: Posts à analyser
            followers_count: Nombre de followers
            
        Returns:
            Score de consistance normalisé
        """
        if len(posts) < 3:
            return 0.5  # Score neutre si pas assez de posts
        
        # Calcul des ratios d'engagement total par post
        engagement_ratios = []
        
        for post in posts:
            likes = post.likesCount or 0
            comments = post.commentsCount or 0
            
            # Engagement total pondéré (commentaires valent plus)
            total_engagement = likes + (comments * 5)  # 1 commentaire = 5 likes
            ratio = total_engagement / followers_count
            engagement_ratios.append(ratio)
        
        if not engagement_ratios:
            return 0.0
        
        # Calcul de la consistance (inverse du coefficient de variation)
        try:
            avg_ratio = mean(engagement_ratios)
            if avg_ratio == 0:
                return 0.0
            
            std_ratio = stdev(engagement_ratios)
            coefficient_of_variation = std_ratio / avg_ratio
            
            # Consistance: plus le CV est faible, meilleure est la consistance
            # Normalisation: CV typique entre 0.2 (très consistant) et 2.0 (très variable)
            consistency_score = max(0, 1 - (coefficient_of_variation / 2.0))
            return min(consistency_score, 1.0)
            
        except Exception as e:
            logger.debug(f"Erreur calcul consistance: {str(e)}")
            return 0.5
    
    def _remove_outliers(self, values: List[float]) -> List[float]:
        """
        Supprime les outliers statistiques d'une liste de valeurs.
        
        Args:
            values: Liste de valeurs à filtrer
            
        Returns:
            Liste filtrée sans outliers
        """
        if len(values) < 4:
            return values
        
        try:
            avg = mean(values)
            std = stdev(values)
            
            # Filtrage des valeurs dans N écarts-types de la moyenne
            filtered_values = [
                v for v in values 
                if abs(v - avg) <= self.outlier_threshold * std
            ]
            
            return filtered_values if filtered_values else values
            
        except Exception:
            return values
    
    def _normalize_engagement_ratio(self, ratio: float, engagement_type: str) -> float:
        """
        Normalise un ratio d'engagement selon les benchmarks.
        
        Args:
            ratio: Ratio d'engagement brut
            engagement_type: 'likes' ou 'comments'
            
        Returns:
            Score normalisé entre 0 et 1
        """
        if engagement_type == 'likes':
            excellent = self.engagement_benchmarks['excellent_likes_ratio']
            good = self.engagement_benchmarks['good_likes_ratio']
            average = self.engagement_benchmarks['average_likes_ratio']
        else:  # comments
            excellent = self.engagement_benchmarks['excellent_comments_ratio']
            good = self.engagement_benchmarks['good_comments_ratio']
            average = self.engagement_benchmarks['average_comments_ratio']
        
        # Normalisation par paliers
        if ratio >= excellent:
            return 1.0
        elif ratio >= good:
            # Interpolation linéaire entre good et excellent
            return 0.8 + 0.2 * ((ratio - good) / (excellent - good))
        elif ratio >= average:
            # Interpolation linéaire entre average et good
            return 0.5 + 0.3 * ((ratio - average) / (good - average))
        else:
            # Interpolation linéaire entre 0 et average
            return min(0.5 * (ratio / average), 0.5)
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_engagement_breakdown(self, 
                                user: UserEntityDTO, 
                                posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score d'engagement.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse détaillée de l'engagement avec tous les composants
        """
        if not posts:
            return {'error': 'Aucun post fourni pour analyse engagement'}
        
        followers_count = self._extract_followers_count(user)
        
        if followers_count <= 0:
            return {'error': 'Nombre de followers invalide'}
        
        # Filtrage des posts récents
        recent_posts = self._filter_recent_posts(posts, self.engagement_window_days)
        
        if len(recent_posts) < self.min_posts_for_analysis:
            return {
                'error': f'Pas assez de posts récents ({len(recent_posts)} < {self.min_posts_for_analysis})'
            }
        
        # Calcul des métriques détaillées
        likes_ratios = []
        comments_ratios = []
        engagement_ratios = []
        
        for post in recent_posts:
            likes = post.likesCount or 0
            comments = post.commentsCount or 0
            
            likes_ratio = likes / followers_count
            comments_ratio = comments / followers_count
            total_engagement = likes + (comments * 5)
            total_ratio = total_engagement / followers_count
            
            likes_ratios.append(likes_ratio)
            comments_ratios.append(comments_ratio)
            engagement_ratios.append(total_ratio)
        
        # Statistiques agrégées
        avg_likes_ratio = mean(likes_ratios) if likes_ratios else 0
        avg_comments_ratio = mean(comments_ratios) if comments_ratios else 0
        avg_engagement_ratio = mean(engagement_ratios) if engagement_ratios else 0
        
        # Calcul des scores normalisés
        likes_score = self._normalize_engagement_ratio(avg_likes_ratio, 'likes')
        comments_score = self._normalize_engagement_ratio(avg_comments_ratio, 'comments')
        consistency_score = self._calculate_consistency_score(recent_posts, followers_count)
        
        final_score = (
            self.weight_likes_ratio * likes_score +
            self.weight_comments_ratio * comments_score +
            self.weight_consistency * consistency_score
        )
        
        return {
            'final_score': final_score,
            'analysis_period': {
                'days_analyzed': self.engagement_window_days,
                'posts_analyzed': len(recent_posts),
                'total_posts_available': len(posts)
            },
            'raw_metrics': {
                'avg_likes_ratio': avg_likes_ratio,
                'avg_comments_ratio': avg_comments_ratio,
                'avg_total_engagement_ratio': avg_engagement_ratio,
                'followers_count': followers_count,
                'avg_likes_per_post': avg_likes_ratio * followers_count,
                'avg_comments_per_post': avg_comments_ratio * followers_count
            },
            'component_scores': {
                'likes_engagement': {
                    'score': likes_score,
                    'weight': self.weight_likes_ratio,
                    'contribution': self.weight_likes_ratio * likes_score,
                    'description': 'Engagement en likes par rapport aux followers'
                },
                'comments_engagement': {
                    'score': comments_score,
                    'weight': self.weight_comments_ratio,
                    'contribution': self.weight_comments_ratio * comments_score,
                    'description': 'Engagement en commentaires par rapport aux followers'
                },
                'consistency': {
                    'score': consistency_score,
                    'weight': self.weight_consistency,
                    'contribution': self.weight_consistency * consistency_score,
                    'description': 'Régularité de l\'engagement entre les posts'
                }
            },
            'benchmark_comparison': self._compare_to_benchmarks(avg_likes_ratio, avg_comments_ratio),
            'engagement_assessment': self._assess_engagement_level(final_score, avg_likes_ratio, avg_comments_ratio),
            'user_info': {
                'username': user.name,
                'followers': followers_count,
                'total_posts': user.nbPublications
            }
        }
    
    def _compare_to_benchmarks(self, likes_ratio: float, comments_ratio: float) -> Dict[str, str]:
        """
        Compare les ratios aux benchmarks industrie.
        
        Args:
            likes_ratio: Ratio moyen de likes
            comments_ratio: Ratio moyen de commentaires
            
        Returns:
            Comparaison avec les benchmarks
        """
        likes_level = 'below_average'
        if likes_ratio >= self.engagement_benchmarks['excellent_likes_ratio']:
            likes_level = 'excellent'
        elif likes_ratio >= self.engagement_benchmarks['good_likes_ratio']:
            likes_level = 'good'
        elif likes_ratio >= self.engagement_benchmarks['average_likes_ratio']:
            likes_level = 'average'
        
        comments_level = 'below_average'
        if comments_ratio >= self.engagement_benchmarks['excellent_comments_ratio']:
            comments_level = 'excellent'
        elif comments_ratio >= self.engagement_benchmarks['good_comments_ratio']:
            comments_level = 'good'
        elif comments_ratio >= self.engagement_benchmarks['average_comments_ratio']:
            comments_level = 'average'
        
        return {
            'likes_engagement_level': likes_level,
            'comments_engagement_level': comments_level,
            'overall_benchmark_assessment': self._assess_overall_benchmark(likes_level, comments_level)
        }
    
    def _assess_overall_benchmark(self, likes_level: str, comments_level: str) -> str:
        """Évalue le niveau global par rapport aux benchmarks."""
        levels_map = {
            'excellent': 3,
            'good': 2,
            'average': 1,
            'below_average': 0
        }
        
        avg_level = (levels_map.get(likes_level, 0) + levels_map.get(comments_level, 0)) / 2
        
        if avg_level >= 2.5:
            return 'Excellent - Bien au-dessus des standards industrie'
        elif avg_level >= 1.5:
            return 'Bon - Au-dessus de la moyenne'
        elif avg_level >= 0.5:
            return 'Moyen - Dans la moyenne industrie'
        else:
            return 'Faible - En dessous des standards'
    
    def _assess_engagement_level(self, 
                                score: float, 
                                likes_ratio: float, 
                                comments_ratio: float) -> Dict[str, Any]:
        """
        Évalue le niveau d'engagement global.
        
        Args:
            score: Score d'engagement final
            likes_ratio: Ratio moyen de likes
            comments_ratio: Ratio moyen de commentaires
            
        Returns:
            Évaluation détaillée du niveau d'engagement
        """
        # Classification du niveau d'engagement
        if score >= 0.8:
            tier = 'exceptional'
            description = 'Engagement exceptionnel - Communauté très active et impliquée'
        elif score >= 0.6:
            tier = 'high'
            description = 'Fort engagement - Bonne interaction avec l\'audience'
        elif score >= 0.4:
            tier = 'moderate'
            description = 'Engagement modéré - Interaction standard'
        elif score >= 0.2:
            tier = 'low'
            description = 'Faible engagement - Audience peu active'
        else:
            tier = 'very_low'
            description = 'Très faible engagement - Communauté inactive'
        
        # Qualité de l'engagement (ratio commentaires/likes)
        engagement_quality = self._assess_engagement_quality(comments_ratio, likes_ratio)
        
        return {
            'tier': tier,
            'description': description,
            'engagement_quality': engagement_quality,
            'audience_activity_level': self._assess_audience_activity_level(likes_ratio, comments_ratio)
        }
    
    def _assess_engagement_quality(self, comments_ratio: float, likes_ratio: float) -> Dict[str, str]:
        """
        Évalue la qualité de l'engagement basée sur le ratio commentaires/likes.
        
        Args:
            comments_ratio: Ratio de commentaires
            likes_ratio: Ratio de likes
            
        Returns:
            Évaluation de la qualité
        """
        if likes_ratio == 0:
            return {
                'level': 'no_engagement',
                'description': 'Aucun engagement détectable'
            }
        
        comment_like_ratio = comments_ratio / likes_ratio
        
        if comment_like_ratio >= 0.1:  # 1 commentaire pour 10 likes ou mieux
            level = 'high_quality'
            description = 'Engagement de haute qualité avec nombreux commentaires'
        elif comment_like_ratio >= 0.05:  # 1 commentaire pour 20 likes
            level = 'good_quality'
            description = 'Bonne qualité d\'engagement, audience participative'
        elif comment_like_ratio >= 0.02:  # 1 commentaire pour 50 likes
            level = 'average_quality'
            description = 'Qualité d\'engagement moyenne'
        else:
            level = 'surface_level'
            description = 'Engagement superficiel, principalement des likes'
        
        return {
            'level': level,
            'description': description,
            'comment_like_ratio': comment_like_ratio
        }
    
    def _assess_audience_activity_level(self, likes_ratio: float, comments_ratio: float) -> Dict[str, Any]:
        """
        Évalue le niveau d'activité de l'audience.
        
        Args:
            likes_ratio: Ratio de likes
            comments_ratio: Ratio de commentaires
            
        Returns:
            Évaluation de l'activité de l'audience
        """
        # Score d'activité global de l'audience
        activity_score = (likes_ratio * 100) + (comments_ratio * 1000)  # Pondération différente
        
        if activity_score >= 5:
            activity_level = 'very_active'
            description = 'Audience très active et engagée'
        elif activity_score >= 3:
            activity_level = 'active'
            description = 'Audience active avec bon niveau d\'interaction'
        elif activity_score >= 1.5:
            activity_level = 'moderately_active'
            description = 'Audience modérément active'
        elif activity_score >= 0.5:
            activity_level = 'passive'
            description = 'Audience plutôt passive'
        else:
            activity_level = 'very_passive'
            description = 'Audience très passive, peu d\'interaction'
        
        return {
            'activity_level': activity_level,
            'description': description,
            'activity_score': activity_score
        }
    
    def analyze_engagement_trends(self, 
                                 user: UserEntityDTO, 
                                 posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse les tendances temporelles d'engagement.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse des tendances d'engagement dans le temps
        """
        if not posts or len(posts) < 5:
            return {'insufficient_data': True, 'message': 'Pas assez de posts pour analyse de tendance'}
        
        followers_count = self._extract_followers_count(user)
        
        # Tri par date (plus récent en premier)
        sorted_posts = sorted(
            [p for p in posts if p.posted_at or p.createdAt],
            key=lambda p: p.posted_at or p.createdAt,
            reverse=True
        )
        
        if len(sorted_posts) < 5:
            return {'insufficient_data': True, 'message': 'Pas assez de posts avec dates valides'}
        
        # Division en deux groupes: récents vs anciens
        mid_point = len(sorted_posts) // 2
        recent_half = sorted_posts[:mid_point]
        older_half = sorted_posts[mid_point:]
        
        # Calcul de l'engagement moyen pour chaque période
        recent_engagement = self._calculate_avg_engagement_ratio(recent_half, followers_count)
        older_engagement = self._calculate_avg_engagement_ratio(older_half, followers_count)
        
        # Détermination de la tendance
        if older_engagement == 0:
            trend = 'unknown'
            trend_description = 'Tendance indéterminable'
            change_percentage = 0
        elif recent_engagement > older_engagement * 1.1:
            trend = 'improving'
            trend_description = 'Engagement en amélioration'
            change_percentage = ((recent_engagement - older_engagement) / older_engagement * 100)
        elif recent_engagement < older_engagement * 0.9:
            trend = 'declining'
            trend_description = 'Engagement en baisse'
            change_percentage = ((recent_engagement - older_engagement) / older_engagement * 100)
        else:
            trend = 'stable'
            trend_description = 'Engagement stable'
            change_percentage = ((recent_engagement - older_engagement) / older_engagement * 100)
        
        return {
            'trend': trend,
            'trend_description': trend_description,
            'recent_avg_engagement': recent_engagement,
            'older_avg_engagement': older_engagement,
            'change_percentage': change_percentage,
            'recent_period_posts': len(recent_half),
            'older_period_posts': len(older_half),
            'recommendation': self._get_trend_recommendation(trend, change_percentage)
        }
    
    def _calculate_avg_engagement_ratio(self, 
                                       posts: List[PostEntityDTO], 
                                       followers_count: int) -> float:
        """
        Calcule le ratio d'engagement moyen pour une liste de posts.
        
        Args:
            posts: Liste de posts
            followers_count: Nombre de followers
            
        Returns:
            Ratio d'engagement moyen
        """
        if not posts or followers_count <= 0:
            return 0.0
        
        total_engagement = 0
        for post in posts:
            likes = post.likesCount or 0
            comments = post.commentsCount or 0
            total_engagement += likes + (comments * 5)  # Commentaires pondérés
        
        return total_engagement / (len(posts) * followers_count)
    
    def _get_trend_recommendation(self, trend: str, change_percentage: float) -> str:
        """Génère une recommandation basée sur la tendance."""
        if trend == 'improving':
            return "Excellent! Continuez la stratégie actuelle qui génère de bons résultats"
        elif trend == 'declining':
            if abs(change_percentage) > 20:
                return "Attention: baisse significative. Analysez les posts performants et ajustez la stratégie"
            else:
                return "Légère baisse. Testez de nouveaux formats et horaires de publication"
        elif trend == 'stable':
            return "Engagement stable. Envisagez de tester de nouvelles approches pour progresser"
        else:
            return "Données insuffisantes pour recommandation spécifique"
    
    def generate_engagement_recommendations(self, 
                                           user: UserEntityDTO, 
                                           posts: Optional[List[PostEntityDTO]] = None) -> List[str]:
        """
        Génère des recommandations personnalisées pour améliorer l'engagement.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Liste de recommandations actionnables
        """
        breakdown = self.get_engagement_breakdown(user, posts)
        
        if 'error' in breakdown:
            return ["Données insuffisantes pour générer des recommandations"]
        
        recommendations = []
        
        component_scores = breakdown.get('component_scores', {})
        raw_metrics = breakdown.get('raw_metrics', {})
        
        likes_score = component_scores.get('likes_engagement', {}).get('score', 0)
        comments_score = component_scores.get('comments_engagement', {}).get('score', 0)
        consistency_score = component_scores.get('consistency', {}).get('score', 0)
        
        avg_likes_ratio = raw_metrics.get('avg_likes_ratio', 0)
        avg_comments_ratio = raw_metrics.get('avg_comments_ratio', 0)
        
        # Recommandations basées sur les scores de composants
        if likes_score < 0.5:
            recommendations.append(
                "📈 Améliorer l'engagement en likes: créer du contenu plus visuel, émotionnel et inspirant"
            )
            recommendations.append(
                "💡 Utiliser des call-to-action pour encourager les likes (questions, sondages stories)"
            )
            recommendations.append(
                "🎨 Tester différents formats visuels (carrousels, reels, photos de qualité)"
            )
        
        if comments_score < 0.5:
            recommendations.append(
                "💬 Stimuler les commentaires: poser des questions ouvertes dans les captions"
            )
            recommendations.append(
                "🤝 Répondre systématiquement aux commentaires pour encourager l'interaction"
            )
            recommendations.append(
                "🎯 Créer du contenu qui suscite le débat ou partage d'expériences personnelles"
            )
        
        if consistency_score < 0.5:
            recommendations.append(
                "📊 Améliorer la régularité: maintenir une qualité constante de contenu"
            )
            recommendations.append(
                "🔍 Analyser les posts les plus performants pour reproduire les éléments efficaces"
            )
            recommendations.append(
                "📅 Établir un calendrier éditorial pour assurer la cohérence"
            )
        
        # Recommandations basées sur les ratios absolus
        if avg_likes_ratio < 0.01:  # Moins de 1%
            recommendations.append(
                "⚠️ Engagement très faible: revoir la stratégie globale de contenu et les heures de publication"
            )
            recommendations.append(
                "🎯 Identifier votre audience cible et adapter le contenu à leurs intérêts"
            )
        
        if avg_comments_ratio < 0.001:  # Moins de 0.1%
            recommendations.append(
                "📢 Commentaires quasi inexistants: créer du contenu qui invite à la conversation"
            )
            recommendations.append(
                "🌟 Partager des stories de vie, poser des questions personnelles à votre audience"
            )
        
        # Recommandations sur la qualité de l'engagement
        engagement_quality = breakdown.get('engagement_assessment', {}).get('engagement_quality', {})
        quality_level = engagement_quality.get('level', '')
        
        if quality_level == 'surface_level':
            recommendations.append(
                "🎭 Engagement superficiel détecté: créer du contenu plus profond qui suscite la réflexion"
            )
            recommendations.append(
                "📖 Raconter des histoires authentiques pour créer une connexion émotionnelle"
            )
        
        # Analyse des tendances si possible
        if posts and len(posts) >= 5:
            trends = self.analyze_engagement_trends(user, posts)
            if not trends.get('insufficient_data') and trends.get('trend') == 'declining':
                recommendations.append(
                    f"📉 Tendance à la baisse détectée ({trends.get('change_percentage', 0):.1f}%): "
                    "urgence de rafraîchir la stratégie de contenu"
                )
        
        # Si aucune recommandation spécifique, donner des conseils généraux
        if not recommendations:
            recommendations.append(
                "✅ Bon niveau d'engagement! Continuez à maintenir la qualité et la régularité"
            )
            recommendations.append(
                "🚀 Pour progresser davantage: testez de nouveaux formats et analysez les performances"
            )
            recommendations.append(
                "🔄 Restez attentif aux évolutions de l'algorithme et aux tendances de votre niche"
            )
        
        return recommendations
    
    def analyze_content_performance(self, 
                                   user: UserEntityDTO, 
                                   posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse la performance du contenu pour identifier les patterns.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse détaillée de la performance du contenu
        """
        if not posts or len(posts) < 3:
            return {'insufficient_data': True, 'message': 'Pas assez de posts pour analyse de performance'}
        
        followers_count = self._extract_followers_count(user)
        
        if followers_count <= 0:
            return {'error': 'Nombre de followers invalide'}
        
        # Calcul des métriques par post
        post_performances = []
        for post in posts:
            likes = post.likesCount or 0
            comments = post.commentsCount or 0
            engagement_ratio = (likes + comments * 5) / followers_count
            
            post_performances.append({
                'post_id': post.id,
                'shortcode': post.shortcode,
                'engagement_ratio': engagement_ratio,
                'likes': likes,
                'comments': comments,
                'media_type': post.mediaType or 'unknown',
                'is_video': post.isVideo or False,
                'posted_at': post.posted_at or post.createdAt,
                'caption_length': len(post.caption) if post.caption else 0,
                'hashtags_count': len(post.hashtags) if post.hashtags else 0
            })
        
        # Identification des posts les plus et moins performants
        sorted_posts = sorted(post_performances, key=lambda x: x['engagement_ratio'], reverse=True)
        
        top_posts = sorted_posts[:min(3, len(sorted_posts))]
        bottom_posts = sorted_posts[-min(3, len(sorted_posts)):]
        
        # Analyse des types de contenu les plus performants
        media_type_performance = {}
        for post in post_performances:
            media_type = post['media_type']
            if media_type not in media_type_performance:
                media_type_performance[media_type] = []
            media_type_performance[media_type].append(post['engagement_ratio'])
        
        # Moyennes par type de média
        avg_performance_by_type = {
            media_type: {
                'avg_engagement': mean(ratios),
                'count': len(ratios),
                'best_engagement': max(ratios),
                'worst_engagement': min(ratios)
            }
            for media_type, ratios in media_type_performance.items()
        }
        
        # Analyse vidéo vs photo
        video_posts = [p for p in post_performances if p.get('is_video')]
        photo_posts = [p for p in post_performances if not p.get('is_video')]
        
        video_vs_photo = {
            'video_avg_engagement': mean([p['engagement_ratio'] for p in video_posts]) if video_posts else 0,
            'photo_avg_engagement': mean([p['engagement_ratio'] for p in photo_posts]) if photo_posts else 0,
            'video_count': len(video_posts),
            'photo_count': len(photo_posts),
            'better_format': 'video' if (video_posts and photo_posts and 
                mean([p['engagement_ratio'] for p in video_posts]) > mean([p['engagement_ratio'] for p in photo_posts]))
                else 'photo' if photo_posts else 'unknown'
        }
        
        # Analyse de la variance de performance
        all_engagement_ratios = [p['engagement_ratio'] for p in post_performances]
        performance_variance = stdev(all_engagement_ratios) if len(all_engagement_ratios) > 1 else 0
        
        # Identification des facteurs de succès
        success_factors = self._identify_success_factors(top_posts, bottom_posts)
        
        return {
            'top_performing_posts': [
                {
                    'post_id': p['post_id'],
                    'shortcode': p['shortcode'],
                    'engagement_ratio': p['engagement_ratio'],
                    'likes': p['likes'],
                    'comments': p['comments'],
                    'media_type': p['media_type']
                }
                for p in top_posts
            ],
            'lowest_performing_posts': [
                {
                    'post_id': p['post_id'],
                    'shortcode': p['shortcode'],
                    'engagement_ratio': p['engagement_ratio'],
                    'likes': p['likes'],
                    'comments': p['comments'],
                    'media_type': p['media_type']
                }
                for p in bottom_posts
            ],
            'performance_by_media_type': avg_performance_by_type,
            'video_vs_photo_analysis': video_vs_photo,
            'performance_consistency': {
                'variance': performance_variance,
                'consistency_level': 'high' if performance_variance < 0.01 else 'medium' if performance_variance < 0.03 else 'low'
            },
            'success_factors': success_factors,
            'total_posts_analyzed': len(post_performances),
            'avg_engagement_all_posts': mean(all_engagement_ratios)
        }
    
    def _identify_success_factors(self, 
                                 top_posts: List[Dict[str, Any]], 
                                 bottom_posts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Identifie les facteurs de succès en comparant les meilleurs et pires posts.
        
        Args:
            top_posts: Posts les plus performants
            bottom_posts: Posts les moins performants
            
        Returns:
            Analyse des facteurs de succès
        """
        if not top_posts or not bottom_posts:
            return {'insufficient_data': True}
        
        # Analyse de la longueur des captions
        top_caption_length = mean([p.get('caption_length', 0) for p in top_posts])
        bottom_caption_length = mean([p.get('caption_length', 0) for p in bottom_posts])
        
        # Analyse du nombre de hashtags
        top_hashtags = mean([p.get('hashtags_count', 0) for p in top_posts])
        bottom_hashtags = mean([p.get('hashtags_count', 0) for p in bottom_posts])
        
        # Type de média dominant
        top_media_types = [p.get('media_type', 'unknown') for p in top_posts]
        top_media_counter = {}
        for media_type in top_media_types:
            top_media_counter[media_type] = top_media_counter.get(media_type, 0) + 1
        most_successful_media = max(top_media_counter.items(), key=lambda x: x[1])[0] if top_media_counter else 'unknown'
        
        factors = {
            'caption_length_insight': {
                'top_avg': top_caption_length,
                'bottom_avg': bottom_caption_length,
                'recommendation': 'Captions plus longues performent mieux' if top_caption_length > bottom_caption_length * 1.2
                    else 'Captions courtes performent mieux' if bottom_caption_length > top_caption_length * 1.2
                    else 'Longueur de caption n\'est pas un facteur déterminant'
            },
            'hashtags_insight': {
                'top_avg': top_hashtags,
                'bottom_avg': bottom_hashtags,
                'recommendation': f'Utiliser environ {int(top_hashtags)} hashtags semble optimal'
                    if top_hashtags > bottom_hashtags * 1.2
                    else 'Nombre de hashtags ne semble pas être un facteur clé'
            },
            'media_type_insight': {
                'most_successful_type': most_successful_media,
                'recommendation': f'Le format {most_successful_media} performe le mieux'
            }
        }
        
        return factors
    
    def get_comprehensive_engagement_analysis(self, 
                                             user: UserEntityDTO, 
                                             posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse complète et exhaustive de l'engagement avec tous les insights disponibles.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse complète de l'engagement avec recommandations
        """
        # Score et décomposition de base
        breakdown = self.get_engagement_breakdown(user, posts)
        
        if 'error' in breakdown:
            return breakdown
        
        # Analyse des tendances temporelles
        trends = self.analyze_engagement_trends(user, posts)
        
        # Analyse de la performance du contenu
        content_performance = self.analyze_content_performance(user, posts)
        
        # Génération des recommandations
        recommendations = self.generate_engagement_recommendations(user, posts)
        
        # Classification du niveau d'engagement
        final_score = breakdown.get('final_score', 0)
        engagement_assessment = breakdown.get('engagement_assessment', {})
        
        return {
            'summary': {
                'engagement_score': final_score,
                'engagement_tier': engagement_assessment.get('tier', 'unknown'),
                'tier_description': engagement_assessment.get('description', ''),
                'overall_assessment': self._get_overall_assessment(final_score)
            },
            'detailed_breakdown': breakdown,
            'trends_analysis': trends,
            'content_performance': content_performance,
            'recommendations': recommendations,
            'key_metrics': {
                'avg_likes_per_post': breakdown.get('raw_metrics', {}).get('avg_likes_per_post', 0),
                'avg_comments_per_post': breakdown.get('raw_metrics', {}).get('avg_comments_per_post', 0),
                'engagement_quality': engagement_assessment.get('engagement_quality', {}).get('level', 'unknown'),
                'audience_activity': engagement_assessment.get('audience_activity_level', {}).get('activity_level', 'unknown')
            },
            'benchmarking': breakdown.get('benchmark_comparison', {}),
            'actionable_insights': self._generate_actionable_insights(breakdown, trends, content_performance),
            'user_info': breakdown.get('user_info', {})
        }
    
    def _get_overall_assessment(self, score: float) -> str:
        """Génère une évaluation globale textuelle."""
        if score >= 0.8:
            return "Excellente performance d'engagement. Votre communauté est très active et impliquée."
        elif score >= 0.6:
            return "Bonne performance d'engagement. Vous avez une audience engagée avec marge d'amélioration."
        elif score >= 0.4:
            return "Performance d'engagement modérée. Il y a un potentiel significatif d'amélioration."
        elif score >= 0.2:
            return "Performance d'engagement faible. Une révision de la stratégie de contenu est recommandée."
        else:
            return "Performance d'engagement très faible. Une refonte complète de la stratégie est nécessaire."
    
    def _generate_actionable_insights(self, 
                                     breakdown: Dict[str, Any], 
                                     trends: Dict[str, Any], 
                                     content_performance: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Génère des insights actionnables basés sur toutes les analyses.
        
        Args:
            breakdown: Décomposition de l'engagement
            trends: Analyse des tendances
            content_performance: Analyse de la performance du contenu
            
        Returns:
            Liste d'insights avec actions recommandées
        """
        insights = []
        
        # Insight sur les tendances
        if not trends.get('insufficient_data'):
            trend = trends.get('trend')
            if trend == 'declining':
                insights.append({
                    'category': 'trend',
                    'insight': f"Votre engagement est en baisse de {abs(trends.get('change_percentage', 0)):.1f}%",
                    'action': "Analysez vos posts récents et revenez aux formats qui fonctionnaient mieux auparavant",
                    'priority': 'high'
                })
            elif trend == 'improving':
                insights.append({
                    'category': 'trend',
                    'insight': f"Votre engagement s'améliore (+{trends.get('change_percentage', 0):.1f}%)",
                    'action': "Continuez sur cette lancée et documentez ce qui fonctionne pour reproduire le succès",
                    'priority': 'medium'
                })
        
        # Insight sur le type de contenu
        if not content_performance.get('insufficient_data'):
            video_vs_photo = content_performance.get('video_vs_photo_analysis', {})
            better_format = video_vs_photo.get('better_format')
            
            if better_format and better_format != 'unknown':
                video_avg = video_vs_photo.get('video_avg_engagement', 0)
                photo_avg = video_vs_photo.get('photo_avg_engagement', 0)
                diff_pct = abs(video_avg - photo_avg) / max(video_avg, photo_avg, 0.0001) * 100
                
                if diff_pct > 20:
                    insights.append({
                        'category': 'content_format',
                        'insight': f"Les {better_format}s performent {diff_pct:.0f}% mieux que l'autre format",
                        'action': f"Priorisez les {better_format}s dans votre calendrier éditorial",
                        'priority': 'high'
                    })
        
        # Insight sur la consistance
        component_scores = breakdown.get('component_scores', {})
        consistency_score = component_scores.get('consistency', {}).get('score', 0)
        
        if consistency_score < 0.5:
            insights.append({
                'category': 'consistency',
                'insight': "Votre engagement varie beaucoup d'un post à l'autre",
                'action': "Établissez un standard de qualité minimum et un processus de validation avant publication",
                'priority': 'medium'
            })
        
        # Insight sur les facteurs de succès
        success_factors = content_performance.get('success_factors', {})
        if not success_factors.get('insufficient_data'):
            media_insight = success_factors.get('media_type_insight', {})
            insights.append({
                'category': 'success_factors',
                'insight': media_insight.get('recommendation', 'Analysez vos meilleurs posts'),
                'action': "Reproduisez les éléments des posts les plus performants",
                'priority': 'high'
            })
        
        # Insight sur la qualité de l'engagement
        engagement_quality = breakdown.get('engagement_assessment', {}).get('engagement_quality', {})
        quality_level = engagement_quality.get('level', '')
        
        if quality_level == 'surface_level':
            insights.append({
                'category': 'engagement_quality',
                'insight': "Votre audience like mais ne commente pas",
                'action': "Posez des questions ouvertes en caption et créez du contenu qui suscite le débat",
                'priority': 'high'
            })
        
        return insights