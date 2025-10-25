"""
Scorer géographique permettant de détecter et scorer les utilisateurs
en fonction de leur localisation et d'indicateurs spécifiques par ville.
Version refactorisée utilisant les DTOs UserEntityDTO et PostEntityDTO.
"""

import re
from typing import Dict, Any, List, Set, Optional

import logging
import numpy as np
from difflib import SequenceMatcher

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from ..core.score_registry import register_scorer
from ..core.keywords import CityIndicators
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

logger = logging.getLogger(__name__)


@register_scorer(category='demographie')
class GeographicScorer(BaseScorer):
    """
    Scorer géographique qui détecte et score les utilisateurs selon leur localisation
    et des indicateurs spécifiques par ville.
    
    Analyse quatre dimensions principales:
    1. Localisations des posts (géotags)
    2. Indicateurs dans la bio
    3. Indicateurs dans le contenu (captions)
    4. Hashtags géographiques
    """
    
    # Champs requis du DTO
    REQUIRED_USER_FIELDS = ['name', 'biography']
    REQUIRES_POSTS = True  # Nécessite les posts pour l'analyse géographique
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer géographique.
        
        Args:
            config: Configuration contenant:
                - target_city: Ville cible pour le scoring (ex: 'rouen', 'toulouse', 'le_havre')
                - weights: Poids des différents composants
                - parameters: Paramètres d'analyse
        """
        super().__init__(config)
        
        # Ville cible
        self.target_city = config.get('target_city', 'rouen').lower()
        self.city_config = CityIndicators.get_city_config(self.target_city)
        
        if not self.city_config:
            raise ValueError(f"Ville '{self.target_city}' non configurée")
        
        # Poids des composants
        self.weight_post_locations = self.weights.get('post_locations', 0.40)
        self.weight_bio_indicators = self.weights.get('bio_indicators', 0.25)
        self.weight_content_indicators = self.weights.get('content_indicators', 0.25)
        self.weight_hashtags = self.weights.get('hashtags', 0.10)
        
        # Paramètres d'analyse
        self.params = config.get('parameters', {})
        self.max_posts_analyze = self.params.get('max_posts_analyze', 100)
        self.fuzzy_match_threshold = self.params.get('fuzzy_match_threshold', 0.8)
        
        logger.info(
            f"✓ GeographicScorer initialisé pour {self.city_config['name']} "
            f"avec {len(self.city_config['landmarks'])} points d'intérêt"
        )
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score géographique pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts récents
            
        Returns:
            Score géographique brut (sera normalisé par BaseScorer)
            
        Raises:
            ScoreCalculationError: Si erreur durant le calcul
        """
        try:
            # Extraction des données depuis le DTO
            bio = user.biography or ''
            recent_posts = posts if posts else []
            
            # Calcul des sous-scores
            location_score = self._analyze_post_locations(recent_posts)
            bio_score = self._analyze_bio_indicators(bio)
            content_score = self._analyze_content_indicators(recent_posts)
            hashtag_score = self._analyze_hashtag_indicators(bio, recent_posts)
            
            # Score composite pondéré
            geographic_score = (
                self.weight_post_locations * location_score +
                self.weight_bio_indicators * bio_score +
                self.weight_content_indicators * content_score +
                self.weight_hashtags * hashtag_score
            )
            
            logger.debug(
                f"Géographie calculée pour {user.name} ({self.city_config['name']}): "
                f"locations={location_score:.3f}, bio={bio_score:.3f}, "
                f"content={content_score:.3f}, hashtags={hashtag_score:.3f} "
                f"-> {geographic_score:.3f}"
            )
            
            return geographic_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul géographie: {str(e)}",
                e
            )
    
    # ==================== Analyse des localisations de posts ====================
    
    def _analyze_post_locations(self, posts: List[PostEntityDTO]) -> float:
        """
        Analyse les champs location des posts.
        
        Args:
            posts: Liste des posts
            
        Returns:
            Score basé sur la correspondance avec la ville cible
        """
        if not posts:
            return 0.0
        
        location_scores = []
        
        for post in posts[:self.max_posts_analyze]:
            location = self._extract_post_location(post)
            if location:
                score = self._match_location_string(location)
                if score > 0:
                    location_scores.append(score)
        
        if not location_scores:
            return 0.0
        
        # Score moyen avec bonus de consistance
        avg_score = np.mean(location_scores)
        
        # Bonus si beaucoup de posts ont une localisation correspondante
        location_ratio = len(location_scores) / len(posts)
        consistency_bonus = min(location_ratio * 0.2, 0.2)
        
        return min(avg_score + consistency_bonus, 1.0)
    
    def _extract_post_location(self, post: PostEntityDTO) -> str:
        """
        Extrait la localisation d'un post depuis le DTO.
        
        Args:
            post: DTO du post
            
        Returns:
            Chaîne de localisation ou chaîne vide
        """
        # Priorité 1: champ location direct du DTO
        if post.location:
            if isinstance(post.location, dict):
                return post.location.get('name', '') or post.location.get('city', '')
            elif isinstance(post.location, str):
                return post.location
        
        # Priorité 2: location dans json_data
        if post.json_data:
            try:
                location_data = post.json_data.get('location')
                if location_data:
                    if isinstance(location_data, dict):
                        return location_data.get('name', '') or location_data.get('city', '')
                    elif isinstance(location_data, str):
                        return location_data
            except (AttributeError, TypeError):
                pass
        
        return ''
    
    def _match_location_string(self, location: str) -> float:
        """
        Évalue la correspondance d'une chaîne de localisation avec la ville cible.
        
        Args:
            location: Chaîne de localisation à analyser
            
        Returns:
            Score de correspondance entre 0 et 1
        """
        if not location or len(location.strip()) < 2:
            return 0.0
        
        location_lower = location.lower()
        
        # Correspondance exacte avec le nom de la ville
        if self.target_city in location_lower:
            return 1.0
        
        # Correspondance avec les alias
        for alias in self.city_config['aliases']:
            if alias in location_lower:
                return 0.95
        
        # Correspondance avec la région
        for region in self.city_config['region']:
            if region in location_lower:
                return 0.7
        
        # Correspondance avec le département
        for dept in self.city_config['department']:
            if dept in location_lower:
                return 0.75
        
        # Correspondance floue avec le nom de la ville
        similarity = SequenceMatcher(None, location_lower, self.target_city).ratio()
        if similarity >= self.fuzzy_match_threshold:
            return 0.85
        
        # Correspondance avec codes postaux
        for postal_code in self.city_config['postal_codes']:
            postal_str = str(postal_code)
            if postal_str in location_lower:
                return 0.9
        
        return 0.0
    
    # ==================== Analyse de la bio ====================
    
    def _analyze_bio_indicators(self, bio: str) -> float:
        """
        Analyse la bio pour détecter des indicateurs de la ville cible.
        
        Args:
            bio: Biographie de l'utilisateur
            
        Returns:
            Score basé sur les indicateurs détectés dans la bio
        """
        if not bio or len(bio.strip()) < 2:
            return 0.0
        
        bio_lower = bio.lower()
        total_score = 0.0
        
        # Nom de la ville et alias
        for alias in self.city_config['aliases']:
            if alias in bio_lower:
                total_score += 0.3
                break
        
        # Points d'intérêt / landmarks
        landmark_matches = sum(
            1 for landmark in self.city_config['landmarks']
            if landmark.lower() in bio_lower
        )
        total_score += min(landmark_matches * 0.15, 0.4)
        
        # Universités
        uni_matches = sum(
            1 for uni in self.city_config['universities']
            if uni.lower() in bio_lower
        )
        total_score += min(uni_matches * 0.2, 0.4)
        
        # Quartiers
        neighborhood_matches = sum(
            1 for neighborhood in self.city_config['neighborhoods']
            if neighborhood.lower() in bio_lower
        )
        total_score += min(neighborhood_matches * 0.1, 0.3)
        
        # Expressions locales
        local_expr_matches = sum(
            1 for expr in self.city_config['local_expressions']
            if expr.lower() in bio_lower
        )
        total_score += min(local_expr_matches * 0.15, 0.3)
        
        return min(total_score, 1.0)
    
    # ==================== Analyse du contenu ====================
    
    def _analyze_content_indicators(self, posts: List[PostEntityDTO]) -> float:
        """
        Analyse les captions des posts pour détecter des indicateurs de la ville cible.
        
        Args:
            posts: Liste des posts récents
            
        Returns:
            Score moyen basé sur les indicateurs dans les captions
        """
        if not posts:
            return 0.0
        
        post_scores = []
        city_mentions_total = 0
        
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            
            if not caption:
                continue
            
            post_score = 0.0
            caption_lower = caption.lower()
            
            # Nom de ville et alias
            if any(alias in caption_lower for alias in self.city_config['aliases']):
                post_score += 0.25
                city_mentions_total += 1
            
            # Landmarks
            landmark_count = sum(
                1 for landmark in self.city_config['landmarks']
                if landmark.lower() in caption_lower
            )
            post_score += min(landmark_count * 0.15, 0.3)
            
            # Universités
            uni_count = sum(
                1 for uni in self.city_config['universities']
                if uni.lower() in caption_lower
            )
            post_score += min(uni_count * 0.2, 0.3)
            
            # Quartiers
            neighborhood_count = sum(
                1 for neighborhood in self.city_config['neighborhoods']
                if neighborhood.lower() in caption_lower
            )
            post_score += min(neighborhood_count * 0.1, 0.2)
            
            # Événements
            event_count = sum(
                1 for event in self.city_config.get('events', [])
                if event.lower() in caption_lower
            )
            post_score += min(event_count * 0.1, 0.2)
            
            # Transports
            transport_count = sum(
                1 for transport in self.city_config['transport']
                if transport.lower() in caption_lower
            )
            post_score += min(transport_count * 0.1, 0.2)
            
            # Expressions locales
            local_expr_count = sum(
                1 for expr in self.city_config['local_expressions']
                if expr.lower() in caption_lower
            )
            post_score += min(local_expr_count * 0.15, 0.2)
            
            post_scores.append(min(post_score, 1.0))
        
        if not post_scores:
            return 0.0
        
        # Score moyen avec bonus de consistance
        avg_score = np.mean(post_scores)
        
        # Bonus si beaucoup de posts mentionnent la ville
        city_ratio = city_mentions_total / len(posts)
        consistency_bonus = min(city_ratio * 0.3, 0.3)
        
        return min(avg_score + consistency_bonus, 1.0)
    
    def _extract_post_caption(self, post: PostEntityDTO) -> str:
        """
        Extrait le texte de caption d'un post depuis le DTO.
        
        Args:
            post: DTO du post
            
        Returns:
            Texte de la caption ou chaîne vide
        """
        # Priorité 1: champ caption direct du DTO
        if post.caption:
            return post.caption
        
        # Priorité 2: caption dans json_data
        if post.json_data:
            try:
                caption_data = post.json_data.get('caption')
                if isinstance(caption_data, dict):
                    return caption_data.get('text', '')
                elif isinstance(caption_data, str):
                    return caption_data
            except (AttributeError, TypeError):
                pass
        
        return ''
    
    # ==================== Analyse des hashtags ====================
    
    def _analyze_hashtag_indicators(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """
        Analyse les hashtags pour détecter des indicateurs de la ville cible.
        
        Args:
            bio: Biographie
            posts: Posts récents
            
        Returns:
            Score basé sur les hashtags de la ville
        """
        all_hashtags = set()
        
        # Extraction hashtags de la bio
        if bio:
            bio_hashtags = self._extract_hashtags(bio)
            all_hashtags.update(bio_hashtags)
        
        # Extraction hashtags des posts
        for post in posts[:self.max_posts_analyze]:
            # Hashtags directs du DTO
            if post.hashtags:
                all_hashtags.update(f'#{tag.lower()}' for tag in post.hashtags)
            
            # Hashtags dans la caption
            caption = self._extract_post_caption(post)
            if caption:
                post_hashtags = self._extract_hashtags(caption)
                all_hashtags.update(post_hashtags)
        
        if not all_hashtags:
            return 0.0
        
        # Comptage des hashtags de la ville cible
        city_hashtag_matches = 0
        for hashtag in all_hashtags:
            hashtag_clean = hashtag.lower()
            if hashtag_clean in [h.lower() for h in self.city_config['hashtags']]:
                city_hashtag_matches += 1
        
        # Score basé sur la proportion
        if city_hashtag_matches == 0:
            return 0.0
        
        hashtag_ratio = city_hashtag_matches / max(len(all_hashtags), 1)
        
        # Bonus pour usage fréquent
        if city_hashtag_matches >= 3:
            hashtag_ratio = min(hashtag_ratio * 1.5, 1.0)
        
        return hashtag_ratio
    
    def _extract_hashtags(self, text: str) -> Set[str]:
        """
        Extrait les hashtags d'un texte.
        
        Args:
            text: Texte à analyser
            
        Returns:
            Ensemble de hashtags (avec #)
        """
        if not text:
            return set()
        
        hashtag_pattern = r'#(\w+)'
        hashtags = re.findall(hashtag_pattern, text)
        return {f'#{tag.lower()}' for tag in hashtags}
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_geographic_breakdown(self, 
                                user: UserEntityDTO, 
                                posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score géographique.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse détaillée de la présence géographique
        """
        if not posts:
            posts = []
        
        # Extraction des données
        bio = user.biography or ''
        
        # Calcul des sous-scores
        location_score = self._analyze_post_locations(posts)
        bio_score = self._analyze_bio_indicators(bio)
        content_score = self._analyze_content_indicators(posts)
        hashtag_score = self._analyze_hashtag_indicators(bio, posts)
        
        # Score final
        final_score = (
            self.weight_post_locations * location_score +
            self.weight_bio_indicators * bio_score +
            self.weight_content_indicators * content_score +
            self.weight_hashtags * hashtag_score
        )
        
        # Extraction des indicateurs détectés
        detected_indicators = self._extract_detected_indicators(user, posts)
        
        # Extraction des localisations détectées
        detected_locations = []
        for post in posts[:20]:
            location = self._extract_post_location(post)
            if location:
                detected_locations.append(location)
        
        return {
            'target_city': self.city_config['name'],
            'final_score': final_score,
            'component_scores': {
                'post_locations': {
                    'score': location_score,
                    'weight': self.weight_post_locations,
                    'contribution': self.weight_post_locations * location_score,
                    'detected_locations': list(set(detected_locations))[:10]
                },
                'bio_indicators': {
                    'score': bio_score,
                    'weight': self.weight_bio_indicators,
                    'contribution': self.weight_bio_indicators * bio_score
                },
                'content_indicators': {
                    'score': content_score,
                    'weight': self.weight_content_indicators,
                    'contribution': self.weight_content_indicators * content_score,
                    'posts_analyzed': min(len(posts), self.max_posts_analyze)
                },
                'hashtag_indicators': {
                    'score': hashtag_score,
                    'weight': self.weight_hashtags,
                    'contribution': self.weight_hashtags * hashtag_score
                }
            },
            'detected_indicators': detected_indicators,
            'city_info': {
                'name': self.city_config['name'],
                'region': self.city_config['region'],
                'department': self.city_config['department']
            },
            'probability_assessment': self._assess_geographic_probability(final_score),
            'user_info': {
                'username': user.name,
                'user_id': user.id,
                'has_bio': bool(bio)
            }
        }
    
    def _extract_detected_indicators(self, 
                                    user: UserEntityDTO, 
                                    posts: List[PostEntityDTO]) -> Dict[str, List[str]]:
        """
        Extrait les indicateurs géographiques détectés dans les posts.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste de posts
            
        Returns:
            Dictionnaire des indicateurs détectés par catégorie
        """
        all_text = ''
        
        # Ajout de la bio
        if user.biography:
            all_text += user.biography + ' '
        
        # Ajout des posts
        for post in posts[:20]:
            caption = self._extract_post_caption(post)
            location = self._extract_post_location(post)
            if caption:
                all_text += caption + ' '
            if location:
                all_text += location + ' '
        
        all_text_lower = all_text.lower()
        
        detected = {
            'landmarks': [],
            'universities': [],
            'neighborhoods': [],
            'transport': [],
            'events': [],
            'hashtags': []
        }
        
        # Landmarks
        for landmark in self.city_config['landmarks']:
            if landmark.lower() in all_text_lower:
                detected['landmarks'].append(landmark)
        
        # Universités
        for uni in self.city_config['universities']:
            if uni.lower() in all_text_lower:
                detected['universities'].append(uni)
        
        # Quartiers
        for neighborhood in self.city_config['neighborhoods']:
            if neighborhood.lower() in all_text_lower:
                detected['neighborhoods'].append(neighborhood)
        
        # Transports
        for transport in self.city_config['transport']:
            if transport.lower() in all_text_lower:
                detected['transport'].append(transport)
        
        # Événements
        for event in self.city_config.get('events', []):
            if event.lower() in all_text_lower:
                detected['events'].append(event)
        
        # Hashtags
        all_hashtags = self._extract_hashtags(all_text)
        city_hashtags = [h.lower() for h in self.city_config['hashtags']]
        for hashtag in all_hashtags:
            if hashtag.lower() in city_hashtags:
                detected['hashtags'].append(hashtag)
        
        return detected
    
    def _assess_geographic_probability(self, score: float) -> Dict[str, str]:
        """
        Évalue la probabilité de présence géographique basée sur le score.
        
        Args:
            score: Score géographique final
            
        Returns:
            Niveau et description de probabilité
        """
        city_name = self.city_config['name']
        
        if score >= 0.80:
            level = 'very_high'
            description = f'Très forte probabilité - Profil clairement basé à {city_name}'
        elif score >= 0.60:
            level = 'high'
            description = f'Forte probabilité - Présence significative à {city_name}'
        elif score >= 0.40:
            level = 'moderate'
            description = f'Probabilité modérée - Quelques liens avec {city_name}'
        elif score >= 0.20:
            level = 'low'
            description = f'Faible probabilité - Peu d\'indicateurs de {city_name}'
        else:
            level = 'minimal'
            description = f'Très faible probabilité - Aucun lien avec {city_name}'
        
        return {
            'level': level,
            'description': description
        }
    
    def analyze_geographic_presence(self, 
                                   user: UserEntityDTO, 
                                   posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse complète de la présence géographique avec insights détaillés.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse complète de la géographie
        """
        try:
            score = self.calculate(user, posts)
        except ScoreCalculationError:
            return {'error': 'Impossible de calculer le score géographique'}
        
        breakdown = self.get_geographic_breakdown(user, posts)
        
        # Niveau de présence géographique
        probability = breakdown['probability_assessment']
        
        # Forces et faiblesses
        component_scores = breakdown['component_scores']
        strengths = []
        gaps = []
        
        for component_name, component_data in component_scores.items():
            score_value = component_data.get('score', 0)
            if score_value >= 0.7:
                strengths.append(component_name)
            elif score_value <= 0.3:
                gaps.append(component_name)
        
        # Recommandations
        recommendations = self._generate_geographic_recommendations(component_scores, posts)
        
        return {
            'geographic_score': score,
            'probability_level': probability['level'],
            'probability_description': probability['description'],
            'target_city': self.city_config['name'],
            'detailed_breakdown': breakdown,
            'strengths': strengths,
            'gaps': gaps,
            'recommendations': recommendations,
            'detected_indicators': breakdown['detected_indicators'],
            'city_info': breakdown['city_info'],
            'user_info': breakdown['user_info']
        }
    
    def _generate_geographic_recommendations(self, 
                                            component_scores: Dict[str, Dict], 
                                            posts: Optional[List[PostEntityDTO]]) -> List[str]:
        """
        Génère des recommandations pour améliorer la détection géographique.
        
        Args:
            component_scores: Scores des composants
            posts: Liste de posts
            
        Returns:
            Liste de recommandations
        """
        recommendations = []
        city_name = self.city_config['name']
        
        location_score = component_scores.get('post_locations', {}).get('score', 0)
        bio_score = component_scores.get('bio_indicators', {}).get('score', 0)
        content_score = component_scores.get('content_indicators', {}).get('score', 0)
        hashtag_score = component_scores.get('hashtag_indicators', {}).get('score', 0)
        
        if location_score < 0.3:
            recommendations.append(
                f"Ajouter des géotags {city_name} aux posts pour améliorer la visibilité locale"
            )
        
        if bio_score < 0.3:
            recommendations.append(
                f"Mentionner {city_name} ou des lieux emblématiques dans la bio"
            )
        
        if content_score < 0.3:
            recommendations.append(
                f"Créer du contenu autour des lieux, événements et culture de {city_name}"
            )
        
        if hashtag_score < 0.3:
            recommendations.append(
                f"Utiliser les hashtags locaux populaires (ex: {', '.join(self.city_config['hashtags'][:3])})"
            )
        
        if not posts or len(posts) < 10:
            recommendations.append(
                "Publier plus de contenu pour améliorer l'analyse géographique"
            )
        
        return recommendations
    
    def get_comprehensive_geographic_analysis(self, 
                                             user: UserEntityDTO, 
                                             posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse complète et exhaustive de la présence géographique.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse géographique complète avec tous les insights
        """
        analysis = self.analyze_geographic_presence(user, posts)
        
        if 'error' in analysis:
            return analysis
        
        breakdown = analysis.get('detailed_breakdown', {})
        
        return {
            'summary': {
                'geographic_score': analysis['geographic_score'],
                'probability_level': analysis['probability_level'],
                'target_city': analysis['target_city'],
                'probability_description': analysis['probability_description']
            },
            'detailed_breakdown': breakdown,
            'strengths': analysis['strengths'],
            'gaps': analysis['gaps'],
            'detected_indicators': analysis['detected_indicators'],
            'recommendations': analysis['recommendations'],
            'component_contributions': {
                name: data['contribution']
                for name, data in breakdown['component_scores'].items()
            },
            'city_info': analysis['city_info'],
            'user_info': analysis['user_info']
        }