"""
Scorer de qualité du contenu Instagram basé sur l'analyse linguistique et structurelle.

Ce scorer évalue la qualité du contenu publié en analysant:
- Richesse et longueur des captions
- Qualité linguistique (grammaire, orthographe, vocabulaire)
- Originalité et diversité du contenu
- Cohérence thématique
- Structure et présentation
"""

import re
import string
from typing import Dict, Any, List, Optional, Set, Tuple
from collections import Counter, defaultdict
import logging
import numpy as np
from datetime import datetime, timedelta

from ..core.base_scorer import BaseScorer
from ..core.score_registry import register_scorer

# Imports conditionnels pour l'analyse linguistique
try:
    import spacy
    HAS_SPACY = True
except ImportError:
    HAS_SPACY = False
    logging.warning("spaCy non disponible, analyse linguistique limitée")

try:
    from textstat import flesch_reading_ease, automated_readability_index
    HAS_TEXTSTAT = True
except ImportError:
    HAS_TEXTSTAT = False
    logging.warning("textstat non disponible, analyse de lisibilité désactivée")

logger = logging.getLogger(__name__)


@register_scorer(category='content')
class QualityScorer(BaseScorer):
    """
    Scorer de qualité du contenu basé sur l'analyse linguistique et structurelle.
    
    Évalue cinq dimensions principales:
    1. Richesse linguistique (vocabulaire, longueur, complexité)
    2. Qualité rédactionnelle (grammaire, orthographe, ponctuation)
    3. Originalité et créativité du contenu
    4. Cohérence et structure thématique
    5. Engagement et valeur ajoutée
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
    
    REQUIRED_FIELDS = ['bio', 'recent_posts']
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer de qualité.
        
        Args:
            config: Configuration contenant poids et paramètres d'analyse
        """
        super().__init__(config)
        
        # Poids des composants
        self.weight_linguistic_richness = self.weights.get('linguistic_richness', 0.3)
        self.weight_writing_quality = self.weights.get('writing_quality', 0.25)
        self.weight_originality = self.weights.get('originality', 0.2)
        self.weight_thematic_coherence = self.weights.get('thematic_coherence', 0.15)
        self.weight_engagement_value = self.weights.get('engagement_value', 0.1)
        
        # Paramètres d'analyse
        self.params = config.get('parameters', {})
        self.max_posts_analyze = self.params.get('max_posts_analyze', 100)
        self.min_caption_length = self.params.get('min_caption_length', 20)
        self.spam_threshold = self.params.get('spam_threshold', 0.8)
        self.language_model = self.params.get('language_model', 'language_model')
        
        # Initialisation du modèle linguistique
        self.nlp = None
        if HAS_SPACY:
            self._initialize_language_model()
        
        # Dictionnaires et patterns pour l'analyse
        self._initialize_quality_patterns()
        
        # Cache pour l'analyse de contenu
        self._content_cache = {}
        
        logger.debug(f"QualityScorer initialisé avec modèle: {self.language_model}")
    
    def _initialize_language_model(self):
        """Initialise le modèle linguistique spaCy."""
        try:
            self.nlp = spacy.load(self.language_model)
            logger.info(f"Modèle spaCy chargé: {self.language_model}")
        except OSError:
            # Fallback vers modèle anglais si français non disponible
            try:
                self.nlp = spacy.load('en_core_web_sm')
                logger.warning("Modèle français non trouvé, utilisation du modèle anglais")
            except OSError:
                logger.warning("Aucun modèle spaCy disponible, analyse linguistique limitée")
                self.nlp = None
    
    def _initialize_quality_patterns(self):
        """Initialise les patterns et dictionnaires pour l'analyse de qualité."""
        
        # Patterns de faible qualité
        self.low_quality_patterns = [
            re.compile(r'(.)\1{3,}', re.IGNORECASE),  # Répétitions excessives
            re.compile(r'[!?]{3,}'),  # Ponctuation excessive
            re.compile(r'\b(lol|mdr|ptdr|xd)\b', re.IGNORECASE),  # Expressions familières excessives
            re.compile(r'[A-Z]{10,}'),  # CAPS LOCK excessif
            re.compile(r'(.{1,10})\1{2,}')  # Répétitions de phrases courtes
        ]
        
        # Mots de liaison et connecteurs (indicateurs de structure)
        self.connectors = {
            'french': {
                'addition': {'aussi', 'également', 'de plus', 'en outre', 'par ailleurs'},
                'contrast': {'mais', 'cependant', 'néanmoins', 'pourtant', 'toutefois'},
                'cause': {'car', 'parce que', 'puisque', 'étant donné', 'vu que'},
                'consequence': {'donc', 'ainsi', 'par conséquent', 'c\'est pourquoi'},
                'time': {'d\'abord', 'ensuite', 'puis', 'enfin', 'finalement'}
            },
            'english': {
                'addition': {'also', 'furthermore', 'moreover', 'additionally', 'besides'},
                'contrast': {'but', 'however', 'nevertheless', 'nonetheless', 'yet'},
                'cause': {'because', 'since', 'as', 'due to', 'owing to'},
                'consequence': {'therefore', 'thus', 'consequently', 'hence', 'so'},
                'time': {'first', 'then', 'next', 'finally', 'eventually'}
            }
        }
        
        # Mots de vocabulaire sophistiqué (indicateurs de richesse)
        self.sophisticated_vocabulary = {
            'french': {
                'magnifique', 'extraordinaire', 'remarquable', 'exceptionnel', 'somptueux',
                'authentique', 'incroyable', 'fascinant', 'éblouissant', 'merveilleux',
                'perspective', 'réflexion', 'contemplation', 'inspiration', 'créativité',
                'harmonie', 'élégance', 'raffinement', 'sophistication', 'subtilité'
            },
            'english': {
                'magnificent', 'extraordinary', 'remarkable', 'exceptional', 'sumptuous',
                'authentic', 'incredible', 'fascinating', 'dazzling', 'marvelous',
                'perspective', 'reflection', 'contemplation', 'inspiration', 'creativity',
                'harmony', 'elegance', 'refinement', 'sophistication', 'subtlety'
            }
        }
        
        # Patterns de spam/contenu de faible valeur
        self.spam_patterns = [
            re.compile(r'(follow\s+me|follow\s+back|f4f|followforfollow)', re.IGNORECASE),
            re.compile(r'(like\s+for\s+like|l4l|likeforlike)', re.IGNORECASE),
            re.compile(r'(dm\s+me|send\s+message)', re.IGNORECASE),
            re.compile(r'(check\s+bio|link\s+in\s+bio)', re.IGNORECASE),
            re.compile(r'(giveaway|concours|gratuit|free)', re.IGNORECASE)
        ]
    
    def calculate(self, user_data: Dict[str, Any],user_posts:List[Dict[str,Any]]) -> float:
        """
        Calcule le score de qualité du contenu pour un utilisateur.
        
        Args:
            user_data: Données utilisateur contenant bio et recent_posts
            
        Returns:
            Score de qualité entre 0 et 1
        """
        # Extraction des données textuelles
        bio = self._safe_get(user_data, 'bio', '')
        recent_posts = user_posts if user_posts else []
        
        if not recent_posts:
            logger.warning("Aucun post récent pour l'analyse de qualité")
            return 0.0
        
        # Calcul des scores composants
        linguistic_score = self._analyze_linguistic_richness(bio, recent_posts)
        writing_score = self._analyze_writing_quality(bio, recent_posts)
        originality_score = self._analyze_originality(recent_posts)
        coherence_score = self._analyze_thematic_coherence(bio, recent_posts)
        engagement_score = self._analyze_engagement_value(bio, recent_posts)
        
        # Score composite pondéré
        quality_score = (
            self.weight_linguistic_richness * linguistic_score +
            self.weight_writing_quality * writing_score +
            self.weight_originality * originality_score +
            self.weight_thematic_coherence * coherence_score +
            self.weight_engagement_value * engagement_score
        )
        
        logger.debug(
            f"Qualité calculée: linguistic={linguistic_score:.3f}, writing={writing_score:.3f}, "
            f"originality={originality_score:.3f}, coherence={coherence_score:.3f}, "
            f"engagement={engagement_score:.3f} -> {quality_score:.3f}"
        )
        
        return quality_score
    
    def _analyze_linguistic_richness(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """
        Analyse la richesse linguistique du contenu.
        
        Args:
            bio: Biographie
            posts: Posts récents
            
        Returns:
            Score de richesse linguistique
        """
        all_texts = []
        if bio:
            all_texts.append(bio)
        
        # Extraction du texte des posts
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if caption and len(caption.strip()) >= self.min_caption_length:
                all_texts.append(caption)
        
        if not all_texts:
            return 0.0
        
        combined_text = ' '.join(all_texts)
        
        # Métriques de richesse linguistique
        scores = []
        
        # 1. Diversité du vocabulaire
        vocab_diversity = self._calculate_vocabulary_diversity(combined_text)
        scores.append(vocab_diversity)
        
        # 2. Longueur moyenne des phrases
        avg_sentence_length = self._calculate_avg_sentence_length(combined_text)
        scores.append(min(avg_sentence_length / 20.0, 1.0))  # Normalisation
        
        # 3. Complexité lexicale
        lexical_complexity = self._calculate_lexical_complexity(combined_text)
        scores.append(lexical_complexity)
        
        # 4. Utilisation de vocabulaire sophistiqué
        sophisticated_ratio = self._calculate_sophisticated_vocabulary_ratio(combined_text)
        scores.append(sophisticated_ratio)
        
        # 5. Lisibilité (si textstat disponible)
        if HAS_TEXTSTAT and len(combined_text) > 100:
            readability_score = self._calculate_readability_score(combined_text)
            scores.append(readability_score)
        
        return np.mean(scores) if scores else 0.0
    
    def _analyze_writing_quality(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """Analyse la qualité rédactionnelle du contenu."""
        all_texts = []
        if bio:
            all_texts.append(bio)
        
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if caption:
                all_texts.append(caption)
        
        if not all_texts:
            return 0.0
        
        scores = []
        
        for text in all_texts:
            if len(text.strip()) < 10:
                continue
            
            text_scores = []
            
            # 1. Correction orthographique et grammaticale
            grammar_score = self._analyze_grammar_quality(text)
            text_scores.append(grammar_score)
            
            # 2. Ponctuation appropriée
            punctuation_score = self._analyze_punctuation_quality(text)
            text_scores.append(punctuation_score)
            
            # 3. Structure des phrases
            sentence_structure_score = self._analyze_sentence_structure(text)
            text_scores.append(sentence_structure_score)
            
            # 4. Absence de patterns de faible qualité
            quality_patterns_score = self._analyze_quality_patterns(text)
            text_scores.append(quality_patterns_score)
            
            if text_scores:
                scores.append(np.mean(text_scores))
        
        return np.mean(scores) if scores else 0.0
    
    def _analyze_originality(self, posts: List[Dict[str, Any]]) -> float:
        """Analyse l'originalité et la diversité du contenu."""
        if not posts:
            return 0.0
        
        captions = []
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if caption and len(caption.strip()) >= self.min_caption_length:
                captions.append(caption.lower().strip())
        
        if len(captions) < 2:
            return 0.5  # Score neutre si pas assez de données
        
        # 1. Diversité lexicale entre posts
        lexical_diversity = self._calculate_inter_post_diversity(captions)
        
        # 2. Détection de contenu dupliqué
        duplication_penalty = self._calculate_duplication_penalty(captions)
        
        # 3. Créativité dans l'expression
        creativity_score = self._analyze_creative_expression(captions)
        
        # 4. Variété des thèmes abordés
        thematic_variety = self._analyze_thematic_variety(captions)
        
        originality_score = np.mean([
            lexical_diversity,
            1.0 - duplication_penalty,
            creativity_score,
            thematic_variety
        ])
        
        return originality_score
    
    def _analyze_thematic_coherence(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """Analyse la cohérence thématique du contenu."""
        if not posts:
            return 0.0
        
        # Extraction des thèmes de la bio
        bio_themes = self._extract_themes(bio) if bio else set()
        
        # Extraction des thèmes des posts
        post_themes = []
        captions = []
        
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if caption:
                captions.append(caption)
                themes = self._extract_themes(caption)
                post_themes.append(themes)
        
        if not post_themes:
            return 0.0
        
        # 1. Cohérence avec la bio
        bio_coherence = 0.0
        if bio_themes:
            bio_coherence = np.mean([
                len(themes.intersection(bio_themes)) / max(len(themes), 1)
                for themes in post_themes if themes
            ])
        
        # 2. Cohérence entre posts
        inter_post_coherence = self._calculate_inter_post_coherence(post_themes)
        
        # 3. Évolution thématique (pas de dispersion excessive)
        thematic_evolution = self._analyze_thematic_evolution(post_themes)
        
        # 4. Structure narrative/logique
        narrative_structure = self._analyze_narrative_structure(captions)
        
        coherence_scores = [inter_post_coherence, thematic_evolution, narrative_structure]
        if bio_themes:
            coherence_scores.append(bio_coherence)
        
        return np.mean(coherence_scores)
    
    def _analyze_engagement_value(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """Analyse la valeur d'engagement du contenu."""
        scores = []
        
        # Analyse de la bio
        if bio:
            bio_engagement = self._calculate_text_engagement_value(bio)
            scores.append(bio_engagement)
        
        # Analyse des posts
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if caption and len(caption.strip()) >= self.min_caption_length:
                
                engagement_score = self._calculate_text_engagement_value(caption)
                
                # Bonus si le post a des métriques d'engagement réelles
                if 'likes_count' in post or 'comments_count' in post:
                    likes = self._safe_get(post, 'likes_count', 0)
                    comments = self._safe_get(post, 'comments_count', 0)
                    
                    # Normalisation basique (à adapter selon le profil)
                    engagement_bonus = min((likes + comments * 5) / 1000, 0.3)
                    engagement_score += engagement_bonus
                
                scores.append(min(engagement_score, 1.0))
        
        return np.mean(scores) if scores else 0.0
    
    def _extract_post_caption(self, post: Dict[str, Any]) -> str:
        """Extrait le texte d'un post."""
        caption_fields = ['caption', 'text', 'description']
        
        for field in caption_fields:
            if field in post:
                caption_data = post[field]
                if isinstance(caption_data, dict):
                    return caption_data.get('text', '')
                elif isinstance(caption_data, str):
                    return caption_data
        return ''
    
    def _calculate_vocabulary_diversity(self, text: str) -> float:
        """Calcule la diversité du vocabulaire (ratio type/token)."""
        if not text:
            return 0.0
        
        # Nettoyage et tokenisation basique
        words = re.findall(r'\b[a-zA-ZÀ-ÿ]{3,}\b', text.lower())
        
        if len(words) < 10:
            return 0.0
        
        unique_words = set(words)
        diversity_ratio = len(unique_words) / len(words)
        
        # Normalisation (TTR typique entre 0.3-0.8)
        return min(diversity_ratio / 0.6, 1.0)
    
    def _calculate_avg_sentence_length(self, text: str) -> float:
        """Calcule la longueur moyenne des phrases."""
        sentences = re.split(r'[.!?]+', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if not sentences:
            return 0.0
        
        word_counts = []
        for sentence in sentences:
            words = len(sentence.split())
            if words > 0:
                word_counts.append(words)
        
        return np.mean(word_counts) if word_counts else 0.0
    
    def _calculate_lexical_complexity(self, text: str) -> float:
        """Calcule la complexité lexicale basée sur la longueur des mots."""
        words = re.findall(r'\b[a-zA-ZÀ-ÿ]+\b', text.lower())
        
        if not words:
            return 0.0
        
        avg_word_length = np.mean([len(word) for word in words])
        long_words_ratio = len([w for w in words if len(w) > 6]) / len(words)
        
        # Combinaison des métriques
        complexity = (avg_word_length / 10.0) * 0.6 + long_words_ratio * 0.4
        return min(complexity, 1.0)
    
    def _calculate_sophisticated_vocabulary_ratio(self, text: str) -> float:
        """Calcule le ratio de vocabulaire sophistiqué."""
        text_lower = text.lower()
        sophisticated_count = 0
        
        # Recherche dans les dictionnaires de vocabulaire sophistiqué
        for lang, vocab_set in self.sophisticated_vocabulary.items():
            for word in vocab_set:
                sophisticated_count += len(re.findall(r'\b' + re.escape(word) + r'\b', text_lower))
        
        words = re.findall(r'\b[a-zA-ZÀ-ÿ]{3,}\b', text_lower)
        total_words = len(words)
        
        if total_words == 0:
            return 0.0
        
        return min(sophisticated_count / total_words, 1.0)
    
    def _calculate_readability_score(self, text: str) -> float:
        """Calcule un score de lisibilité composite."""
        if not HAS_TEXTSTAT or len(text) < 100:
            return 0.5  # Score neutre
        
        try:
            # Flesch Reading Ease (0-100, plus haut = plus lisible)
            flesch = flesch_reading_ease(text)
            flesch_normalized = flesch / 100.0
            
            # Automated Readability Index (niveau scolaire, 1-14+)
            ari = automated_readability_index(text)
            ari_normalized = 1.0 - min(ari / 20.0, 1.0)  # Inversé car plus bas = mieux
            
            # Combinaison des métriques
            readability = (flesch_normalized * 0.6 + ari_normalized * 0.4)
            return max(0.0, min(1.0, readability))
            
        except Exception as e:
            logger.debug(f"Erreur calcul lisibilité: {str(e)}")
            return 0.5
    
    def _analyze_grammar_quality(self, text: str) -> float:
        """Analyse approximative de la qualité grammaticale."""
        if not self.nlp:
            # Analyse basique sans spaCy
            return self._basic_grammar_analysis(text)
        
        try:
            doc = self.nlp(text[:1000])  # Limite pour performance
            
            # Métriques grammaticales
            total_tokens = len([token for token in doc if not token.is_space])
            if total_tokens == 0:
                return 0.0
            
            # Ratio de mots reconnus vs non reconnus
            recognized_ratio = len([token for token in doc if not token.is_oov]) / total_tokens
            
            # Analyse de la structure syntaxique
            has_verbs = any(token.pos_ == 'VERB' for token in doc)
            has_subjects = any(token.dep_ in ['nsubj', 'nsubjpass'] for token in doc)
            
            structure_score = 0.5
            if has_verbs and has_subjects:
                structure_score = 1.0
            elif has_verbs or has_subjects:
                structure_score = 0.7
            
            return (recognized_ratio * 0.7 + structure_score * 0.3)
            
        except Exception as e:
            logger.debug(f"Erreur analyse grammaticale spaCy: {str(e)}")
            return self._basic_grammar_analysis(text)
    
    def _basic_grammar_analysis(self, text: str) -> float:
        """Analyse grammaticale basique sans NLP avancé."""
        score = 1.0
        
        # Pénalités pour erreurs communes
        
        # 1. Répétitions excessives de mots
        words = text.lower().split()
        if len(words) > 5:
            word_freq = Counter(words)
            max_freq = max(word_freq.values())
            if max_freq > len(words) * 0.3:  # Plus de 30% de répétitions
                score -= 0.3
        
        # 2. Absence de ponctuation dans texte long
        if len(text) > 50 and not re.search(r'[.!?,:;]', text):
            score -= 0.4
        
        # 3. Majuscules excessives
        if len(re.findall(r'[A-Z]', text)) > len(text) * 0.3:
            score -= 0.2
        
        # 4. Erreurs de base détectables
        if 'a sa place' in text.lower() and 'à sa place' not in text.lower():
            score -= 0.1
        
        return max(0.0, score)
    
    def _analyze_punctuation_quality(self, text: str) -> float:
        """Analyse la qualité de la ponctuation."""
        if len(text) < 20:
            return 0.5  # Score neutre pour textes courts
        
        score = 1.0
        
        # 1. Ponctuation excessive
        excessive_punct = len(re.findall(r'[!?]{3,}', text))
        if excessive_punct > 0:
            score -= min(excessive_punct * 0.2, 0.5)
        
        # 2. Absence de ponctuation dans texte long
        if len(text) > 100:
            punct_count = len(re.findall(r'[.!?]', text))
            if punct_count == 0:
                score -= 0.4
        
        # 3. Espacement autour de la ponctuation
        bad_spacing = len(re.findall(r'\w[.!?][a-zA-Z]', text))  # Pas d'espace après
        score -= min(bad_spacing * 0.1, 0.3)
        
        # 4. Virgules appropriées (approximatif)
        sentences = re.split(r'[.!?]+', text)
        for sentence in sentences:
            if len(sentence.split()) > 15 and ',' not in sentence:
                score -= 0.1  # Phrase longue sans virgule
        
        return max(0.0, score)
    
    def _analyze_sentence_structure(self, text: str) -> float:
        """Analyse la structure des phrases."""
        sentences = re.split(r'[.!?]+', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if not sentences:
            return 0.0
        
        scores = []
        
        for sentence in sentences:
            words = sentence.split()
            if len(words) == 0:
                continue
            
            sentence_score = 0.5
            
            # 1. Longueur appropriée (ni trop courte ni trop longue)
            if 5 <= len(words) <= 25:
                sentence_score += 0.3
            elif len(words) > 30:
                sentence_score -= 0.2
            
            # 2. Variété des types de mots (approximatif)
            has_articles = any(word.lower() in ['le', 'la', 'les', 'un', 'une', 'des', 'the', 'a', 'an'] for word in words)
            has_connectors = any(word.lower() in ['et', 'ou', 'mais', 'car', 'and', 'or', 'but', 'because'] for word in words)
            
            if has_articles:
                sentence_score += 0.1
            if has_connectors:
                sentence_score += 0.1
            
            scores.append(min(1.0, sentence_score))
        
        return np.mean(scores)
    
    def _analyze_quality_patterns(self, text: str) -> float:
        """Analyse les patterns indicateurs de qualité/spam."""
        score = 1.0
        
        # Détection de patterns de faible qualité
        for pattern in self.low_quality_patterns:
            matches = len(pattern.findall(text))
            if matches > 0:
                score -= min(matches * 0.2, 0.4)
        
        # Détection de patterns de spam
        spam_score = 0
        for pattern in self.spam_patterns:
            if pattern.search(text):
                spam_score += 0.2
        
        score -= min(spam_score, 0.6)
        
        # Bonus pour utilisation de connecteurs logiques
        connector_bonus = 0
        for lang, connectors_by_type in self.connectors.items():
            for conn_type, connector_set in connectors_by_type.items():
                for connector in connector_set:
                    if connector in text.lower():
                        connector_bonus += 0.05
        
        score += min(connector_bonus, 0.3)
        
        return max(0.0, min(1.0, score))
    
    def _calculate_inter_post_diversity(self, captions: List[str]) -> float:
        """Calcule la diversité lexicale entre posts."""
        if len(captions) < 2:
            return 0.5
        
        # Vectorisation basique des captions
        all_words = set()
        caption_words = []
        
        for caption in captions:
            words = set(re.findall(r'\b[a-zA-ZÀ-ÿ]{3,}\b', caption.lower()))
            caption_words.append(words)
            all_words.update(words)
        
        if not all_words:
            return 0.0
        
        # Calcul de diversité (Jaccard moyen entre paires)
        similarities = []
        for i in range(len(caption_words)):
            for j in range(i + 1, len(caption_words)):
                intersection = len(caption_words[i].intersection(caption_words[j]))
                union = len(caption_words[i].union(caption_words[j]))
                
                if union > 0:
                    jaccard = intersection / union
                    similarities.append(jaccard)
        
        # Diversité = 1 - similarité moyenne
        avg_similarity = np.mean(similarities) if similarities else 0
        return 1.0 - avg_similarity
    
    def _calculate_duplication_penalty(self, captions: List[str]) -> float:
        """Calcule la pénalité pour contenu dupliqué."""
        if len(captions) < 2:
            return 0.0
        
        # Normalisation des captions pour comparaison
        normalized_captions = []
        for caption in captions:
            # Suppression hashtags, mentions, ponctuation
            normalized = re.sub(r'#\w+|@\w+|[^\w\s]', '', caption)
            normalized = re.sub(r'\s+', ' ', normalized).strip().lower()
            normalized_captions.append(normalized)
        
        # Détection de duplicatas exacts
        caption_counts = Counter(normalized_captions)
        duplicates = sum(count - 1 for count in caption_counts.values() if count > 1)
        
        # Détection de quasi-duplicatas (similarité > 80%)
        quasi_duplicates = 0
        for i in range(len(normalized_captions)):
            for j in range(i + 1, len(normalized_captions)):
                similarity = self._calculate_text_similarity(
                    normalized_captions[i], normalized_captions[j]
                )
                if similarity > 0.8:
                    quasi_duplicates += 1
        
        total_penalty = (duplicates + quasi_duplicates) / len(captions)
        return min(total_penalty, 1.0)
    
    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """Calcule la similarité entre deux textes."""
        words1 = set(text1.split())
        words2 = set(text2.split())
        
        if not words1 and not words2:
            return 1.0
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def _analyze_creative_expression(self, captions: List[str]) -> float:
        """Analyse la créativité dans l'expression."""
        creativity_indicators = []
        
        for caption in captions:
            caption_creativity = 0.0
            
            # 1. Utilisation de métaphores/comparaisons
            metaphor_patterns = [
                r'\bcomme\s+un\b', r'\btel\s+un\b', r'\bsemblable\s+à\b',
                r'\blike\s+a\b', r'\bas\s+if\b', r'\bsimilar\s+to\b'
            ]
            
            for pattern in metaphor_patterns:
                if re.search(pattern, caption, re.IGNORECASE):
                    caption_creativity += 0.2
            
            # 2. Questions rhétoriques
            questions = len(re.findall(r'\?', caption))
            caption_creativity += min(questions * 0.1, 0.3)
            
            # 3. Expressions originales/créatives
            creative_expressions = [
                r'\b(wow|amazing|incredible|magnifique|incroyable)\b',
                r'\b(aventure|journey|voyage|discovery|découverte)\b',
                r'\b(magic|magique|dream|rêve|inspiration)\b'
            ]
            
            for pattern in creative_expressions:
                if re.search(pattern, caption, re.IGNORECASE):
                    caption_creativity += 0.15
            
            # 4. Variation dans la structure des phrases
            sentences = re.split(r'[.!?]+', caption)
            if len(sentences) > 1:
                sentence_lengths = [len(s.split()) for s in sentences if s.strip()]
                if sentence_lengths:
                    length_variance = np.std(sentence_lengths)
                    caption_creativity += min(length_variance / 10, 0.2)
            
            creativity_indicators.append(min(caption_creativity, 1.0))
        
        return np.mean(creativity_indicators) if creativity_indicators else 0.0
    
    def _analyze_thematic_variety(self, captions: List[str]) -> float:
        """Analyse la variété thématique du contenu."""
        # Catégories thématiques basiques
        theme_patterns = {
            'lifestyle': r'\b(life|vie|lifestyle|quotidien|daily)\b',
            'travel': r'\b(voyage|travel|trip|adventure|aventure|destination)\b',
            'food': r'\b(food|nourriture|restaurant|cuisine|cook|manger)\b',
            'fashion': r'\b(fashion|mode|style|outfit|look|clothes|vêtements)\b',
            'nature': r'\b(nature|naturel|paysage|landscape|outdoor|extérieur)\b',
            'art': r'\b(art|artistique|creative|créatif|design|beautiful|beau)\b',
            'emotion': r'\b(love|amour|happy|heureux|joy|joie|feeling|sentiment)\b',
            'work': r'\b(work|travail|business|projet|project|professional)\b'
        }
        
        caption_themes = []
        for caption in captions:
            caption_lower = caption.lower()
            detected_themes = set()
            
            for theme, pattern in theme_patterns.items():
                if re.search(pattern, caption_lower, re.IGNORECASE):
                    detected_themes.add(theme)
            
            caption_themes.append(detected_themes)
        
        # Calcul de la diversité thématique
        all_themes = set()
        for themes in caption_themes:
            all_themes.update(themes)
        
        if not all_themes:
            return 0.0
        
        # Nombre de thèmes uniques / nombre maximum possible
        theme_diversity = len(all_themes) / len(theme_patterns)
        
        # Bonus si distribution équilibrée
        if len(caption_themes) > 1:
            theme_distribution = []
            for theme in all_themes:
                count = sum(1 for themes in caption_themes if theme in themes)
                theme_distribution.append(count)
            
            if theme_distribution:
                distribution_variance = np.var(theme_distribution)
                balance_bonus = max(0, 1.0 - distribution_variance / len(captions))
                theme_diversity = (theme_diversity * 0.7 + balance_bonus * 0.3)
        
        return min(theme_diversity, 1.0)
    
    def _extract_themes(self, text: str) -> Set[str]:
        """Extrait les thèmes principaux d'un texte."""
        if not text:
            return set()
        
        theme_keywords = {
            'lifestyle': {'vie', 'lifestyle', 'quotidien', 'daily', 'routine'},
            'travel': {'voyage', 'travel', 'trip', 'aventure', 'destination'},
            'food': {'nourriture', 'restaurant', 'cuisine', 'food', 'manger'},
            'fashion': {'mode', 'fashion', 'style', 'outfit', 'look'},
            'nature': {'nature', 'paysage', 'outdoor', 'naturel'},
            'art': {'art', 'créatif', 'design', 'beautiful', 'artistique'},
            'emotion': {'amour', 'heureux', 'joie', 'sentiment', 'love', 'happy'},
            'work': {'travail', 'business', 'projet', 'work', 'professional'},
            'sport': {'sport', 'fitness', 'gym', 'exercise', 'training'},
            'family': {'famille', 'family', 'enfant', 'child', 'parents'}
        }
        
        text_lower = text.lower()
        detected_themes = set()
        
        for theme, keywords in theme_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    detected_themes.add(theme)
                    break
        
        return detected_themes
    
    def _calculate_inter_post_coherence(self, post_themes: List[Set[str]]) -> float:
        """Calcule la cohérence thématique entre posts."""
        if len(post_themes) < 2:
            return 0.5
        
        # Calcul de cohérence par paires
        coherence_scores = []
        for i in range(len(post_themes) - 1):
            current_themes = post_themes[i]
            next_themes = post_themes[i + 1]
            
            if not current_themes and not next_themes:
                coherence_scores.append(0.5)  # Neutre si aucun thème
            elif not current_themes or not next_themes:
                coherence_scores.append(0.0)  # Pas de cohérence
            else:
                # Jaccard similarity entre thèmes
                intersection = len(current_themes.intersection(next_themes))
                union = len(current_themes.union(next_themes))
                coherence = intersection / union if union > 0 else 0
                coherence_scores.append(coherence)
        
        return np.mean(coherence_scores) if coherence_scores else 0.0
    
    def _analyze_thematic_evolution(self, post_themes: List[Set[str]]) -> float:
        """Analyse l'évolution thématique (éviter la dispersion excessive)."""
        if len(post_themes) < 3:
            return 0.5
        
        # Calcul de la stabilité thématique sur une fenêtre glissante
        stability_scores = []
        window_size = min(5, len(post_themes))
        
        for i in range(len(post_themes) - window_size + 1):
            window_themes = post_themes[i:i + window_size]
            
            # Union de tous les thèmes dans la fenêtre
            all_window_themes = set()
            for themes in window_themes:
                all_window_themes.update(themes)
            
            if not all_window_themes:
                stability_scores.append(0.5)
                continue
            
            # Consistance: combien de posts partagent les thèmes principaux
            theme_consistency = []
            for theme in all_window_themes:
                appearances = sum(1 for themes in window_themes if theme in themes)
                consistency = appearances / len(window_themes)
                theme_consistency.append(consistency)
            
            window_stability = np.mean(theme_consistency)
            stability_scores.append(window_stability)
        
        return np.mean(stability_scores) if stability_scores else 0.0
    
    def _analyze_narrative_structure(self, captions: List[str]) -> float:
        """Analyse la structure narrative du contenu."""
        if not captions:
            return 0.0
        
        structure_score = 0.0
        
        # 1. Utilisation de connecteurs temporels/logiques
        narrative_connectors = [
            r'\b(d\'abord|first|premièrement)\b',  # Début
            r'\b(ensuite|puis|then|next)\b',       # Continuation
            r'\b(enfin|finalement|finally)\b',     # Conclusion
            r'\b(aujourd\'hui|today|hier|yesterday)\b',  # Temporels
            r'\b(maintenant|now|actuellement)\b'   # Présent
        ]
        
        connector_usage = 0
        for caption in captions:
            for pattern in narrative_connectors:
                if re.search(pattern, caption, re.IGNORECASE):
                    connector_usage += 1
                    break  # Un seul point par caption
        
        structure_score += min(connector_usage / len(captions), 0.4)
        
        # 2. Évolution du sentiment/ton
        sentiment_evolution = self._analyze_sentiment_evolution(captions)
        structure_score += sentiment_evolution * 0.3
        
        # 3. Références croisées entre posts
        cross_references = self._detect_cross_references(captions)
        structure_score += cross_references * 0.3
        
        return min(structure_score, 1.0)
    
    def _analyze_sentiment_evolution(self, captions: List[str]) -> float:
        """Analyse l'évolution du sentiment dans les captions."""
        # Analyse basique du sentiment basée sur des mots-clés
        positive_words = {
            'french': {'bon', 'bien', 'super', 'génial', 'parfait', 'magnifique', 'heureux', 'joie'},
            'english': {'good', 'great', 'awesome', 'perfect', 'amazing', 'happy', 'joy', 'wonderful'}
        }
        
        negative_words = {
            'french': {'mauvais', 'mal', 'triste', 'difficile', 'problème', 'erreur'},
            'english': {'bad', 'wrong', 'sad', 'difficult', 'problem', 'error', 'terrible'}
        }
        
        sentiments = []
        for caption in captions:
            caption_lower = caption.lower()
            pos_count = 0
            neg_count = 0
            
            for lang, pos_words in positive_words.items():
                for word in pos_words:
                    pos_count += len(re.findall(r'\b' + re.escape(word) + r'\b', caption_lower))
            
            for lang, neg_words in negative_words.items():
                for word in neg_words:
                    neg_count += len(re.findall(r'\b' + re.escape(word) + r'\b', caption_lower))
            
            # Score de sentiment normalisé
            total_sentiment_words = pos_count + neg_count
            if total_sentiment_words > 0:
                sentiment = (pos_count - neg_count) / total_sentiment_words
            else:
                sentiment = 0.0  # Neutre
            
            sentiments.append(sentiment)
        
        if len(sentiments) < 2:
            return 0.5
        
        # Analyse de l'évolution (variance modérée = bon)
        sentiment_variance = np.var(sentiments)
        # Variance optimale autour de 0.3 (ni trop monotone ni trop chaotique)
        optimal_variance = 0.3
        variance_score = 1.0 - min(abs(sentiment_variance - optimal_variance) / optimal_variance, 1.0)
        
        return variance_score
    
    def _detect_cross_references(self, captions: List[str]) -> float:
        """Détecte les références croisées entre posts."""
        if len(captions) < 2:
            return 0.0
        
        # Patterns de références
        reference_patterns = [
            r'\b(comme\s+je\s+disais|as\s+i\s+said)\b',
            r'\b(dans\s+mon\s+dernier\s+post|in\s+my\s+last\s+post)\b',
            r'\b(suite\s+de|continuation\s+of|following\s+up)\b',
            r'\b(pour\s+continuer|to\s+continue)\b'
        ]
        
        reference_count = 0
        for caption in captions:
            for pattern in reference_patterns:
                if re.search(pattern, caption, re.IGNORECASE):
                    reference_count += 1
                    break
        
        return min(reference_count / len(captions), 1.0)
    
    def _calculate_text_engagement_value(self, text: str) -> float:
        """Calcule la valeur d'engagement potentiel d'un texte."""
        if not text or len(text.strip()) < 10:
            return 0.0
        
        engagement_score = 0.0
        
        # 1. Questions (incitent à l'interaction)
        question_count = len(re.findall(r'\?', text))
        engagement_score += min(question_count * 0.15, 0.3)
        
        # 2. Appels à l'action
        cta_patterns = [
            r'\b(dites\s+moi|tell\s+me|what\s+do\s+you\s+think)\b',
            r'\b(votre\s+avis|your\s+opinion|commentez|comment)\b',
            r'\b(partagez|share|likez|like\s+si)\b'
        ]
        
        for pattern in cta_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                engagement_score += 0.1
        
        # 3. Émotions fortes (génèrent des réactions)
        emotion_words = [
            r'\b(incroyable|incredible|amazing|wow)\b',
            r'\b(choqué|shocked|surprised|surpris)\b',
            r'\b(adorable|cute|mignon|beautiful|magnifique)\b'
        ]
        
        for pattern in emotion_words:
            if re.search(pattern, text, re.IGNORECASE):
                engagement_score += 0.1
        
        # 4. Contenu personnel/authentique
        personal_indicators = [
            r'\b(je\s+pense|i\s+think|mon\s+avis|my\s+opinion)\b',
            r'\b(personnellement|personally|pour\s+moi|for\s+me)\b',
            r'\b(j\'ai\s+vécu|i\s+experienced|ma\s+vie|my\s+life)\b'
        ]
        
        for pattern in personal_indicators:
            if re.search(pattern, text, re.IGNORECASE):
                engagement_score += 0.1
        
        # 5. Pénalité pour contenu promotionnel/spam
        promo_penalty = 0
        for pattern in self.spam_patterns:
            if pattern.search(text):
                promo_penalty += 0.2
        
        engagement_score -= min(promo_penalty, 0.4)
        
        return max(0.0, min(engagement_score, 1.0))
    
    def get_required_fields(self) -> List[str]:
        """Retourne les champs requis pour ce scorer."""
        return self.REQUIRED_FIELDS
    
    def get_quality_breakdown(self, user_data: Dict[str, Any], user_posts:List[Dict[str,Any]]) -> Dict[str, Any]:
        """
        Fournit une analyse détaillée du score de qualité.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Analyse détaillée de la qualité du contenu
        """
        if not self._validate_input_data(user_data):
            return {'error': 'Données insuffisantes pour analyse qualité'}
        
        bio = self._safe_get(user_data, 'bio', '')
        recent_posts = user_posts if user_posts else []
        
        # Calcul des scores composants
        linguistic_score = self._analyze_linguistic_richness(bio, recent_posts)
        writing_score = self._analyze_writing_quality(bio, recent_posts)
        originality_score = self._analyze_originality(recent_posts)
        coherence_score = self._analyze_thematic_coherence(bio, recent_posts)
        engagement_score = self._analyze_engagement_value(bio, recent_posts)
        
        final_score = (
            self.weight_linguistic_richness * linguistic_score +
            self.weight_writing_quality * writing_score +
            self.weight_originality * originality_score +
            self.weight_thematic_coherence * coherence_score +
            self.weight_engagement_value * engagement_score
        )
        
        # Analyse du contenu analysé
        analyzed_posts = min(len(recent_posts), self.max_posts_analyze)
        valid_captions = sum(1 for post in recent_posts[:analyzed_posts] 
                           if len(self._extract_post_caption(post).strip()) >= self.min_caption_length)
        
        return {
            'final_score': final_score,
            'component_scores': {
                'linguistic_richness': {
                    'score': linguistic_score,
                    'weight': self.weight_linguistic_richness,
                    'contribution': self.weight_linguistic_richness * linguistic_score,
                    'description': 'Richesse du vocabulaire et complexité linguistique'
                },
                'writing_quality': {
                    'score': writing_score,
                    'weight': self.weight_writing_quality,
                    'contribution': self.weight_writing_quality * writing_score,
                    'description': 'Qualité rédactionnelle et grammaticale'
                },
                'originality': {
                    'score': originality_score,
                    'weight': self.weight_originality,
                    'contribution': self.weight_originality * originality_score,
                    'description': 'Originalité et créativité du contenu'
                },
                'thematic_coherence': {
                    'score': coherence_score,
                    'weight': self.weight_thematic_coherence,
                    'contribution': self.weight_thematic_coherence * coherence_score,
                    'description': 'Cohérence thématique et structure narrative'
                },
                'engagement_value': {
                    'score': engagement_score,
                    'weight': self.weight_engagement_value,
                    'contribution': self.weight_engagement_value * engagement_score,
                    'description': 'Potentiel d\'engagement et valeur ajoutée'
                }
            },
            'content_analysis': {
                'total_posts': len(recent_posts),
                'analyzed_posts': analyzed_posts,
                'valid_captions': valid_captions,
                'bio_analyzed': bool(bio),
                'nlp_available': self.nlp is not None,
                'readability_analysis': HAS_TEXTSTAT
            },
            'quality_assessment': self._assess_quality_level(final_score),
            'recommendations': self._generate_quality_recommendations(
                linguistic_score, writing_score, originality_score, 
                coherence_score, engagement_score
            )
        }
    
    def _assess_quality_level(self, score: float) -> Dict[str, str]:
        """Évalue le niveau de qualité basé sur le score."""
        if score >= 0.8:
            level = 'excellent'
            description = 'Contenu de très haute qualité - Rédaction soignée et originale'
        elif score >= 0.65:
            level = 'good'
            description = 'Bonne qualité de contenu - Rédaction correcte et engageante'
        elif score >= 0.5:
            level = 'average'
            description = 'Qualité moyenne - Contenu acceptable mais perfectible'
        elif score >= 0.35:
            level = 'below_average'
            description = 'Qualité en dessous de la moyenne - Améliorations nécessaires'
        else:
            level = 'poor'
            description = 'Faible qualité - Contenu nécessitant une révision majeure'
        
        return {
            'level': level,
            'description': description
        }
    
    def _generate_quality_recommendations(self, linguistic_score: float, writing_score: float,
                                        originality_score: float, coherence_score: float,
                                        engagement_score: float) -> List[str]:
        """Génère des recommandations d'amélioration basées sur les scores."""
        recommendations = []
        
        if linguistic_score < 0.5:
            recommendations.append("Enrichir le vocabulaire et varier la longueur des phrases")
        
        if writing_score < 0.5:
            recommendations.append("Améliorer la grammaire, l'orthographe et la ponctuation")
        
        if originality_score < 0.5:
            recommendations.append("Diversifier le contenu et éviter les répétitions")
        
        if coherence_score < 0.5:
            recommendations.append("Maintenir une cohérence thématique entre les publications")
        
        if engagement_score < 0.5:
            recommendations.append("Inclure plus de questions et d'appels à l'interaction")
        
        # Recommandations générales
        if all(score > 0.7 for score in [linguistic_score, writing_score, originality_score]):
            recommendations.append("Excellent travail ! Continuez à maintenir cette qualité")
        
        return recommendations