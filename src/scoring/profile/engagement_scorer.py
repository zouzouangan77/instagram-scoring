"""
Scorer d'engagement Instagram basé sur les métriques d'interaction avec l'audience.

Ce scorer évalue la qualité de l'engagement d'un compte en analysant:
- Ratio likes/followers
- Ratio commentaires/followers
- Cohérence et régularité de l'engagement
- Qualité des interactions (profondeur des commentaires)
"""

import numpy as np
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta, timezone
import logging
from statistics import mean, median, stdev



from ..core.base_scorer import BaseScorer
from ..core.score_registry import register_scorer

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
    
    #REQUIRED_FIELDS = ['recent_posts', 'followers_count']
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
        self.params = config.get('parameters', {})
        self.min_posts_for_analysis = self.params.get('min_posts_for_analysis', 5)
        self.engagement_window_days = self.params.get('engagement_window_days', 30)
        self.outlier_threshold = self.params.get('outlier_threshold', 3.0)  # écarts-types
        
        # Seuils de référence pour l'engagement (basés sur benchmarks industrie)
        self.engagement_benchmarks = {
            'excellent_likes_ratio': 0.05,    # 5% des followers
            'good_likes_ratio': 0.03,         # 3% des followers
            'average_likes_ratio': 0.015,     # 1.5% des followers
            'excellent_comments_ratio': 0.005, # 0.5% des followers
            'good_comments_ratio': 0.003,     # 0.3% des followers
            'average_comments_ratio': 0.001   # 0.1% des followers
        }
        
        logger.debug(f"EngagementScorer initialisé avec {self.min_posts_for_analysis} posts minimum")
    
    def calculate(self, user_data: Dict[str, Any], user_posts: List[Dict[str, Any]]) -> float:
        """
        Calcule le score d'engagement pour un utilisateur.
        
        Args:
            user_data: Données utilisateur contenant recent_posts et followers_count
            user_posts: Liste des posts récents de l'utilisateur
            
        Returns:
            Score d'engagement entre 0 et 1
        """
        # Extraction des données
        recent_posts = user_posts if user_posts else []
        user_json = self._safe_get(user_data, 'json', {})

       
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            followers_count = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)
            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            followers_count = self._safe_get(user_data, 'followers_count', 0)
            logger.debug("Utilisation des champs directs (JSON non disponible)")
   
        if not recent_posts or len(recent_posts) < self.min_posts_for_analysis:
            logger.debug(f"Pas assez de posts récents: {len(recent_posts)} < {self.min_posts_for_analysis}")
            return 0.0
        
        if followers_count <= 0:
            logger.debug("Pas de followers, engagement non calculable")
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
            f"Engagement calculé: likes={likes_ratio:.3f}, comments={comments_ratio:.3f}, "
            f"consistency={consistency_score:.3f} -> {engagement_score:.3f}"
        )
        
        return engagement_score
    
    
    def _extract_post_date(self, post: Dict[str, Any]) -> Optional[datetime]:
        """Extrait la date de publication d'un post Instagram."""
        # Liste des champs possibles, ordre de priorité
        date_fields = [
            "posted_at",
            "created_at",
            ("json", "taken_at"),
            ("json", "caption", "created_at")
        ]

        for field in date_fields:
            try:
                # Gestion des champs imbriqués
                if isinstance(field, tuple):
                    value = post
                    for f in field:
                        value = value.get(f)
                        if value is None:
                            break
                else:
                    value = post.get(field)

                if not value:
                    continue

                # Si déjà datetime
                if isinstance(value, datetime):
                    return value

                # Si timestamp int/float
                if isinstance(value, (int, float)):
                    if value > 1e10:  # probable millisecondes
                        value = value / 1000
                    return datetime.fromtimestamp(value)

                # Si string ISO ou classique
                if isinstance(value, str):
                    # Essai ISO avec timezone
                    try:
                        return datetime.fromisoformat(value)
                    except ValueError:
                        pass

                    # Autres formats courants
                    for fmt in [
                        "%Y-%m-%d %H:%M:%S.%f",  # microsecondes
                        "%Y-%m-%d %H:%M:%S",
                        "%Y-%m-%dT%H:%M:%S"
                    ]:
                        try:
                            return datetime.strptime(value, fmt)
                        except ValueError:
                            continue

            except Exception as e:
                logger.debug(f"Erreur parsing date pour '{field}': {e}")

        logger.debug(f"Aucune date trouvée pour le post {post.get('post_id')}")
        return None

    
    def _calculate_likes_engagement_ratio(self, posts: List[Dict[str, Any]], 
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
            likes_count = self._safe_get(post, 'likes_count', 0)
            if isinstance(likes_count, (int, float)) and likes_count >= 0:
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
    
    def _calculate_comments_engagement_ratio(self, posts: List[Dict[str, Any]], 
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
            comments_count = self._safe_get(post, 'comments_count', 0)
            if isinstance(comments_count, (int, float)) and comments_count >= 0:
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
    
    def _calculate_consistency_score(self, posts: List[Dict[str, Any]], 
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
            likes = self._safe_get(post, 'likes_count', 0)
            comments = self._safe_get(post, 'comments_count', 0)
            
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
        """Supprime les outliers statistiques d'une liste de valeurs."""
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
    
    
    
    def get_engagement_breakdown(self, user_data: Dict[str, Any], user_posts:List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score d'engagement.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Dictionnaire avec le détail des métriques d'engagement
        """
        recent_posts = user_posts if user_posts else []
        user_json = self._safe_get(user_data, 'json', {})
        
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            followers_count = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)
            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            followers_count = self._safe_get(user_data, 'followers_count', 0)
            logger.debug("Utilisation des champs directs (JSON non disponible)")
        
        if not recent_posts or followers_count <= 0:
            return {'error': 'Données insuffisantes pour analyse engagement'}
        
        
        # Calcul des métriques détaillées
        likes_ratios = []
        comments_ratios = []
        engagement_ratios = []
        
        for post in recent_posts:
            likes = self._safe_get(post, 'likes_count', 0)
            comments = self._safe_get(post, 'comments_count', 0)
            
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
                'total_recent_posts': len(recent_posts)
            },
            'raw_metrics': {
                'avg_likes_ratio': avg_likes_ratio,
                'avg_comments_ratio': avg_comments_ratio,
                'avg_total_engagement_ratio': avg_engagement_ratio,
                'followers_count': followers_count
            },
            'normalized_scores': {
                'likes_engagement': {
                    'score': likes_score,
                    'weight': self.weight_likes_ratio,
                    'contribution': self.weight_likes_ratio * likes_score
                },
                'comments_engagement': {
                    'score': comments_score,
                    'weight': self.weight_comments_ratio,
                    'contribution': self.weight_comments_ratio * comments_score
                },
                'consistency': {
                    'score': consistency_score,
                    'weight': self.weight_consistency,
                    'contribution': self.weight_consistency * consistency_score
                }
            },
            'benchmark_comparison': self._compare_to_benchmarks(avg_likes_ratio, avg_comments_ratio)
        }
    
    def _compare_to_benchmarks(self, likes_ratio: float, comments_ratio: float) -> Dict[str, str]:
        """Compare les ratios aux benchmarks industrie."""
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
            'comments_engagement_level': comments_level
        }
    
    def analyze_engagement_quality(self, user_data: Dict[str, Any],  user_posts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyse complète de la qualité d'engagement avec insights et recommandations.
        
        Args:
            user_data: Données utilisateur complètes
            
        Returns:
            Analyse détaillée de l'engagement
        """
        score = self.calculate_safe(user_data,user_posts)
        if score is None:
            return {'error': 'Impossible de calculer le score d\'engagement'}
        
        breakdown = self.get_engagement_breakdown(user_data,user_posts)
        if 'error' in breakdown:
            return breakdown
        
        # Classification du niveau d'engagement
        if score >= 0.8:
            engagement_tier = 'exceptional'
            description = 'Engagement exceptionnel - Communauté très active et impliquée'
        elif score >= 0.6:
            engagement_tier = 'high'
            description = 'Fort engagement - Bonne interaction avec l\'audience'
        elif score >= 0.4:
            engagement_tier = 'moderate'
            description = 'Engagement modéré - Interaction standard'
        elif score >= 0.2:
            engagement_tier = 'low'
            description = 'Faible engagement - Audience peu active'
        else:
            engagement_tier = 'very_low'
            description = 'Très faible engagement - Communauté inactive'
        
        # Analyse des tendances temporelles si possible
        temporal_analysis = self._analyze_engagement_trends(user_data,user_posts)
        
        # Identification des forces et faiblesses
        normalized_scores = breakdown.get('normalized_scores', {})
        strengths = []
        weaknesses = []
        
        for metric, data in normalized_scores.items():
            if data.get('score', 0) >= 0.7:
                strengths.append(metric)
            elif data.get('score', 0) <= 0.3:
                weaknesses.append(metric)
        
        # Recommandations spécifiques
        recommendations = self._generate_engagement_recommendations(
            normalized_scores, breakdown.get('raw_metrics', {})
        )
        
        return {
            'engagement_score': score,
            'engagement_tier': engagement_tier,
            'tier_description': description,
            'detailed_breakdown': breakdown,
            'temporal_analysis': temporal_analysis,
            'strengths': strengths,
            'weaknesses': weaknesses,
            'recommendations': recommendations,
            'audience_activity_level': self._assess_audience_activity(breakdown),
            'content_performance_insights': self._analyze_content_performance(user_data,user_posts)
        }
    
    def _analyze_engagement_trends(self, user_data: Dict[str, Any], user_posts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyse les tendances temporelles d'engagement."""
        recent_posts = user_posts if user_posts else []
        user_json = self._safe_get(user_data, 'json', {})
        
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            followers_count = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)
            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            followers_count = self._safe_get(user_data, 'followers_count', 0)
            logger.debug("Utilisation des champs directs (JSON non disponible)")
        
        
        if len(recent_posts) < 5:
            return {'insufficient_data': True}
        
        # Tri par date (plus récent en premier)
        sorted_posts = sorted(
            recent_posts,
            key=lambda p: self._extract_post_date(p) or datetime.min,
            reverse=True
        )
        
        # Division en deux groupes: récents vs anciens
        mid_point = len(sorted_posts) // 2
        recent_half = sorted_posts[:mid_point]
        older_half = sorted_posts[mid_point:]
        
        # Calcul de l'engagement moyen pour chaque période
        recent_engagement = self._calculate_avg_engagement_ratio(recent_half, followers_count)
        older_engagement = self._calculate_avg_engagement_ratio(older_half, followers_count)
        
        # Détermination de la tendance
        if recent_engagement > older_engagement * 1.1:
            trend = 'improving'
            trend_description = 'Engagement en amélioration'
        elif recent_engagement < older_engagement * 0.9:
            trend = 'declining'
            trend_description = 'Engagement en baisse'
        else:
            trend = 'stable'
            trend_description = 'Engagement stable'
        
        return {
            'trend': trend,
            'trend_description': trend_description,
            'recent_avg_engagement': recent_engagement,
            'older_avg_engagement': older_engagement,
            'change_percentage': ((recent_engagement - older_engagement) / older_engagement * 100) if older_engagement > 0 else 0
        }
    
    def _calculate_avg_engagement_ratio(self, posts: List[Dict[str, Any]], 
                                      followers_count: int) -> float:
        """Calcule le ratio d'engagement moyen pour une liste de posts."""
        if not posts or followers_count <= 0:
            return 0.0
        
        total_engagement = 0
        for post in posts:
            likes = self._safe_get(post, 'likes_count', 0)
            comments = self._safe_get(post, 'comments_count', 0)
            total_engagement += likes + (comments * 5)  # Commentaires pondérés
        
        return total_engagement / (len(posts) * followers_count)
    
    def _generate_engagement_recommendations(self, normalized_scores: Dict[str, Dict],
                                           raw_metrics: Dict[str, float]) -> List[str]:
        """Génère des recommandations pour améliorer l'engagement."""
        recommendations = []
        
        likes_score = normalized_scores.get('likes_engagement', {}).get('score', 0)
        comments_score = normalized_scores.get('comments_engagement', {}).get('score', 0)
        consistency_score = normalized_scores.get('consistency', {}).get('score', 0)
        
        if likes_score < 0.5:
            recommendations.append(
                "Améliorer l'engagement likes: créer du contenu plus visuel et émotionnel"
            )
            recommendations.append(
                "Utiliser des call-to-action pour encourager les likes (questions, sondages)"
            )
        
        if comments_score < 0.5:
            recommendations.append(
                "Stimuler les commentaires: poser des questions ouvertes dans les captions"
            )
            recommendations.append(
                "Répondre systématiquement aux commentaires pour encourager l'interaction"
            )
        
        if consistency_score < 0.5:
            recommendations.append(
                "Améliorer la régularité: maintenir une qualité constante de contenu"
            )
            recommendations.append(
                "Analyser les posts les plus performants pour reproduire les éléments efficaces"
            )
        
        # Recommandations basées sur les ratios absolus
        avg_likes_ratio = raw_metrics.get('avg_likes_ratio', 0)
        if avg_likes_ratio < 0.01:  # Moins de 1%
            recommendations.append(
                "Engagement très faible: revoir la stratégie de contenu et les heures de publication"
            )
        
        return recommendations
    
    def _assess_audience_activity(self, breakdown: Dict[str, Any]) -> Dict[str, Any]:
        """Évalue le niveau d'activité de l'audience."""
        raw_metrics = breakdown.get('raw_metrics', {})
        likes_ratio = raw_metrics.get('avg_likes_ratio', 0)
        comments_ratio = raw_metrics.get('avg_comments_ratio', 0)
        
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
            'activity_score': activity_score,
            'engagement_quality': self._assess_engagement_quality(comments_ratio, likes_ratio)
        }
    
    def _assess_engagement_quality(self, comments_ratio: float, likes_ratio: float) -> str:
        """Évalue la qualité de l'engagement basée sur le ratio commentaires/likes."""
        if likes_ratio == 0:
            return 'no_engagement'
        
        comment_like_ratio = comments_ratio / likes_ratio
        
        if comment_like_ratio >= 0.1:  # 1 commentaire pour 10 likes ou mieux
            return 'high_quality'
        elif comment_like_ratio >= 0.05:  # 1 commentaire pour 20 likes
            return 'good_quality'
        elif comment_like_ratio >= 0.02:  # 1 commentaire pour 50 likes
            return 'average_quality'
        else:
            return 'surface_level'
    
    def _analyze_content_performance(self, user_data: Dict[str, Any], user_posts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyse la performance du contenu pour identifier les patterns."""
        recent_posts = user_posts if user_posts else []
        followers_count = self._safe_get(user_data, 'followers_count', 1)
        
        if len(recent_posts) < 3:
            return {'insufficient_data': True}
        
        # Calcul des métriques par post
        post_performances = []
        for post in recent_posts:
            likes = self._safe_get(post, 'likes_count', 0)
            comments = self._safe_get(post, 'comments_count', 0)
            engagement_ratio = (likes + comments * 5) / followers_count
            
            post_performances.append({
                'post_id': self._safe_get(post, 'post_id', 'unknown'),
                'engagement_ratio': engagement_ratio,
                'likes': likes,
                'comments': comments,
                'media_type': self._safe_get(post, 'media_type', 'unknown')
            })
        
        # Identification des posts les plus et moins performants
        sorted_posts = sorted(post_performances, key=lambda x: x['engagement_ratio'], reverse=True)
        
        top_posts = sorted_posts[:3]
        bottom_posts = sorted_posts[-3:]
        
        # Analyse des types de contenu les plus performants
        media_type_performance = {}
        for post in post_performances:
            media_type = post['media_type']
            if media_type not in media_type_performance:
                media_type_performance[media_type] = []
            media_type_performance[media_type].append(post['engagement_ratio'])
        
        # Moyennes par type de média
        avg_performance_by_type = {
            media_type: mean(ratios) 
            for media_type, ratios in media_type_performance.items()
        }
        
        return {
            'top_performing_posts': top_posts,
            'lowest_performing_posts': bottom_posts,
            'avg_performance_by_media_type': avg_performance_by_type,
            'total_posts_analyzed': len(post_performances),
            'performance_variance': stdev([p['engagement_ratio'] for p in post_performances]) if len(post_performances) > 1 else 0
        }