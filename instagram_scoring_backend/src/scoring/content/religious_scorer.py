"""
Scorer de contenu religieux Instagram basé sur l'analyse NLP et sémantique.
Version refactorisée utilisant les DTOs UserEntityDTO et PostEntityDTO.
"""

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import re
from typing import Dict, Any, List, Optional, Tuple
import logging
import numpy as np

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO
from src.scoring.core.score_registry import register_scorer

from src.scoring.core.keyword_manager import keyword_manager

logger = logging.getLogger(__name__)

@register_scorer(category='content')
class ReligiousScorer(BaseScorer):
    """
    Scorer religieux ultra-optimisé avec vectorisation NumPy et cache.
    
    🚀 Optimisations:
    - Vectorisation complète des calculs
    - Élimination des boucles redondantes
    - Cache LRU pour patterns fréquents
    - Traitement batch des posts
    - Intersection de sets pour hashtags
    """
    
    REQUIRED_USER_FIELDS = ['biography']
    REQUIRES_POSTS = True
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        
        # Poids des composants
        self.weight_bio_keywords = self.weights.get('bio_keywords', 0.1)
        self.weight_content_analysis = self.weights.get('content_analysis', 0.6)
        self.weight_hashtags = self.weights.get('hashtags', 0.3)
        self.max_posts_analyze = config.get('max_posts_analyze', 100)
        
        # Patterns pré-compilés depuis KeywordManager
        self.compiled_religious_patterns = keyword_manager.get_compiled_religious_patterns()
        self.compiled_non_religious_patterns = keyword_manager.get_compiled_non_religious_patterns()
        self.religious_patterns = keyword_manager.get_religious_patterns()
        self.non_religious_patterns = keyword_manager.get_non_religious_patterns()
        
        # Patterns uniques
        self.hashtag_pattern = keyword_manager.get_hashtag_pattern()
        self.bible_ref_pattern = keyword_manager.get_bible_ref_pattern()
        
        # Hashtags religieux (set pour intersection O(1))
        self.religious_hashtags = keyword_manager.get_religious_hashtags()
        
        # ThreadPool pour traitement parallèle (optionnel)
        self.use_parallel = config.get('use_parallel_processing', False)
        if self.use_parallel:
            self.executor = ThreadPoolExecutor(max_workers=4)
        
        logger.info(f"✓ ReligiousScorerOptimized initialisé (parallel={self.use_parallel})")
    
    def _preprocess_text_for_matching(self, text: str) -> str:
        """
        🔧 Preprocessing pour détecter les mots religieux collés.
        
        Transformations :
        - "agn_eaudedieu" → "agn eau de dieu"
        - "JesusChrist" → "Jesus Christ"
        - "user-god-name" → "user god name"
        
        Args:
            text: Texte brut (username, name ou bio)
            
        Returns:
            Texte nettoyé et normalisé
        """
        if not text:
            return ''
        
        # 1. Remplace underscores, tirets, points par espaces
        text = re.sub(r'[_\-\.]+', ' ', text)
        
        # 2. Sépare CamelCase (JesusChrist → Jesus Christ)
        text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
        
        # ✅ 3. NOUVEAU : Sépare mots religieux collés depuis KeywordManager
        # Utilise uniquement les mots core + hiérarchie (plus fiables pour splitting)
        common_religious_words = set(
            keyword_manager.get_religious_keywords()[:50]  # Top 50 mots les plus courants
        )
        
        # Optimisation : trier par longueur décroissante pour éviter les conflits
        # Ex: "jesus" doit être traité avant "je" sinon ça split mal
        sorted_words = sorted(common_religious_words, key=len, reverse=True)
        
        text_lower = text.lower()
        for word in sorted_words:
            word = word.replace('#', '').strip()
            if len(word) < 3:  # Ignore mots trop courts (évite faux positifs)
                continue
            
            # Pattern : [mot][religiousword] → [mot] [religiousword]
            pattern = re.compile(r'(\w+)(' + re.escape(word) + r')', re.IGNORECASE)
            text = pattern.sub(r'\1 \2', text)
            
            # Pattern inverse : [religiousword][mot] → [religiousword] [mot]
            pattern_inv = re.compile(r'(' + re.escape(word) + r')(\w+)', re.IGNORECASE)
            text = pattern_inv.sub(r'\1 \2', text)
        
        # 4. Conversion en minuscules
        text = text.lower()
        
        # 5. Suppression espaces multiples
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()
    
    def calculate(self, 
              user: UserEntityDTO, 
              posts: Optional[List[PostEntityDTO]] = None) -> float:
        """Calcule le score religieux optimisé."""
        try:
            logger.info(f"✝️ Calcul religieux pour {user.id}")
            
            # ✅ FIX CRITIQUE: Séparation pour bonus spécifiques
            username_raw = user.id or ''
            name_raw = user.name or ''
            bio_raw = user.biography or ''
            
            # Preprocessing pour chaque source
            username_processed = self._preprocess_text_for_matching(username_raw)
            name_processed = self._preprocess_text_for_matching(name_raw)
            bio_processed = self._preprocess_text_for_matching(bio_raw)
            
            # Combiner pour analyse complète
            combined_text = f"{bio_processed} {name_processed} {username_processed}"
            
            posts = posts or []
            
            # Debug log
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(
                    f"Religieux: Analyse de '{user.id}' "
                    f"(username: '{username_raw}', name: '{name_raw}')"
                )
            
            # Analyse combinée ultra-optimisée
            combined_scores = self._analyze_combined_content_optimized(combined_text, posts)
            
            # ✅ NOUVEAUX BONUS pour sources fiables
            username_bonus = 0.0
            name_bonus = 0.0
            
            # Bonus USERNAME (source ultra-fiable)
            username_religious_score = self._calculate_text_religiosity(username_processed)
            if username_religious_score > 0.3:
                username_bonus = min(username_religious_score * 0.3, 0.30)
                logger.debug(
                    f"✓ BONUS USERNAME: '{username_raw}' → score={username_religious_score:.2f}, "
                    f"bonus={username_bonus:.2f}"
                )
            
            # Bonus NAME/Display Name (source très fiable)
            name_religious_score = self._calculate_text_religiosity(name_processed)
            if name_religious_score > 0.3:
                name_bonus = min(name_religious_score * 0.25, 0.25)
                logger.debug(
                    f"✓ BONUS NAME: '{name_raw}' → score={name_religious_score:.2f}, "
                    f"bonus={name_bonus:.2f}"
                )
            
            # Appliquer les bonus au score bio
            total_bonus = username_bonus + name_bonus
            combined_scores['bio'] = min(combined_scores['bio'] + total_bonus, 1.0)
            
            # ✅ RENORMALISATION ADAPTATIVE DES POIDS
            has_posts = len(posts) > 0
            has_bio = combined_text and len(combined_text.strip()) > 5
            
            # Calcul des poids effectifs
            if not has_posts and has_bio:
                # Cas 1: Seulement bio disponible → 100% bio
                effective_weights = {
                    'bio': 1.0,
                    'content': 0.0,
                    'hashtags': 0.0
                }
                logger.debug("Renormalisation: bio seule (pas de posts)")
                
            elif has_posts and not has_bio:
                # Cas 2: Seulement posts disponibles → redistribution
                total_remaining = self.weight_content_analysis + self.weight_hashtags
                effective_weights = {
                    'bio': 0.0,
                    'content': self.weight_content_analysis / total_remaining,
                    'hashtags': self.weight_hashtags / total_remaining
                }
                logger.debug("Renormalisation: posts seuls (pas de bio)")
                
            elif not has_posts and not has_bio:
                # Cas 3: Aucune donnée → score 0
                logger.warning("Aucune donnée disponible (ni bio ni posts)")
                return 0.0
                
            else:
                # Cas 4: Bio + Posts → poids normaux
                effective_weights = {
                    'bio': self.weight_bio_keywords,
                    'content': self.weight_content_analysis,
                    'hashtags': self.weight_hashtags
                }
            
            # Calcul du score final avec poids effectifs
            religious_score = (
                effective_weights['bio'] * combined_scores['bio'] +
                effective_weights['content'] * combined_scores['content'] +
                effective_weights['hashtags'] * combined_scores['hashtags']
            )
            
            logger.debug(
                f"Score religieux: {religious_score:.3f} "
                f"(bio={combined_scores['bio']:.2f}×{effective_weights['bio']:.2f} "
                f"[username_bonus={username_bonus:.2f}, name_bonus={name_bonus:.2f}], "
                f"content={combined_scores['content']:.2f}×{effective_weights['content']:.2f}, "
                f"hashtags={combined_scores['hashtags']:.2f}×{effective_weights['hashtags']:.2f})"
            )
            
            return religious_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul religiosité: {str(e)}",
                e
            )
    
    def _analyze_combined_content_optimized(self, bio: str, posts: List[PostEntityDTO]) -> Dict[str, float]:
        """🚀 Analyse combinée ultra-optimisée avec vectorisation."""
        
        bio_lower = bio.lower() if bio else ''
        posts_to_analyze = posts[:self.max_posts_analyze]
        captions = [p.caption.lower() if p.caption else '' for p in posts_to_analyze]
        
        # Concaténation unique pour comptage global
        all_text = bio_lower + ' ' + ' '.join(captions)
        
        # Comptage en une passe avec patterns pré-compilés
        religious_counts = self._count_patterns_bulk(all_text, self.compiled_religious_patterns)
        non_religious_counts = self._count_patterns_bulk(all_text, self.compiled_non_religious_patterns)
        
        # ✅ OPTIMISATION: Intersection de sets pour hashtags (O(1) lookup)
        all_hashtags = self.hashtag_pattern.findall(all_text)
        hashtag_set = {h.lower() for h in all_hashtags}
        religious_hashtag_count = len(hashtag_set & self.religious_hashtags)  # Intersection optimale
        
        # Calculs des scores
        bio_score = self._calculate_bio_score(bio_lower, religious_counts, non_religious_counts)
        content_score = self._calculate_content_score_vectorized(captions)
        hashtag_score = self._calculate_hashtag_score(religious_hashtag_count, len(hashtag_set))
        
        return {
            'bio': bio_score,
            'content': content_score,
            'hashtags': hashtag_score
        }
    
    @lru_cache(maxsize=10000)
    def _count_patterns_cached(self, text: str, pattern_tuple: Tuple) -> int:
        """🚀 Cache les comptages de patterns pour éviter recalculs."""
        total = 0
        for pattern_str in pattern_tuple:
            pattern = re.compile(pattern_str, re.IGNORECASE)
            total += len(pattern.findall(text))
        return total
    
    def _count_patterns_bulk(self, text: str, patterns: List[re.Pattern]) -> int:
        """Compte tous les patterns en une passe."""
        if not text or not patterns:
            return 0
        
        total = 0
        for pattern in patterns:
            total += len(pattern.findall(text))
        
        return total
    
    def _calculate_bio_score(self, bio_lower: str, religious_count: int, 
                        non_religious_count: int) -> float:
        """Calcule le score de bio (inchangé - déjà optimal)."""
        if not bio_lower or len(bio_lower.strip()) < 1:
            return 0.0
        
        # Comptage des mots-clés religieux individuels
        religious_keywords = keyword_manager.get_religious_keywords()
        keyword_matches = 0
        for keyword in religious_keywords:
            keyword_lower = keyword.lower().replace('#', '')
            if len(keyword_lower) > 0:
                # Recherche mot complet
                pattern = r'\b' + re.escape(keyword_lower) + r'\b'
                keyword_matches += len(re.findall(pattern, bio_lower))
        
        # Modifier le calcul du total_religious :
        religious_pattern_matches = sum(
            len(p.findall(bio_lower)) for p in self.religious_patterns
        )
        
        total_religious = religious_count + (religious_pattern_matches * 5.0) + keyword_matches
        penalty = min(non_religious_count * 0.01, 0.1)
        
        bio_words = len(bio_lower.split())
        if bio_words == 0:
            return 0.0
        
        density_score = min(total_religious / bio_words, 0.1) * 2
        density_score = max(density_score - penalty, 0.0)
        
        if total_religious >= 3 and penalty < 0.1:
            density_score = min(density_score * 0.9, 1.0)
        
        return density_score
    
    def _calculate_content_score_vectorized(self, captions: List[str]) -> float:
        """🚀 Version corrigée avec détection complète."""
        if not captions:
            return 0.0
        
        # ✅ PRÉ-CALCUL CORRIGÉ avec mots-clés
        religious_keywords = keyword_manager.get_religious_keywords()
        non_religious_keywords = keyword_manager.get_non_religious_keywords()
        
        post_data = []
        for caption in captions:
            if not caption or len(caption.strip()) < 1:
                post_data.append((0, 0, 0, 0))
                continue
            
            caption_lower = caption.lower()
            
            # Comptage patterns compilés
            rel_patterns = sum(1 for p in self.compiled_religious_patterns if p.search(caption))
            non_rel_patterns = sum(1 for p in self.compiled_non_religious_patterns if p.search(caption))
            
            # ✅ AJOUTER : Comptage mots-clés individuels
            rel_keywords = 0
            for keyword in religious_keywords:
                kw_lower = keyword.lower().replace('#', '')
                if len(kw_lower) > 0:
                    pattern = r'\b' + re.escape(kw_lower) + r'\b'
                    rel_keywords += len(re.findall(pattern, caption_lower))
            
            non_rel_keywords = 0
            for keyword in non_religious_keywords:
                kw_lower = keyword.lower().replace('#', '')
                if len(kw_lower) > 0:
                    pattern = r'\b' + re.escape(kw_lower) + r'\b'
                    non_rel_keywords += len(re.findall(pattern, caption_lower))
            
            # Total religieux combiné
            rel = rel_patterns + (rel_keywords * 1.0)  # Poids égal aux patterns
            non_rel = non_rel_patterns + (non_rel_keywords * 0.01)
            
            # Références bibliques
            bible = len(self.bible_ref_pattern.findall(caption))
            words = len(caption.split())
            
            post_data.append((rel, non_rel, bible, words))
        
        # ✅ VECTORISATION COMPLÈTE avec NumPy
        data_array = np.array(post_data, dtype=np.float32)
        if len(data_array) == 0:
            return 0.0
        
        rel_counts = data_array[:, 0]
        non_rel_counts = data_array[:, 1]
        bible_counts = data_array[:, 2]
        word_counts = data_array[:, 3]
        
        # Calcul vectorisé des scores (zero loop)
        net_scores = rel_counts - (non_rel_counts * 0.01)
        net_scores = np.maximum(net_scores, 0)  # Clip négatifs
        
        # Densité avec protection division par zéro
        densities = np.where(
            word_counts > 0,
            np.minimum(net_scores / word_counts, 0.1) * 9.0,
            0.0
        )
        
        # Bonus biblique
        bible_bonus = np.where(
            bible_counts > 0,
            np.minimum(bible_counts * 0.15, 0.3), 
            0.0
        )
        post_scores = densities + bible_bonus
        post_scores = np.minimum(post_scores, 1.0)

        # Bonus de cohérence (ligne 238-239)
        avg_score = np.mean(post_scores)
        religious_posts_ratio = np.sum(post_scores > 0.1) / len(post_scores)
        consistency_bonus = religious_posts_ratio * 0.9  # ✅ Comme dans l'original

        return float(min(avg_score + consistency_bonus, 1.0))
    
    def _calculate_hashtag_score(self, religious_count: int, total_count: int) -> float:
        """Calcule le score hashtags."""
        if total_count == 0:
            return 0.0
        
        ratio = self.safe_divide(religious_count, total_count)
        
        if religious_count >= 1:
            ratio = min(ratio * 9.0, 1.0)
        
        return ratio
    
    def _calculate_text_religiosity(self, text: str) -> float:
        """
        Calcule rapidement la religiosité d'un texte court (username, name).
        
        Args:
            text: Texte preprocessé
            
        Returns:
            Score de religiosité (0-1)
        """
        if not text or len(text.strip()) < 2:
            return 0.0
        
        text_lower = text.lower()
        text_words = set(text_lower.split())
        
        # Comptage mots-clés religieux
        religious_keywords = keyword_manager.get_religious_keywords()
        keyword_matches = 0
        
        for keyword in religious_keywords:
            kw_lower = keyword.lower().replace('#', '')
            if len(kw_lower) > 0:
                # Match complet pour mots simples
                if len(kw_lower.split()) == 1:
                    if kw_lower in text_words:
                        keyword_matches += 1
                else:
                    # Match substring pour expressions
                    if kw_lower in text_lower:
                        keyword_matches += 2  # Bonus pour expressions complètes
        
        # Comptage patterns religieux
        pattern_matches = sum(
            len(p.findall(text_lower)) for p in self.religious_patterns
        )
        
        # Score total
        total_religious = keyword_matches + (pattern_matches * 2.0)
        
        # Normalisation par longueur
        text_words_count = len(text_lower.split())
        if text_words_count == 0:
            return 0.0
        
        # Densité
        density_score = min(total_religious / text_words_count, 1.0)
        
        # Bonus si très dense
        if density_score > 0.5:
            density_score = min(density_score * 1.2, 1.0)
        
        return density_score
    
    def get_religiosity_breakdown(self, 
                                  user: UserEntityDTO, 
                                  posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """Décomposition détaillée du score (optimisée)."""
        # ✅ APRÈS
        posts = posts or []
        username_raw = user.id or ''
        name_raw = user.name or ''
        bio_raw = user.biography or ''

        # Preprocessing
        username_processed = self._preprocess_text_for_matching(username_raw)
        name_processed = self._preprocess_text_for_matching(name_raw)
        bio_processed = self._preprocess_text_for_matching(bio_raw)
        bio = f"{bio_processed} {name_processed} {username_processed}"
        
        combined_scores = self._analyze_combined_content_optimized(bio, posts)
        
        final_score = (
            self.weight_bio_keywords * combined_scores['bio'] +
            self.weight_content_analysis * combined_scores['content'] +
            self.weight_hashtags * combined_scores['hashtags']
        )
        
        # ✅ Optimisation: Utiliser set pour lookup O(1)
        all_text_words = set((bio + ' ' + ' '.join([p.caption or '' for p in posts[:10]])).lower().split())
        religious_keywords_list = keyword_manager.get_religious_keywords()
        detected_religious = [kw for kw in religious_keywords_list[:20] 
                            if kw.lower() in all_text_words]
        
        return {
            'final_score': final_score,
            'component_scores': {
                'bio_religiosity': {
                    'score': combined_scores['bio'],
                    'weight': self.weight_bio_keywords,
                    'contribution': self.weight_bio_keywords * combined_scores['bio'],
                    'description': 'Religiosité détectée dans la biographie'

                },
                'content_religiosity': {
                    'score': combined_scores['content'],
                    'weight': self.weight_content_analysis,
                    'contribution': self.weight_content_analysis * combined_scores['content'],
                    'posts_analyzed': min(len(posts), self.max_posts_analyze),
                    'description': 'Religiosité moyenne des posts'
                },
                'hashtag_religiosity': {
                    'score': combined_scores['hashtags'],
                    'weight': self.weight_hashtags,
                    'contribution': self.weight_hashtags * combined_scores['hashtags'],
                    'description': 'Utilisation de hashtags religieux'
                }
            },
            'detected_indicators': {
                'religious_keywords_sample': detected_religious[:10],
                'total_keywords_available': len(religious_keywords_list)
            },
            'religiosity_assessment': self._assess_religiosity_level(final_score),
            'user_info': {
                'username': user.id,  
                'display_name': user.name,  
                'bio_length': len(bio_raw),
                'total_posts': len(posts)
            }
        }
    
    def _assess_religiosity_level(self, score: float) -> Dict[str, str]:
        """Évalue le niveau de religiosité."""
        if score >= 0.8:
            return {'level': 'very_high', 'description': 'Contenu très religieux'}
        elif score >= 0.6:
            return {'level': 'high', 'description': 'Contenu religieux élevé'}
        elif score >= 0.4:
            return {'level': 'moderate', 'description': 'Contenu modérément religieux'}
        elif score >= 0.2:
            return {'level': 'low', 'description': 'Faible contenu religieux'}
        else:
            return {'level': 'minimal', 'description': 'Contenu non religieux'}