"""
Scorer géographique ULTRA-OPTIMISÉ avec KeywordManager centralisé.
✅ CORRECTION: Inclusion du username (user.id) dans l'analyse
✅ Preprocessing robuste pour détecter les villes dans les usernames
✅ Patterns pré-compilés depuis KeywordManager
✅ Vectorisation NumPy maximale
✅ Cache LRU pour fuzzy matching
✅ Intersections de sets O(1)
"""

import re
from typing import Dict, Any, List, Set, Optional
from functools import lru_cache
import logging
import numpy as np
from difflib import SequenceMatcher

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from ..core.score_registry import register_scorer
from ..core.keyword_manager import keyword_manager  # ✅ IMPORT GLOBAL
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

logger = logging.getLogger(__name__)


@register_scorer(category='demographie')
class GeographicScorer(BaseScorer):
    """
    Scorer géographique ultra-optimisé avec KeywordManager centralisé.
    
    🚀 Optimisations majeures:
    - Configuration centralisée via KeywordManager (singleton)
    - ✅ FIX: Inclusion du username (user.id) dans l'analyse
    - ✅ FIX: Preprocessing pour détecter villes dans usernames (_rencontrerouen_)
    - Patterns pré-compilés au démarrage de l'app
    - Vectorisation NumPy pour tous les calculs
    - Cache LRU pour fuzzy matching (évite recalculs)
    - Sets pour intersections O(1) au lieu de O(n)
    - Extraction unique des données (une seule passe)
    """
    
    REQUIRED_USER_FIELDS = ['name', 'biography', 'id']
    REQUIRES_POSTS = True
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Optional[Dict[str, Any]] = None, target_city: Optional[str] = None):
        
        """
        Initialise le scorer géographique.
        
        ✅ FIX: target_city peut être passé dynamiquement
        
        Args:
            config: Configuration optionnelle
            target_city: Ville cible (override la config)
        """
        super().__init__(config)
        
        # ✅ Ville cible
        self.target_city = target_city or self.config.get('target_city', 'rouen')
        self.target_city = self.target_city.lower().strip()
        
        logger.info(f"🌍 GeographicScorer initialisé pour: {self.target_city}")
        
        # ✅ RÉCUPÉRATION DEPUIS KEYWORD_MANAGER (déjà initialisé)
        self.city_pattern = keyword_manager.get_city_patterns(self.target_city)
        
        if not self.city_pattern:
            available_cities = keyword_manager.get_all_cities()
            raise ValueError(
                f"Ville '{self.target_city}' non configurée. "
                f"Villes disponibles: {', '.join(available_cities)}"
            )
        
        # ✅ RÉCUPÉRATION DES PATTERNS PRÉ-COMPILÉS (déjà faits au démarrage)
        self.city_name_patterns = self.city_pattern.get('aliases', [])
        self.landmark_patterns = self.city_pattern.get('landmarks', [])
        self.hashtag_patterns = self.city_pattern.get('hashtags', [])
        
        # ✅ RÉCUPÉRATION ET VALIDATION DES HASHTAGS (CONVERSION FORCÉE EN SET)
        city_hashtags_raw = keyword_manager.get_city_hashtags(self.target_city)
        
        # Conversion de sécurité : garantit que c'est un set
        if isinstance(city_hashtags_raw, set):
            self.city_hashtags_set = city_hashtags_raw
        elif isinstance(city_hashtags_raw, (list, tuple)):
            self.city_hashtags_set = set(city_hashtags_raw)
            logger.warning(
                f"⚠️ city_hashtags pour {self.target_city} n'était pas un set, "
                f"conversion effectuée depuis {type(city_hashtags_raw).__name__}"
            )
        else:
            self.city_hashtags_set = set()
            logger.error(
                f"❌ city_hashtags pour {self.target_city} a un type invalide: "
                f"{type(city_hashtags_raw).__name__}"
            )
        
        # ✅ Extraction de la config complète de la ville
        from ..core.keywords import CityIndicators
        city_config = CityIndicators.CITIES_CONFIG.get(self.target_city)
        
        if not city_config:
            raise ValueError(f"Configuration manquante pour {self.target_city}")
        
        # Stockage config pour breakdown
        self.city_config = city_config
        
        # ✅ PRÉ-CALCUL: Conversion FORCÉE en sets pour matching O(1)
        # Avec validation de type pour chaque élément
        
        def safe_set_conversion(data: Any, field_name: str) -> Set[str]:
            """Convertit de manière sécurisée n'importe quelle structure en set de strings."""
            try:
                if isinstance(data, set):
                    return {str(item).lower() for item in data}
                elif isinstance(data, (list, tuple)):
                    return {str(item).lower() for item in data}
                elif isinstance(data, dict):
                    # Si c'est un dict, on prend les clés
                    return {str(key).lower() for key in data.keys()}
                else:
                    logger.warning(
                        f"⚠️ {field_name} a un type inattendu: {type(data).__name__}, "
                        f"retourne set vide"
                    )
                    return set()
            except Exception as e:
                logger.error(
                    f"❌ Erreur conversion {field_name} en set: {str(e)}, "
                    f"retourne set vide"
                )
                return set()
        
        self.landmarks_set = safe_set_conversion(
            city_config.get('landmarks', []), 
            'landmarks'
        )
        self.universities_set = safe_set_conversion(
            city_config.get('universities', []), 
            'universities'
        )
        self.neighborhoods_set = safe_set_conversion(
            city_config.get('neighborhoods', []), 
            'neighborhoods'
        )
        self.transport_set = safe_set_conversion(
            city_config.get('transport', []), 
            'transport'
        )
        self.events_set = safe_set_conversion(
            city_config.get('events', []), 
            'events'
        )
        self.local_expr_set = safe_set_conversion(
            city_config.get('local_expressions', []), 
            'local_expressions'
        )
        
        # ✅ VALIDATION FINALE: Vérification que tous les sets sont bien des sets
        sets_to_validate = {
            'city_hashtags_set': self.city_hashtags_set,
            'landmarks_set': self.landmarks_set,
            'universities_set': self.universities_set,
            'neighborhoods_set': self.neighborhoods_set,
            'transport_set': self.transport_set,
            'events_set': self.events_set,
            'local_expr_set': self.local_expr_set
        }
        
        for set_name, set_value in sets_to_validate.items():
            if not isinstance(set_value, set):
                raise TypeError(
                    f"❌ ERREUR CRITIQUE: {set_name} n'est pas un set mais un "
                    f"{type(set_value).__name__}. "
                    f"Cela causera des erreurs d'intersection (&)."
                )
        
        # ✅ Poids des composants
        self.weight_post_locations = self.weights.get('post_locations', 0.40)
        self.weight_bio_indicators = self.weights.get('bio_indicators', 0.25)
        self.weight_content_indicators = self.weights.get('content_indicators', 0.25)
        self.weight_hashtags = self.weights.get('hashtags', 0.10)
        
        # ✅ Paramètres d'analyse
        self.params = config.get('parameters', {})
        self.max_posts_analyze = self.params.get('max_posts_analyze', 100)
        self.fuzzy_match_threshold = self.params.get('fuzzy_match_threshold', 0.8)
        
        # ✅ VECTORISATION: Pré-calcul du vecteur de poids
        self.weights_vector = np.array([
            self.weight_post_locations,
            self.weight_bio_indicators,
            self.weight_content_indicators,
            self.weight_hashtags
        ], dtype=np.float32)
        
        # ✅ Pattern unique pour extraction hashtags
        self.hashtag_pattern = re.compile(r'#(\w+)', re.IGNORECASE)
        
        # ✅ LOG DE CONFIRMATION AVEC STATISTIQUES
        logger.info(
            f"✅ GeographicScorer initialisé pour {city_config['name']}: "
            f"landmarks={len(self.landmarks_set)}, "
            f"universities={len(self.universities_set)}, "
            f"neighborhoods={len(self.neighborhoods_set)}, "
            f"transport={len(self.transport_set)}, "
            f"events={len(self.events_set)}, "
            f"hashtags={len(self.city_hashtags_set)}, "
            f"local_expr={len(self.local_expr_set)}"
        )


    def set_target_city(self, target_city: str):
        """
        Change dynamiquement la ville cible du scorer.
        
        ✅ NOUVEAU : Permet de réutiliser le même scorer pour différentes villes
        
        Args:
            target_city: Nouvelle ville cible
        """
        if target_city == self.target_city:
            # Ville déjà configurée, rien à faire
            return
        
        logger.info(f"🔄 GeographicScorer: Changement de ville {self.target_city} → {target_city}")
        
        # Mise à jour de la ville
        old_city = self.target_city
        self.target_city = target_city.lower().strip()
        
        # ✅ RÉCUPÉRATION des patterns pour la nouvelle ville
        self.city_pattern = keyword_manager.get_city_patterns(self.target_city)
        
        if not self.city_pattern:
            # Ville non configurée, rollback
            self.target_city = old_city
            available_cities = keyword_manager.get_all_cities()
            raise ValueError(
                f"Ville '{target_city}' non configurée. "
                f"Villes disponibles: {', '.join(available_cities)}"
            )
        
        # ✅ MISE À JOUR des patterns pré-compilés
        self.city_name_patterns = self.city_pattern.get('aliases', [])
        self.landmark_patterns = self.city_pattern.get('landmarks', [])
        self.hashtag_patterns = self.city_pattern.get('hashtags', [])
        
        # ✅ MISE À JOUR des hashtags
        city_hashtags_raw = keyword_manager.get_city_hashtags(self.target_city)
        if isinstance(city_hashtags_raw, set):
            self.city_hashtags_set = city_hashtags_raw
        elif isinstance(city_hashtags_raw, (list, tuple)):
            self.city_hashtags_set = set(city_hashtags_raw)
        else:
            self.city_hashtags_set = set()
        
        # ✅ MISE À JOUR de la config complète de la ville
        from ..core.keywords import CityIndicators
        city_config = CityIndicators.CITIES_CONFIG.get(self.target_city)
        
        if not city_config:
            # Config manquante, rollback
            self.target_city = old_city
            raise ValueError(f"Configuration manquante pour {target_city}")
        
        self.city_config = city_config
        
        # ✅ MISE À JOUR des sets pour matching O(1)
        def safe_set_conversion(data: Any, field_name: str) -> Set[str]:
            """Convertit de manière sécurisée n'importe quelle structure en set de strings."""
            try:
                if isinstance(data, set):
                    return {str(item).lower() for item in data}
                elif isinstance(data, (list, tuple)):
                    return {str(item).lower() for item in data}
                elif isinstance(data, dict):
                    return {str(key).lower() for key in data.keys()}
                else:
                    return set()
            except Exception:
                return set()
        
        self.landmarks_set = safe_set_conversion(city_config.get('landmarks', []), 'landmarks')
        self.universities_set = safe_set_conversion(city_config.get('universities', []), 'universities')
        self.neighborhoods_set = safe_set_conversion(city_config.get('neighborhoods', []), 'neighborhoods')
        self.transport_set = safe_set_conversion(city_config.get('transport', []), 'transport')
        self.events_set = safe_set_conversion(city_config.get('events', []), 'events')
        self.local_expr_set = safe_set_conversion(city_config.get('local_expressions', []), 'local_expressions')
        
        # ✅ VIDAGE du cache LRU (les localisations matchent maintenant une autre ville)
        self._match_location_cached.cache_clear()
        
        logger.info(
            f"✅ GeographicScorer reconfiguré pour {city_config['name']}: "
            f"landmarks={len(self.landmarks_set)}, "
            f"universities={len(self.universities_set)}, "
            f"hashtags={len(self.city_hashtags_set)}"
        )
    
    def _preprocess_text_for_matching(self, text: str) -> str:
        """
        🔧 FIX CRITIQUE: Preprocessing amélioré pour détecter les villes.
        
        Transformations :
        - "_rencontrerouen_" → "rencontre rouen"  
        - "RencontreRouen" → "rencontre rouen"  
        - "user-name-city" → "user name city"
        
        Args:
            text: Texte brut contenant bio + name + username
            
        Returns:
            Texte nettoyé et normalisé en minuscules
        """
        if not text:
            return ''
        
        # 1. Remplace les underscores, tirets, points par des espaces
        text = re.sub(r'[_\-\.]+', ' ', text)
        
        # 2. Sépare les mots collés en CamelCase
        text = re.sub(r'([a-z])([A-Z])', r'\\1 \\2', text)
        
        # 3. ✅ NOUVEAU : Sépare les mots de villes collés aux autres mots
        # Exemple : "rencontrerouen" → "rencontre rouen"
        common_cities = [
            'rouen', 'toulouse', 'paris', 'lyon', 'marseille', 'lehavre',
            'lille', 'bordeaux', 'nantes', 'strasbourg', 'montpellier','le_havre'
        ]
        
        for city in common_cities:
            # Pattern : [mot][ville] → [mot] [ville]
            # Exemple : "rencontrerouen" → "rencontre rouen"
            pattern = re.compile(r'(\\w+)(' + city + r')', re.IGNORECASE)
            text = pattern.sub(r'\\1 \\2', text)
            
            # Pattern inverse : [ville][mot] → [ville] [mot]
            # Exemple : "rouenrencontre" → "rouen rencontre"
            pattern_inv = re.compile(r'(' + city + r')(\\w+)', re.IGNORECASE)
            text = pattern_inv.sub(r'\\1 \\2', text)
        
        # 4. Conversion en minuscules
        text = text.lower()
        
        # 5. Suppression des espaces multiples
        text = re.sub(r'\\s+', ' ', text)
        
        return text.strip()
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """🚀 Calcul optimisé avec extraction unique et vectorisation."""
        try:
            logger.info(f"🌍 Calcul geographic pour {user.id} - ville: {self.target_city}")
            # ✅ FIX CRITIQUE: Séparation pour bonus spécifiques
            username_raw = user.id or ''
            name_raw = user.name or ''
            bio_raw = user.biography or ''
            
            username_processed = self._preprocess_text_for_matching(username_raw)
            name_processed = self._preprocess_text_for_matching(name_raw)
            bio_processed = self._preprocess_text_for_matching(bio_raw)
            
            # Combiner pour analyse complète
            combined_text = f"{bio_processed} {name_processed} {username_processed}"
            
            posts = posts or []
            
            # Debug log
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(
                    f"Géo {self.city_config['name']}: Analyse de '{user.id}' "
                    f"(username: '{username_raw}', name: '{name_raw}')"
                )
            
            # ✅ ANALYSE VECTORISÉE (une seule passe)
            scores = self._analyze_all_components_vectorized(combined_text, posts)
            
            # ✅ NOUVEAUX BONUS pour sources fiables
            username_bonus = 0.0
            name_bonus = 0.0
            
            # Bonus USERNAME (source ultra-fiable)
            if self.target_city in username_processed:
                username_bonus = 0.25
                logger.debug(f"✓ BONUS USERNAME: '{self.target_city}' dans '{username_raw}'")
            
            # Bonus NAME/Display Name (source très fiable)
            if self.target_city in name_processed:
                name_bonus = 0.20
                logger.debug(f"✓ BONUS NAME: '{self.target_city}' dans '{name_raw}'")
            
            # Appliquer les bonus au score bio
            total_bonus = username_bonus + name_bonus
            scores[1] = min(scores[1] + total_bonus, 1.0)
            
            # ✅ VECTORISATION: Produit scalaire pour score final
            geographic_score = float(np.dot(self.weights_vector, scores))
            
            logger.debug(
                f"Géo {self.city_config['name']}: User '{user.id}' - "
                f"loc={scores[0]:.3f}, bio={scores[1]:.3f} "
                f"(username_bonus={username_bonus:.3f}, name_bonus={name_bonus:.3f}), "
                f"content={scores[2]:.3f}, hashtags={scores[3]:.3f} "
                f"-> FINAL={geographic_score:.3f}"
            )
            
            return geographic_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul géographie: {str(e)}",
                e
            )
    
    def _analyze_all_components_vectorized(self, 
                                          bio: str, 
                                          posts: List[PostEntityDTO]) -> np.ndarray:
        """
        🚀 OPTIMISATION MAJEURE: Analyse tous les composants en UNE SEULE PASSE.
        Retourne [location_score, bio_score, content_score, hashtag_score].
        """
        
        bio_lower = bio.lower() if bio else ''
        
        # ==================== COMPOSANT 1: POST LOCATIONS ====================
        location_score = self._analyze_post_locations_optimized(posts)
        
        # ==================== COMPOSANT 2: BIO INDICATORS ====================
        bio_score = self._analyze_bio_optimized(bio_lower)
        
        # ==================== COMPOSANT 3: CONTENT INDICATORS ====================
        content_score = self._analyze_content_vectorized(posts)
        
        # ==================== COMPOSANT 4: HASHTAGS ====================
        hashtag_score = self._analyze_hashtags_optimized(bio, posts)
        
        return np.array([location_score, bio_score, content_score, hashtag_score], dtype=np.float32)
    
    def _analyze_post_locations_optimized(self, posts: List[PostEntityDTO]) -> float:
        """🚀 Analyse optimisée des localisations avec cache LRU."""
        if not posts:
            return 0.0
        
        location_scores = []
        
        for post in posts[:self.max_posts_analyze]:
            location = self._extract_post_location(post)
            if location:
                score = self._match_location_cached(location)
                if score > 0:
                    location_scores.append(score)
        
        if not location_scores:
            return 0.0
        
        # Score moyen avec bonus de consistance
        avg_score = np.mean(location_scores)
        location_ratio = len(location_scores) / len(posts)
        consistency_bonus = min(location_ratio * 0.2, 0.2)
        
        return min(avg_score + consistency_bonus, 1.0)
    
    @lru_cache(maxsize=10000)
    def _match_location_cached(self, location: str) -> float:
        """🚀 CACHE LRU: Évite de recalculer le matching pour les mêmes localisations."""
        if not location or len(location.strip()) < 2:
            return 0.0
        
        location_lower = location.lower()
        
        # ✅ Matching rapide avec patterns pré-compilés
        for pattern in self.city_name_patterns:
            if pattern.search(location_lower):
                return 1.0
        
        # Fuzzy matching (coûteux, donc en dernier)
        similarity = SequenceMatcher(None, location_lower, self.target_city).ratio()
        if similarity >= self.fuzzy_match_threshold:
            return 0.85
        
        return 0.0
    
    def _extract_post_location(self, post: PostEntityDTO) -> str:
        """Extraction optimisée de la localisation."""
        # Priorité 1: champ location direct
        if post.location:
            if isinstance(post.location, dict):
                return post.location.get('name', '') or post.location.get('city', '')
            elif isinstance(post.location, str):
                return post.location
        
        # Priorité 2: json_data (fallback unique)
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
    
    def _analyze_bio_optimized(self, bio_lower: str) -> float:
        """🚀 Analyse optimisée de la bio avec patterns et sets."""
        if not bio_lower or len(bio_lower.strip()) < 1:
            return 0.0
        
        total_score = 0.0
        bio_words = set(bio_lower.split())
        
        # ✅ FIX 1 : MATCHING DIRECT avec bonus pour multiples occurrences
        occurrences = bio_lower.count(self.target_city)
        if occurrences > 0:
            # Score de base pour première occurrence
            total_score += 0.5
            
            # Bonus pour chaque occurrence supplémentaire
            if occurrences > 1:
                extra_bonus = min((occurrences - 1) * 0.2, 0.4)
                total_score += extra_bonus
                logger.debug(
                    f"✓ Ville '{self.target_city}' trouvée {occurrences}x "
                    f"(base: 0.5 + bonus: {extra_bonus:.2f})"
                )
        
        # ✅ FIX 2 : Matching avec patterns regex (seulement si pas de match direct)
        elif any(pattern.search(bio_lower) for pattern in self.city_name_patterns):
            total_score += 0.3
            logger.debug(f"✓ Ville '{self.target_city}' trouvée via patterns regex")

        # ✅ INTERSECTION O(1) avec sets pré-calculés
        landmark_matches = len(bio_words & self.landmarks_set)
        total_score += min(landmark_matches * 0.15, 0.4)
        
        uni_matches = len(bio_words & self.universities_set)
        total_score += min(uni_matches * 0.2, 0.4)
        
        neighborhood_matches = len(bio_words & self.neighborhoods_set)
        total_score += min(neighborhood_matches * 0.1, 0.3)
        
        local_expr_matches = len(bio_words & self.local_expr_set)
        total_score += min(local_expr_matches * 0.15, 0.3)
        
        return min(total_score, 1.0)
    
    def _analyze_content_vectorized(self, posts: List[PostEntityDTO]) -> float:
        """🚀 Analyse vectorisée du contenu avec NumPy."""
        if not posts:
            return 0.0
        
        posts_to_analyze = posts[:self.max_posts_analyze]
        
        # ✅ PRÉ-CALCUL: Extraction en une seule passe
        post_scores = []
        city_mentions_total = 0
        
        for post in posts_to_analyze:
            caption = (post.caption or '').lower()
            
            if not caption or len(caption.strip()) < 1:
                post_scores.append(0.0)
                continue
            
            post_score = 0.0
            caption_words = set(caption.split())
            
            # Matching patterns ville
            for pattern in self.city_name_patterns:
                if pattern.search(caption):
                    post_score += 0.25
                    city_mentions_total += 1
                    break
            
            # ✅ INTERSECTION O(1)
            landmark_count = len(caption_words & self.landmarks_set)
            post_score += min(landmark_count * 0.15, 0.3)
            
            uni_count = len(caption_words & self.universities_set)
            post_score += min(uni_count * 0.2, 0.3)
            
            neighborhood_count = len(caption_words & self.neighborhoods_set)
            post_score += min(neighborhood_count * 0.1, 0.2)
            
            event_count = len(caption_words & self.events_set)
            post_score += min(event_count * 0.1, 0.2)
            
            transport_count = len(caption_words & self.transport_set)
            post_score += min(transport_count * 0.1, 0.2)
            
            local_expr_count = len(caption_words & self.local_expr_set)
            post_score += min(local_expr_count * 0.15, 0.2)
            
            post_scores.append(min(post_score, 1.0))
        
        if not post_scores:
            return 0.0
        
        # ✅ VECTORISATION: Calculs avec NumPy
        scores_array = np.array(post_scores, dtype=np.float32)
        avg_score = np.mean(scores_array)
        
        # Bonus de consistance
        city_ratio = city_mentions_total / len(posts)
        consistency_bonus = min(city_ratio * 0.3, 0.3)
        
        return float(min(avg_score + consistency_bonus, 1.0))
    
    def _analyze_hashtags_optimized(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """🚀 Analyse optimisée des hashtags avec intersection O(1)."""
        
        # ✅ EXTRACTION UNIQUE de tous les hashtags
        all_hashtags = set()
        
        # Hashtags de la bio
        if bio:
            bio_hashtags = self.hashtag_pattern.findall(bio)
            all_hashtags.update(h.lower() for h in bio_hashtags)
        
        # Hashtags des posts
        for post in posts[:self.max_posts_analyze]:
            # Hashtags directs
            if post.hashtags:
                all_hashtags.update(tag.lower() for tag in post.hashtags)
            
            # Hashtags dans la caption
            caption = post.caption or ''
            if caption:
                caption_hashtags = self.hashtag_pattern.findall(caption)
                all_hashtags.update(h.lower() for h in caption_hashtags)
        
        if not all_hashtags:
            return 0.0
        
        # ✅ INTERSECTION O(1): Comptage instantané
        city_hashtag_matches = len(all_hashtags & self.city_hashtags_set)
        
        if city_hashtag_matches == 0:
            return 0.0
        
        # Score basé sur la proportion
        hashtag_ratio = city_hashtag_matches / max(len(all_hashtags), 1)
        
        # Bonus pour usage fréquent
        if city_hashtag_matches >= 3:
            hashtag_ratio = min(hashtag_ratio * 1.5, 1.0)
        
        return hashtag_ratio
    
    def get_geographic_breakdown(self, 
                                user: UserEntityDTO, 
                                posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """Décomposition détaillée optimisée."""
        
        posts = posts or []
        
        # ✅ FIX: Inclusion du username dans l'analyse
        raw_text = f"{user.biography or ''} {user.name or ''} {user.id or ''}"
        bio = self._preprocess_text_for_matching(raw_text)
        
        # Analyse optimisée
        scores = self._analyze_all_components_vectorized(bio, posts)
        final_score = float(np.dot(self.weights_vector, scores))
        
        # Extraction des localisations détectées
        detected_locations = []
        for post in posts[:20]:
            location = self._extract_post_location(post)
            if location:
                detected_locations.append(location)
        
        # Extraction d'indicateurs
        detected_indicators = self._extract_detected_indicators_optimized(user, posts)
        
        return {
            'target_city': self.city_config['name'],
            'final_score': final_score,
            'component_scores': {
                'post_locations': {
                    'score': float(scores[0]),
                    'weight': self.weight_post_locations,
                    'contribution': self.weight_post_locations * scores[0],
                    'detected_locations': list(set(detected_locations))[:10]
                },
                'bio_indicators': {
                    'score': float(scores[1]),
                    'weight': self.weight_bio_indicators,
                    'contribution': self.weight_bio_indicators * scores[1]
                },
                'content_indicators': {
                    'score': float(scores[2]),
                    'weight': self.weight_content_indicators,
                    'contribution': self.weight_content_indicators * scores[2],
                    'posts_analyzed': min(len(posts), self.max_posts_analyze)
                },
                'hashtag_indicators': {
                    'score': float(scores[3]),
                    'weight': self.weight_hashtags,
                    'contribution': self.weight_hashtags * scores[3]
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
                'username': user.id,  # ✅ FIX: Utiliser user.id au lieu de user.name
                'display_name': user.name,
                'user_id': user.id,
                'has_bio': bool(user.biography)
            }
        }
    
    def _extract_detected_indicators_optimized(self, 
                                              user: UserEntityDTO, 
                                              posts: List[PostEntityDTO]) -> Dict[str, List[str]]:
        """🚀 Extraction optimisée avec intersection de sets."""
        
        # ✅ FIX: Inclusion du username dans l'extraction
        raw_text = f"{user.biography or ''} {user.name or ''} {user.id or ''}"
        all_text = self._preprocess_text_for_matching(raw_text) + ' '
        
        for post in posts[:20]: 
            caption = post.caption or ''
            location = self._extract_post_location(post)
            if caption:
                all_text += caption.lower() + ' '
            if location:
                all_text += location.lower() + ' '
        
        all_text_words = set(all_text.lower().split())
        
        # ✅ INTERSECTION O(1) pour chaque catégorie
        detected = {
            'landmarks': list(all_text_words & self.landmarks_set)[:10],
            'universities': list(all_text_words & self.universities_set)[:10],
            'neighborhoods': list(all_text_words & self.neighborhoods_set)[:10],
            'transport': list(all_text_words & self.transport_set)[:10],
            'events': list(all_text_words & self.events_set)[:10],
            'hashtags': []
        }
        
        # Hashtags
        all_hashtags = self.hashtag_pattern.findall(all_text)
        hashtag_set = {h.lower() for h in all_hashtags}
        detected['hashtags'] = list(hashtag_set & self.city_hashtags_set)[:10]
        
        return detected
    
    def _assess_geographic_probability(self, score: float) -> Dict[str, str]:
        """Évaluation de la probabilité géographique."""
        
        city_name = self.target_city.capitalize()
        
        # Classification par seuils
        if score < 0.2:
            level = 'minimal'
            desc = f'Très faible probabilité - Aucun lien avec {city_name}'
        elif score < 0.4:
            level = 'low'
            desc = f'Faible probabilité - Peu d\'indicateurs de {city_name}'
        elif score < 0.6:
            level = 'moderate'
            desc = f'Probabilité modérée - Quelques liens avec {city_name}'
        elif score < 0.8:
            level = 'high'
            desc = f'Forte probabilité - Présence significative à {city_name}'
        else:
            level = 'very_high'
            desc = f'Très forte probabilité - Profil clairement basé à {city_name}'
        
        return {'level': level, 'description': desc}