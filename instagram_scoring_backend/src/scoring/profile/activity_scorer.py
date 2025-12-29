"""
Scorer d'activité Instagram basé sur la fréquence, régularité et diversité des publications.
Version refactorisée utilisant les DTOs UserEntityDTO et PostEntityDTO.

Ce scorer évalue l'activité d'un compte Instagram en analysant:
- Fréquence de publication
- Régularité temporelle des posts
- Diversité des types de contenu
- Utilisation des différentes fonctionnalités Instagram
"""

import numpy as np
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta, timezone
from collections import defaultdict, Counter
import logging
from statistics import mean, stdev

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from ..core.score_registry import register_scorer
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

logger = logging.getLogger(__name__)


@register_scorer(category='profile')
class ActivityScorer(BaseScorer):
    """
    Scorer d'activité basé sur les patterns de publication Instagram.
    
    Analyse trois dimensions principales:
    1. Fréquence de publication (posts par semaine)
    2. Régularité temporelle (consistance dans le timing)
    3. Diversité de contenu (types de médias, formats)
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
  
    # Champs requis du DTO
    REQUIRED_USER_FIELDS = ['name']
    REQUIRES_POSTS = True  # Nécessite les posts pour calculer l'activité
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer d'activité.
        
        Args:
            config: Configuration contenant poids et paramètres
        """
        super().__init__(config)
        
        # Poids des composants
        self.weight_frequency = self.weights.get('posting_frequency', 0.4)
        self.weight_regularity = self.weights.get('regularity', 0.3)
        self.weight_diversity = self.weights.get('content_diversity', 0.3)
        
        # Paramètres d'analyse
        self.params = config.get('parameters', {})
        self.optimal_posts_per_week = self.params.get('optimal_posts_per_week', 5)
        self.regularity_window_days = self.params.get('regularity_window_days', 90)
        
        # Benchmarks de fréquence
        self.frequency_benchmarks = {
            'very_active': 7,     # 1+ post par jour
            'active': 5,          # 5 posts par semaine
            'moderate': 3,        # 3 posts par semaine
            'low': 1,            # 1 post par semaine
            'minimal': 0.25      # 1 post par mois
        }
        
        logger.info(
            f"✓ ActivityScorer initialisé: optimal={self.optimal_posts_per_week} posts/semaine, "
            f"window={self.regularity_window_days} jours"
        )
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score d'activité pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts récents de l'utilisateur
            
        Returns:
            Score d'activité brut (sera normalisé par BaseScorer)
            
        Raises:
            ScoreCalculationError: Si erreur durant le calcul
        """
        try:
            # Validation des données
            if not posts or len(posts) < 2:
                logger.debug(
                    f"Pas assez de posts pour {user.name}: {len(posts) if posts else 0}"
                )
                return 0.1 if posts and len(posts) == 1 else 0.0
            
            # Filtrage des posts dans la fenêtre temporelle
            analyzed_posts = self._filter_recent_posts(posts, self.regularity_window_days)
            
            if len(analyzed_posts) < 2:
                logger.debug(f"Pas assez de posts récents: {len(analyzed_posts)}")
                return 0.1
            
            # Calcul des scores composants
            frequency_score = self._calculate_frequency_score(analyzed_posts)
            regularity_score = self._calculate_regularity_score(analyzed_posts)
            diversity_score = self._calculate_diversity_score(analyzed_posts)
            
            # Score composite pondéré
            activity_score = (
                self.weight_frequency * frequency_score +
                self.weight_regularity * regularity_score +
                self.weight_diversity * diversity_score
            )
            
            logger.debug(
                f"Activité calculée pour {user.name}: frequency={frequency_score:.3f}, "
                f"regularity={regularity_score:.3f}, diversity={diversity_score:.3f} "
                f"-> {activity_score:.3f}"
            )
            
            return activity_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul activité: {str(e)}",
                e
            )
    
    # ==================== Méthodes d'extraction et filtrage ====================
    
    def _filter_recent_posts(self, 
                            posts: List[PostEntityDTO], 
                            days: int) -> List[PostEntityDTO]:
        """
        Filtre les posts dans la fenêtre temporelle spécifiée.
        
        Args:
            posts: Liste complète des posts
            days: Nombre de jours à considérer
            
        Returns:
            Posts dans la fenêtre temporelle, triés par date
        """
        if not posts:
            return []
        
        # Si days <= 0, retourner tous les posts
        if days <= 0:
            return sorted(posts, key=lambda p: p.posted_at or p.createdAt or datetime.min)
        
        # Cutoff date avec timezone awareness
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        
        recent_posts = []
        for post in posts:
            post_date = post.posted_at or post.createdAt
            
            if post_date:
                # Harmonisation des timezones
                if post_date.tzinfo is None:
                    post_date = post_date.replace(tzinfo=timezone.utc)
                elif cutoff_date.tzinfo is None:
                    cutoff_date = cutoff_date.replace(tzinfo=timezone.utc)
                
                if post_date >= cutoff_date:
                    recent_posts.append(post)
        
        # Si aucun post avec date valide, retourner tous les posts
        if not recent_posts:
            recent_posts = posts
        
        # Tri par date (plus ancien en premier pour analyses de régularité)
        return sorted(recent_posts, key=lambda p: p.posted_at or p.createdAt or datetime.min)
    
    def _extract_post_dates(self, posts: List[PostEntityDTO]) -> List[datetime]:
        """
        Extrait les dates valides des posts.
        
        Args:
            posts: Liste de posts
            
        Returns:
            Liste des dates triées
        """
        dates = []
        for post in posts:
            post_date = post.posted_at or post.createdAt
            if post_date:
                # Normalisation timezone
                if post_date.tzinfo is None:
                    post_date = post_date.replace(tzinfo=timezone.utc)
                dates.append(post_date)
        
        return sorted(dates)
    
    # ==================== Méthodes de calcul des scores ====================
    
    def _calculate_frequency_score(self, posts: List[PostEntityDTO]) -> float:
        """
        Calcule le score de fréquence de publication.
        
        Args:
            posts: Posts dans la fenêtre d'analyse
            
        Returns:
            Score de fréquence normalisé
        """
        if not posts:
            return 0.0
        
        # Extraction des dates
        dates = self._extract_post_dates(posts)
        
        if len(dates) < 2:
            return 0.3  # Score par défaut pour un seul post
        
        # Calcul de la période totale couverte
        oldest_date = min(dates)
        newest_date = max(dates)
        days_covered = (newest_date - oldest_date).days
        
        if days_covered == 0:
            days_covered = 1  # Éviter division par zéro
        
        # Calcul des posts par semaine
        posts_per_week = (len(posts) / days_covered) * 7
        
        # Normalisation basée sur la fréquence optimale
        if posts_per_week >= self.optimal_posts_per_week:
            # Score optimal si fréquence = optimale, avec diminution progressive si trop élevé
            if posts_per_week <= self.optimal_posts_per_week * 1.5:
                return 1.0
            else:
                # Diminution graduelle si trop de posts (spam potential)
                excess_factor = posts_per_week / (self.optimal_posts_per_week * 1.5)
                return max(0.7, 1.0 / excess_factor)
        else:
            # Score proportionnel si en-dessous de l'optimal
            return min(posts_per_week / self.optimal_posts_per_week, 1.0)
    
    def _calculate_regularity_score(self, posts: List[PostEntityDTO]) -> float:
        """
        Calcule le score de régularité temporelle.
        
        Args:
            posts: Posts triés par date
            
        Returns:
            Score de régularité normalisé
        """
        if len(posts) < 3:
            return 0.5  # Score neutre si pas assez de données
        
        # Extraction des dates
        dates = self._extract_post_dates(posts)
        
        if len(dates) < 3:
            return 0.5
        
        # Calcul des intervalles entre posts (en heures)
        intervals_hours = []
        for i in range(1, len(dates)):
            interval = (dates[i] - dates[i-1]).total_seconds() / 3600
            intervals_hours.append(interval)
        
        if not intervals_hours:
            return 0.5
        
        # Analyse de la régularité via coefficient de variation
        try:
            mean_interval = mean(intervals_hours)
            if mean_interval == 0:
                return 0.5
            
            std_interval = stdev(intervals_hours) if len(intervals_hours) > 1 else 0
            cv = std_interval / mean_interval  # Coefficient de variation
            
            # Conversion du CV en score de régularité
            # CV faible = haute régularité, CV élevé = faible régularité
            if cv <= 0.5:  # Très régulier
                return 1.0
            elif cv <= 1.0:  # Assez régulier
                return 0.8 - (cv - 0.5) * 0.6
            elif cv <= 2.0:  # Irrégulier
                return 0.5 - (cv - 1.0) * 0.3
            else:  # Très irrégulier
                return max(0.1, 0.2 / cv)
            
        except Exception as e:
            logger.debug(f"Erreur calcul régularité: {str(e)}")
            return 0.5
    
    def _calculate_diversity_score(self, posts: List[PostEntityDTO]) -> float:
        """
        Calcule le score de diversité du contenu.
        
        Args:
            posts: Posts à analyser
            
        Returns:
            Score de diversité normalisé
        """
        if not posts:
            return 0.0
        
        # Classification des types de contenu
        content_type_counts = defaultdict(int)
        format_counts = defaultdict(int)
        
        for post in posts:
            # Type de média principal
            media_type = self._classify_media_type(post)
            content_type_counts[media_type] += 1
            
            # Format spécifique
            specific_format = self._extract_content_format(post)
            format_counts[specific_format] += 1
        
        # Calcul de la diversité des types principaux
        total_posts = len(posts)
        type_diversity = self._calculate_diversity_index(content_type_counts, total_posts)
        
        # Calcul de la diversité des formats
        format_diversity = self._calculate_diversity_index(format_counts, total_posts)
        
        # Score composite de diversité (moyenne pondérée)
        diversity_score = (0.6 * type_diversity) + (0.4 * format_diversity)
        
        return min(diversity_score, 1.0)
    
    def _classify_media_type(self, post: PostEntityDTO) -> str:
        """
        Classifie le type de média d'un post.
        
        Args:
            post: DTO du post
            
        Returns:
            Type de média classifié
        """
        media_type = (post.mediaType or '').lower()
        
        # Mapping des types connus
        if any(photo_type in media_type for photo_type in ['image', 'photo', 'carousel']):
            return 'photo'
        elif any(video_type in media_type for video_type in ['video', 'reel']):
            return 'video'
        elif 'story' in media_type:
            return 'story'
        elif 'igtv' in media_type:
            return 'igtv'
        else:
            # Fallback sur isVideo
            return 'video' if post.isVideo else 'photo'
    
    def _extract_content_format(self, post: PostEntityDTO) -> str:
        """
        Extrait le format spécifique du contenu.
        
        Args:
            post: DTO du post
            
        Returns:
            Format spécifique du contenu
        """
        media_type = (post.mediaType or '').lower()
        
        # Vérification des indicateurs de format
        is_carousel = 'carousel' in media_type or (post.children is not None)
        is_reel = 'reel' in media_type
        has_location = post.location is not None
        
        # Extraction du texte de caption
        caption_text = post.caption or ''
        
        # Vérification des hashtags
        has_hashtags = '#' in caption_text or bool(post.hashtags)
        
        # Classification du format
        if is_carousel:
            return 'carousel'
        elif is_reel:
            return 'reel_video'
        elif post.isVideo:
            return 'standard_video'
        elif has_location and has_hashtags:
            return 'geo_social'
        elif has_hashtags:
            return 'hashtag_content'
        else:
            return 'standard'
    
    def _calculate_diversity_index(self, counts: Dict[str, int], total: int) -> float:
        """
        Calcule un index de diversité (Shannon diversity adapté).
        
        Args:
            counts: Comptage par catégorie
            total: Nombre total d'éléments
            
        Returns:
            Index de diversité entre 0 et 1
        """
        if total <= 1 or len(counts) <= 1:
            return 0.0
        
        # Calcul de l'entropie de Shannon normalisée
        entropy = 0
        for count in counts.values():
            if count > 0:
                proportion = count / total
                entropy -= proportion * np.log2(proportion)
        
        # Normalisation par l'entropie maximale possible
        max_entropy = np.log2(len(counts))
        if max_entropy == 0:
            return 0.0
        
        return entropy / max_entropy
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_activity_breakdown(self, 
                              user: UserEntityDTO, 
                              posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score d'activité.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Dictionnaire avec le détail des métriques d'activité
        """
        if not posts:
            return {'error': 'Aucun post récent disponible'}
        
        # Filtrage des posts récents
        analyzed_posts = self._filter_recent_posts(posts, self.regularity_window_days)
        
        if len(analyzed_posts) < 2:
            return {
                'error': f'Pas assez de posts récents ({len(analyzed_posts)} < 2)'
            }
        
        # Calcul des métriques détaillées
        frequency_score = self._calculate_frequency_score(analyzed_posts)
        regularity_score = self._calculate_regularity_score(analyzed_posts)
        diversity_score = self._calculate_diversity_score(analyzed_posts)
        
        # Analyse de la fréquence
        dates = self._extract_post_dates(analyzed_posts)
        if len(dates) >= 2:
            oldest_date = min(dates)
            newest_date = max(dates)
            days_covered = max((newest_date - oldest_date).days, 1)
            posts_per_week = (len(analyzed_posts) / days_covered) * 7
        else:
            days_covered = self.regularity_window_days
            posts_per_week = 0
        
        # Analyse des types de contenu
        content_analysis = self._analyze_content_distribution(analyzed_posts)
        
        final_score = (
            self.weight_frequency * frequency_score +
            self.weight_regularity * regularity_score +
            self.weight_diversity * diversity_score
        )
        
        return {
            'final_score': final_score,
            'analysis_period': {
                'days_analyzed': self.regularity_window_days,
                'days_with_posts': days_covered,
                'posts_analyzed': len(analyzed_posts),
                'total_posts_available': len(posts)
            },
            'frequency_metrics': {
                'posts_per_week': round(posts_per_week, 2),
                'optimal_posts_per_week': self.optimal_posts_per_week,
                'frequency_score': frequency_score,
                'frequency_level': self._categorize_frequency_level(posts_per_week)
            },
            'regularity_metrics': {
                'regularity_score': regularity_score,
                'posting_pattern': self._analyze_posting_pattern(analyzed_posts)
            },
            'diversity_metrics': {
                'diversity_score': diversity_score,
                'content_distribution': content_analysis
            },
            'normalized_scores': {
                'frequency': {
                    'score': frequency_score,
                    'weight': self.weight_frequency,
                    'contribution': self.weight_frequency * frequency_score
                },
                'regularity': {
                    'score': regularity_score,
                    'weight': self.weight_regularity,
                    'contribution': self.weight_regularity * regularity_score
                },
                'diversity': {
                    'score': diversity_score,
                    'weight': self.weight_diversity,
                    'contribution': self.weight_diversity * diversity_score
                }
            },
            'user_info': {
                'username': user.name,
                'user_id': user.id,
                'total_publications': user.nbPublications
            }
        }
    
    def _categorize_frequency_level(self, posts_per_week: float) -> str:
        """Catégorise le niveau de fréquence de publication."""
        if posts_per_week >= self.frequency_benchmarks['very_active']:
            return 'very_active'
        elif posts_per_week >= self.frequency_benchmarks['active']:
            return 'active'
        elif posts_per_week >= self.frequency_benchmarks['moderate']:
            return 'moderate'
        elif posts_per_week >= self.frequency_benchmarks['low']:
            return 'low_activity'
        else:
            return 'minimal_activity'
    
    def _analyze_posting_pattern(self, posts: List[PostEntityDTO]) -> Dict[str, Any]:
        """
        Analyse les patterns de publication (jours, heures).
        
        Args:
            posts: Liste de posts
            
        Returns:
            Analyse des patterns temporels
        """
        if not posts:
            return {}
        
        # Extraction des jours et heures de publication
        weekdays = []
        hours = []
        
        for post in posts:
            post_date = post.posted_at or post.createdAt
            
            if post_date:
                # Normalisation timezone
                if post_date.tzinfo is None:
                    post_date = post_date.replace(tzinfo=timezone.utc)
                
                weekdays.append(post_date.weekday())  # 0=Lundi, 6=Dimanche
                hours.append(post_date.hour)
        
        if not weekdays:
            return {}
        
        # Analyse des patterns
        weekday_distribution = Counter(weekdays)
        hour_distribution = Counter(hours)
        
        # Jour préféré
        preferred_weekday = max(weekday_distribution.items(), key=lambda x: x[1])[0] if weekday_distribution else None
        weekday_names = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
        
        # Heure préférée (créneaux de 4h)
        hour_slots = {
            'morning': sum(hour_distribution[h] for h in range(6, 12)),
            'afternoon': sum(hour_distribution[h] for h in range(12, 18)),
            'evening': sum(hour_distribution[h] for h in range(18, 22)),
            'night': sum(hour_distribution[h] for h in list(range(22, 24)) + list(range(0, 6)))
        }
        
        preferred_time_slot = max(hour_slots.items(), key=lambda x: x[1])[0] if hour_slots else None
        
        return {
            'preferred_weekday': weekday_names[preferred_weekday] if preferred_weekday is not None else 'Unknown',
            'preferred_time_slot': preferred_time_slot or 'Unknown',
            'weekday_distribution': dict(weekday_distribution),
            'time_slot_distribution': hour_slots,
            'posting_consistency': self._calculate_timing_consistency(weekdays, hours)
        }
    
    def _calculate_timing_consistency(self, weekdays: List[int], hours: List[int]) -> str:
        """Calcule la consistance des heures de publication."""
        if len(set(weekdays)) <= 2 and len(set(hours)) <= 4:
            return 'very_consistent'
        elif len(set(weekdays)) <= 4 and len(set(hours)) <= 8:
            return 'consistent'
        elif len(set(weekdays)) <= 5 and len(set(hours)) <= 12:
            return 'moderately_consistent'
        else:
            return 'inconsistent'
    
    def _analyze_content_distribution(self, posts: List[PostEntityDTO]) -> Dict[str, Any]:
        """
        Analyse la distribution des types de contenu.
        
        Args:
            posts: Liste de posts
            
        Returns:
            Analyse de la distribution du contenu
        """
        content_types = defaultdict(int)
        content_formats = defaultdict(int)
        
        for post in posts:
            media_type = self._classify_media_type(post)
            content_types[media_type] += 1
            
            content_format = self._extract_content_format(post)
            content_formats[content_format] += 1
        
        total_posts = len(posts)
        
        return {
            'content_types': {
                ctype: {'count': count, 'percentage': round(count/total_posts*100, 1)}
                for ctype, count in content_types.items()
            },
            'content_formats': {
                cformat: {'count': count, 'percentage': round(count/total_posts*100, 1)}
                for cformat, count in content_formats.items()
            },
            'diversity_index': self._calculate_diversity_index(content_types, total_posts),
            'most_used_type': max(content_types.items(), key=lambda x: x[1])[0] if content_types else 'Unknown'
        }
    
    def analyze_activity_level(self, 
                              user: UserEntityDTO, 
                              posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse complète du niveau d'activité avec insights et recommandations.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse détaillée de l'activité
        """
        try:
            score = self.calculate(user, posts)
        except ScoreCalculationError:
            return {'error': 'Impossible de calculer le score d\'activité'}
        
        breakdown = self.get_activity_breakdown(user, posts)
        if 'error' in breakdown:
            return breakdown
        
        # Classification du niveau d'activité
        if score >= 0.8:
            activity_tier = 'very_active'
            description = 'Très actif - Publication fréquente, régulière et diversifiée'
        elif score >= 0.6:
            activity_tier = 'active'
            description = 'Actif - Bonne régularité de publication avec variété de contenu'
        elif score >= 0.4:
            activity_tier = 'moderate'
            description = 'Modéré - Activité standard avec potentiel d\'amélioration'
        elif score >= 0.2:
            activity_tier = 'low'
            description = 'Faible activité - Publication irrégulière ou peu diversifiée'
        else:
            activity_tier = 'inactive'
            description = 'Inactif - Très peu de publications récentes'
        
        # Analyse des forces et faiblesses
        normalized_scores = breakdown.get('normalized_scores', {})
        strengths = []
        areas_for_improvement = []
        
        for metric, data in normalized_scores.items():
            if data.get('score', 0) >= 0.7:
                strengths.append(metric)
            elif data.get('score', 0) <= 0.3:
                areas_for_improvement.append(metric)
        
        # Recommandations spécifiques
        recommendations = self._generate_activity_recommendations(breakdown)
        
        # Analyse des tendances
        trend_analysis = self._analyze_activity_trends(posts)
        
        return {
            'activity_score': score,
            'activity_tier': activity_tier,
            'tier_description': description,
            'detailed_breakdown': breakdown,
            'strengths': strengths,
            'areas_for_improvement': areas_for_improvement,
            'recommendations': recommendations,
            'trend_analysis': trend_analysis,
            'optimal_strategy': self._suggest_optimal_strategy(breakdown),
            'content_strategy_insights': self._analyze_content_strategy(breakdown)
        }
    
    def _generate_activity_recommendations(self, breakdown: Dict[str, Any]) -> List[str]:
        """Génère des recommandations pour améliorer l'activité."""
        recommendations = []
        
        frequency_score = breakdown.get('normalized_scores', {}).get('frequency', {}).get('score', 0)
        regularity_score = breakdown.get('normalized_scores', {}).get('regularity', {}).get('score', 0)
        diversity_score = breakdown.get('normalized_scores', {}).get('diversity', {}).get('score', 0)
        
        frequency_metrics = breakdown.get('frequency_metrics', {})
        posts_per_week = frequency_metrics.get('posts_per_week', 0)
        
        if frequency_score < 0.5:
            if posts_per_week < 1:
                recommendations.append(
                    "Augmenter significativement la fréquence de publication (objectif: au moins 1 post par semaine)"
                )
            elif posts_per_week < 3:
                recommendations.append(
                    "Augmenter progressivement vers 3-5 posts par semaine pour un engagement optimal"
                )
            else:
                recommendations.append(
                    "Maintenir une fréquence de publication plus régulière"
                )
        
        if regularity_score < 0.5:
            recommendations.append(
                "Établir un calendrier éditorial fixe avec des créneaux de publication réguliers"
            )
            recommendations.append(
                "Utiliser des outils de programmation pour maintenir la régularité"
            )
        
        if diversity_score < 0.5:
            content_dist = breakdown.get('diversity_metrics', {}).get('content_distribution', {})
            most_used = content_dist.get('most_used_type', '')
            
            recommendations.append(
                f"Diversifier les types de contenu (actuellement dominé par: {most_used})"
            )
            recommendations.append(
                "Expérimenter avec différents formats: photos, vidéos, carrousels, reels"
            )
        
        return recommendations
    
    def _analyze_activity_trends(self, posts: Optional[List[PostEntityDTO]]) -> Dict[str, Any]:
        """
        Analyse les tendances d'activité au cours du temps.
        
        Args:
            posts: Liste des posts
            
        Returns:
            Analyse des tendances
        """
        if not posts or len(posts) < 6:
            return {'insufficient_data': True}
        
        # Division des posts en deux périodes
        analyzed_posts = self._filter_recent_posts(posts, self.regularity_window_days)
        
        if len(analyzed_posts) < 6:
            return {'insufficient_data': True}
        
        mid_point = len(analyzed_posts) // 2
        
        recent_period = analyzed_posts[mid_point:]  # Plus récent
        older_period = analyzed_posts[:mid_point]   # Plus ancien
        
        # Calcul des métriques pour chaque période
        recent_freq = self._calculate_frequency_score(recent_period)
        older_freq = self._calculate_frequency_score(older_period)
        
        recent_div = self._calculate_diversity_score(recent_period)
        older_div = self._calculate_diversity_score(older_period)
        
        # Détermination des tendances
        freq_trend = 'stable'
        if recent_freq > older_freq * 1.2:
            freq_trend = 'increasing'
        elif recent_freq < older_freq * 0.8:
            freq_trend = 'decreasing'
        
        div_trend = 'stable'
        if recent_div > older_div * 1.2:
            div_trend = 'improving'
        elif recent_div < older_div * 0.8:
            div_trend = 'declining'
        
        return {
            'frequency_trend': freq_trend,
            'diversity_trend': div_trend,
            'recent_period_posts': len(recent_period),
            'older_period_posts': len(older_period),
            'trend_description': self._describe_overall_trend(freq_trend, div_trend)
        }
    
    def _describe_overall_trend(self, freq_trend: str, div_trend: str) -> str:
        """Décrit la tendance globale d'activité."""
        if freq_trend == 'increasing' and div_trend == 'improving':
            return 'Amélioration générale de l\'activité et de la diversité'
        elif freq_trend == 'increasing':
            return 'Augmentation de l\'activité de publication'
        elif div_trend == 'improving':
            return 'Amélioration de la diversité du contenu'
        elif freq_trend == 'decreasing' and div_trend == 'declining':
            return 'Diminution générale de l\'activité'
        elif freq_trend == 'decreasing':
            return 'Réduction de la fréquence de publication'
        elif div_trend == 'declining':
            return 'Baisse de la diversité du contenu'
        else:
            return 'Activité stable dans l\'ensemble'
    
    def _suggest_optimal_strategy(self, breakdown: Dict[str, Any]) -> Dict[str, Any]:
        """Suggère une stratégie optimale basée sur l'analyse."""
        frequency_metrics = breakdown.get('frequency_metrics', {})
        current_posts_per_week = frequency_metrics.get('posts_per_week', 0)
        
        # Stratégie de fréquence
        if current_posts_per_week < 1:
            suggested_frequency = '2-3 posts par semaine'
            frequency_strategy = 'Augmentation progressive'
        elif current_posts_per_week < 3:
            suggested_frequency = '3-5 posts par semaine'
            frequency_strategy = 'Croissance modérée'
        elif current_posts_per_week > 10:
            suggested_frequency = '5-7 posts par semaine'
            frequency_strategy = 'Réduction pour éviter le spam'
        else:
            suggested_frequency = 'Maintenir la fréquence actuelle'
            frequency_strategy = 'Optimisation'
        
        # Stratégie de contenu
        diversity_score = breakdown.get('diversity_metrics', {}).get('diversity_score', 0)
        if diversity_score < 0.5:
            content_strategy = 'Diversification prioritaire'
        else:
            content_strategy = 'Maintien de la variété'
        
        return {
            'suggested_frequency': suggested_frequency,
            'frequency_strategy': frequency_strategy,
            'content_strategy': content_strategy,
            'optimal_posting_schedule': self._suggest_posting_schedule(breakdown),
            'priority_actions': self._identify_priority_actions(breakdown)
        }
    
    def _suggest_posting_schedule(self, breakdown: Dict[str, Any]) -> Dict[str, str]:
        """Suggère un planning de publication optimal."""
        pattern = breakdown.get('regularity_metrics', {}).get('posting_pattern', {})
        preferred_day = pattern.get('preferred_weekday', 'Unknown')
        preferred_time = pattern.get('preferred_time_slot', 'Unknown')
        
        return {
            'optimal_days': 'Mardi, Jeudi, Samedi' if preferred_day == 'Unknown' else f'Inclure {preferred_day}',
            'optimal_times': 'Matinée et soirée' if preferred_time == 'Unknown' else f'Privilégier {preferred_time}',
            'consistency_advice': 'Maintenir des horaires réguliers pour maximiser la portée'
        }
    
    def _identify_priority_actions(self, breakdown: Dict[str, Any]) -> List[str]:
        """Identifie les actions prioritaires d'amélioration."""
        scores = breakdown.get('normalized_scores', {})
        actions = []
        
        # Ordre de priorité basé sur les scores les plus faibles
        priorities = sorted(scores.items(), key=lambda x: x[1].get('score', 0))
        
        for metric, data in priorities:
            score = data.get('score', 0)
            if score < 0.6:
                if metric == 'frequency':
                    actions.append('Augmenter la fréquence de publication')
                elif metric == 'regularity':
                    actions.append('Établir un calendrier de publication régulier')
                elif metric == 'diversity':
                    actions.append('Diversifier les types de contenu publiés')
        
        return actions[:3]  # Top 3 des actions prioritaires
    
    def _analyze_content_strategy(self, breakdown: Dict[str, Any]) -> Dict[str, Any]:
        """Analyse la stratégie de contenu actuelle."""
        content_dist = breakdown.get('diversity_metrics', {}).get('content_distribution', {})
        content_types = content_dist.get('content_types', {})
        
        # Identification du type dominant
        dominant_type = max(
            content_types.items(), 
            key=lambda x: x[1].get('count', 0)
        )[0] if content_types else 'Unknown'
        
        # Recommandations stratégiques
        strategy_recommendations = []
        
        for content_type, data in content_types.items():
            percentage = data.get('percentage', 0)
            if percentage > 70:
                strategy_recommendations.append(f'Réduire la dépendance au format {content_type}')
            elif percentage < 10 and content_type in ['video', 'reel_video']:
                strategy_recommendations.append(f'Augmenter le contenu {content_type} pour plus d\'engagement')
        
        return {
            'dominant_content_type': dominant_type,
            'content_balance': 'Équilibré' if len([t for t in content_types.values() if t.get('percentage', 0) > 20]) >= 2 else 'Déséquilibré',
            'strategy_recommendations': strategy_recommendations,
            'content_optimization': self._suggest_content_optimization(content_types)
        }
    
    def _suggest_content_optimization(self, content_types: Dict[str, Dict]) -> List[str]:
        """Suggère des optimisations de contenu."""
        optimizations = []
        
        # Analyse des ratios actuels
        photo_pct = content_types.get('photo', {}).get('percentage', 0)
        video_pct = content_types.get('video', {}).get('percentage', 0)
        
        if photo_pct > 60:
            optimizations.append('Intégrer plus de contenu vidéo pour améliorer l\'engagement')
        
        if video_pct < 20:
            optimizations.append('Augmenter le contenu vidéo/reel pour profiter de l\'algorithme Instagram')
        
        if len(content_types) < 3:
            optimizations.append('Explorer de nouveaux formats: carrousels, IGTV, stories')
        
        return optimizations
    
    def get_comprehensive_activity_analysis(self, 
                                           user: UserEntityDTO, 
                                           posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse complète et exhaustive de l'activité avec tous les insights disponibles.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse complète de l'activité avec recommandations
        """
        analysis = self.analyze_activity_level(user, posts)
        
        if 'error' in analysis:
            return analysis
        
        breakdown = analysis.get('detailed_breakdown', {})
        
        return {
            'summary': {
                'activity_score': analysis['activity_score'],
                'activity_tier': analysis['activity_tier'],
                'tier_description': analysis['tier_description'],
                'posts_per_week': breakdown.get('frequency_metrics', {}).get('posts_per_week', 0)
            },
            'detailed_breakdown': breakdown,
            'strengths': analysis['strengths'],
            'areas_for_improvement': analysis['areas_for_improvement'],
            'trend_analysis': analysis['trend_analysis'],
            'optimal_strategy': analysis['optimal_strategy'],
            'content_strategy_insights': analysis['content_strategy_insights'],
            'recommendations': analysis['recommendations'],
            'posting_patterns': breakdown.get('regularity_metrics', {}).get('posting_pattern', {}),
            'content_distribution': breakdown.get('diversity_metrics', {}).get('content_distribution', {}),
            'user_info': breakdown.get('user_info', {})
        }