"""
Scorer géographique permettant de détecter et scorer les utilisateurs
en fonction de leur localisation et d'indicateurs spécifiques par ville.
"""

import re
from typing import Dict, Any, List, Set

import logging
import numpy as np
from difflib import SequenceMatcher

from ..core.base_scorer import BaseScorer
from ..core.score_registry import register_scorer
from  ..core.keywords import CityIndicators

logger = logging.getLogger(__name__)



@register_scorer(category='demographie')
class GeographicScorer(BaseScorer):
    """
    Scorer géographique qui détecte et score les utilisateurs selon leur localisation
    et des indicateurs spécifiques par ville.
    """
    
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer géographique.
        
        Args:
            config: Configuration contenant:
                - target_city: Ville cible pour le scoring (ex: 'rouen', 'toulouse', le_havre')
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
            f"GeographicScorer initialisé pour {self.city_config['name']} "
            f"avec {len(self.city_config['landmarks'])} points d'intérêt"
        )
    
    def calculate(self, user_data: Dict[str, Any], user_posts: List[Dict[str, Any]]) -> float:
        """
        Calcule le score géographique pour un utilisateur.
        
        Args:
            user_data: Données utilisateur contenant localisation et bio
            user_posts: Liste des posts récents
            
        Returns:
            Score géographique entre 0 et 1
        """

        scores = self._compute_component_scores(user_data, user_posts)
        # Extraction des données

        return scores["final_score"]

    def _compute_component_scores(self, user_data: Dict[str, Any], user_posts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calcule tous les sous-scores et le score final."""
        bio = self._safe_get(user_data, 'bio', '')
        recent_posts = user_posts if user_posts else []

        # Sous-scores
        location_score = self._analyze_post_locations(recent_posts)
        bio_score = self._analyze_bio_indicators(bio)
        content_score = self._analyze_content_indicators(recent_posts)
        hashtag_score = self._analyze_hashtag_indicators(bio, recent_posts)

        # Score final
        final_score = (
                self.weight_post_locations * location_score +
                self.weight_bio_indicators * bio_score +
                self.weight_content_indicators * content_score +
                self.weight_hashtags * hashtag_score
        )

        return {
            "final_score": final_score,
            "location_score": location_score,
            "bio_score": bio_score,
            "content_score": content_score,
            "hashtag_score": hashtag_score,
        }

    def _analyze_post_locations(self, posts: List[Dict[str, Any]]) -> float:
        """
        Analyse les champs location des posts.

        Args:
            posts: Liste des posts

        Returns:
            Score basé sur la correspondance avec la ville cible
        """
        location_scores = []

        for post in posts:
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

    def _analyze_content_indicators(self, posts: List[Dict[str, Any]]) -> float:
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

        for post in posts:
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
    
    def _analyze_hashtag_indicators(self, bio: str, posts: List[Dict[str, Any]]) -> float:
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

    def _extract_post_caption(self, post: Dict[str, Any]) -> str:
        """Extrait le texte d'un post."""
        # Priorité 1: champ caption direct
        if 'caption' in post and isinstance(post['caption'], str):
            return post['caption']

        # Priorité 2: caption dans json
        if 'json' in post and isinstance(post['json'], dict):
            caption_data = post['json'].get('caption')
            if isinstance(caption_data, dict):
                return caption_data.get('text', '')
            elif isinstance(caption_data, str):
                return caption_data

        # Autres champs possibles
        caption_fields = ['text', 'description']
        for field in caption_fields:
            if field in post:
                caption_data = post[field]
                if isinstance(caption_data, dict):
                    return caption_data.get('text', '')
                elif isinstance(caption_data, str):
                    return caption_data

        return ''
    
    def _extract_post_location(self, post: Dict[str, Any]) -> str:
        """Extrait la localisation d'un post."""
        # Priorité 1: champ location direct
        if 'location' in post and post['location']:
            location_data = post['location']
            if isinstance(location_data, dict):
                return location_data.get('name', '') or location_data.get('city', '')
            elif isinstance(location_data, str):
                return location_data

        # Priorité 2: location dans json
        if 'json' in post and isinstance(post['json'], dict):
            location_data = post['json'].get('location')
            if location_data:
                if isinstance(location_data, dict):
                    return location_data.get('name', '') or location_data.get('city', '')
                elif isinstance(location_data, str):
                    return location_data

        # Autres champs possibles
        location_fields = ['place', 'venue']
        for field in location_fields:
            if field in post:
                location_data = post[field]
                if isinstance(location_data, dict):
                    return location_data.get('name', '') or location_data.get('city', '')
                elif isinstance(location_data, str):
                    return location_data

        return ''
    
    def _extract_hashtags(self, text: str) -> Set[str]:
        """Extrait les hashtags d'un texte."""
        if not text:
            return set()
        
        hashtag_pattern = r'#(\w+)'
        hashtags = re.findall(hashtag_pattern, text)
        return {f'#{tag.lower()}' for tag in hashtags}
    

    
    def get_geographic_breakdown(self, user_data: Dict[str, Any], 
                                 user_posts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score géographique.
        
        Args:
            user_data: Données utilisateur
            user_posts: Liste des posts
            
        Returns:
            Analyse détaillée de la présence géographique
        """

        scores = self._compute_component_scores(user_data, user_posts)
        recent_posts = user_posts if user_posts else []


        # Extraction des indicateurs détectés
        detected_indicators = self._extract_detected_indicators(recent_posts)

        # Extraction des localisations détectées
        detected_locations = []
        for post in recent_posts[:20]:
            location = self._extract_post_location(post)
            if location:
                detected_locations.append(location)
        
        return {
            'target_city': self.city_config['name'],
            'final_score': scores["final_score"],
            'component_scores': {
                'post_locations': {
                    'score': scores["location_score"],
                    'weight': self.weight_post_locations,
                    'contribution': self.weight_post_locations * scores["location_score"],
                    'detected_location': list(set(detected_locations))[:10]
                },
                'bio_indicators': {
                    'score': scores["bio_score"],
                    'weight': self.weight_bio_indicators,
                    'contribution': self.weight_bio_indicators * scores["bio_score"]
                },
                'content_indicators': {
                    'score': scores["content_score"],
                    'weight': self.weight_content_indicators,
                    'contribution': self.weight_content_indicators * scores["content_score"],
                    'posts_analyzed': min(len(recent_posts), self.max_posts_analyze)
                },
                'hashtag_indicators': {
                    'score': scores["hashtag_score"],
                    'weight': self.weight_hashtags,
                    'contribution': self.weight_hashtags * scores["hashtag_score"]
                }
            },
            'detected_indicators': detected_indicators,
            'city_info': {
                'name': self.city_config['name'],
                'region': self.city_config['region'],
                'department': self.city_config['department']
            },
            'probability_assessment': self._assess_geographic_probability(scores["final_score"])
        }

    def _extract_detected_indicators(self, posts: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Extrait les indicateurs géographiques détectés dans les posts."""
        all_text = ''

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
        """Évalue la probabilité de présence géographique basée sur le score."""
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