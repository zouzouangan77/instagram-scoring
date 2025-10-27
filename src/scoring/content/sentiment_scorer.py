"""
Scorer de sentiment du contenu Instagram basé sur l'analyse émotionnelle et tonale.

Ce scorer évalue les aspects émotionnels du contenu en analysant:
- Sentiment global (positif, négatif, neutre)
- Émotions spécifiques (joie, tristesse, colère, peur, surprise)
- Évolution émotionnelle dans le temps
- Tonalité spirituelle vs matérielle
- Authenticité émotionnelle
"""

import re
from typing import Dict, Any, List, Optional
from collections import defaultdict
import logging
import numpy as np
from datetime import datetime

from src.scoring.core.score_registry import register_scorer

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO



# Imports conditionnels pour l'analyse de sentiment avancée
try:
    from textblob import TextBlob
    HAS_TEXTBLOB = True
except ImportError:
    HAS_TEXTBLOB = False
    logging.warning("TextBlob non disponible, analyse de sentiment limitée")

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    HAS_VADER = True
except ImportError:
    HAS_VADER = False
    logging.warning("VADER Sentiment non disponible")

logger = logging.getLogger(__name__)

@register_scorer(category='content')
class SentimentScorer(BaseScorer):
    """
    Scorer de sentiment basé sur l'analyse émotionnelle multi-dimensionnelle.
    
    Évalue six dimensions principales:
    1. Sentiment global (polarité positive/négative)
    2. Intensité émotionnelle (amplitude des émotions)
    3. Diversité émotionnelle (gamme d'émotions exprimées)
    4. Évolution temporelle du sentiment
    5. Tonalité spirituelle vs matérielle
    6. Authenticité émotionnelle
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
    
    # Champs requis du DTO
    REQUIRED_USER_FIELDS = ['biography']
    REQUIRES_POSTS = True
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer de sentiment.
        
        Args:
            config: Configuration contenant poids et paramètres d'analyse
        """
        super().__init__(config)
        
        # Poids des composants (avec valeurs par défaut)
        self.weight_global_sentiment = self.weights.get('global_sentiment', 0.25)
        self.weight_emotional_intensity = self.weights.get('emotional_intensity', 0.2)
        self.weight_emotional_diversity = self.weights.get('emotional_diversity', 0.15)
        self.weight_temporal_evolution = self.weights.get('temporal_evolution', 0.15)
        self.weight_spiritual_tone = self.weights.get('spiritual_tone', 0.15)
        self.weight_emotional_authenticity = self.weights.get('emotional_authenticity', 0.1)
        
        # Paramètres d'analyse
        self.max_posts_analyze = config.get('max_posts_analyze', 100)
        self.sentiment_threshold = config.get('sentiment_threshold', 0.1)
        self.temporal_window_days = config.get('temporal_window_days', 30)
        
        # Initialisation des analyseurs de sentiment
        self.vader_analyzer = None
        if HAS_VADER:
            try:
                self.vader_analyzer = SentimentIntensityAnalyzer()
                logger.info("✓ VADER Sentiment Analyzer initialisé")
            except Exception as e:
                logger.warning(f"Erreur initialisation VADER: {e}")
        
        # Dictionnaires d'émotions et sentiments
        self._initialize_emotion_lexicons()
        
        logger.info(f"✓ SentimentScorer initialisé (VADER: {HAS_VADER}, TextBlob: {HAS_TEXTBLOB})")
    
    def _initialize_emotion_lexicons(self):
        """Initialise les lexiques d'émotions et de sentiments."""
        
        # Émotions de base avec leurs mots-clés
        self.emotion_lexicons = {
            'joy': {
                'french': {
                    'heureux', 'joie', 'content', 'ravi', 'enchanté', 'joyeux', 
                    'bonheur', 'félicité', 'euphorie', 'extase', 'sourire', 
                    'rire', 'amusé', 'gai', 'enthousiaste', 'radieux'
                },
                'english': {
                    'happy', 'joy', 'joyful', 'glad', 'content', 'delighted', 
                    'cheerful', 'blissful', 'ecstatic', 'elated', 'smile', 
                    'laugh', 'amused', 'merry', 'enthusiastic', 'radiant'
                }
            },
            'sadness': {
                'french': {
                    'triste', 'tristesse', 'malheureux', 'chagrin', 'peine', 
                    'mélancolie', 'déprimé', 'abattu', 'morose', 'sombre',
                    'pleurer', 'larmes', 'désespoir', 'nostalgie', 'douleur'
                },
                'english': {
                    'sad', 'sadness', 'unhappy', 'sorrow', 'grief', 'melancholy', 
                    'depressed', 'down', 'gloomy', 'blue', 'cry', 'tears', 
                    'despair', 'heartbroken', 'miserable'
                }
            },
            'anger': {
                'french': {
                    'colère', 'furieux', 'énervé', 'agacé', 'irrité', 'fâché',
                    'rage', 'courroux', 'indigné', 'exaspéré', 'révolté',
                    'mécontent', 'frustré', 'outré', 'bouillir'
                },
                'english': {
                    'angry', 'anger', 'furious', 'mad', 'irritated', 'annoyed',
                    'rage', 'wrath', 'indignant', 'exasperated', 'outraged',
                    'upset', 'frustrated', 'livid', 'boiling'
                }
            },
            'fear': {
                'french': {
                    'peur', 'crainte', 'frayeur', 'terreur', 'angoisse', 
                    'anxiété', 'inquiétude', 'effroi', 'épouvante', 'panique',
                    'nerveux', 'stressé', 'tendu', 'préoccupé', 'tourmenté'
                },
                'english': {
                    'fear', 'afraid', 'scared', 'frightened', 'terror', 'anxiety',
                    'worry', 'concern', 'dread', 'panic', 'nervous', 'stressed',
                    'tense', 'worried', 'apprehensive'
                }
            },
            'surprise': {
                'french': {
                    'surpris', 'surprise', 'étonné', 'stupéfait', 'ébahi',
                    'sidéré', 'abasourdi', 'médusé', 'bouche bée', 'choqué',
                    'impressionné', 'émerveillé', 'wow', 'incroyable'
                },
                'english': {
                    'surprised', 'surprise', 'amazed', 'astonished', 'stunned',
                    'shocked', 'astounded', 'bewildered', 'speechless', 'wow',
                    'incredible', 'unbelievable', 'impressive', 'remarkable'
                }
            },
            'love': {
                'french': {
                    'amour', 'amoureux', 'adorer', 'chérir', 'affection',
                    'tendresse', 'passion', 'dévotion', 'attachement',
                    'cœur', 'romantique', 'câlin', 'bisou', 'embrasser'
                },
                'english': {
                    'love', 'loving', 'adore', 'cherish', 'affection',
                    'tender', 'passion', 'devotion', 'attachment',
                    'heart', 'romantic', 'hug', 'kiss', 'embrace'
                }
            }
        }
        
        # Mots de sentiment spirituel vs matériel
        self.spiritual_sentiment_words = {
            'spiritual_positive': {
                'french': {
                    'béni', 'bénédiction', 'grâce', 'paix', 'sérénité',
                    'reconnaissance', 'gratitude', 'foi', 'espoir', 'lumière',
                    'harmonie', 'transcendance', 'élévation', 'purification'
                },
                'english': {
                    'blessed', 'blessing', 'grace', 'peace', 'serenity',
                    'gratitude', 'thankful', 'faith', 'hope', 'light',
                    'harmony', 'transcendence', 'elevation', 'purification'
                }
            },
            'material_positive': {
                'french': {
                    'luxe', 'succès', 'argent', 'richesse', 'profit',
                    'acheter', 'posséder', 'collection', 'marque', 'cher',
                    'investissement', 'business', 'carrière', 'ambition'
                },
                'english': {
                    'luxury', 'success', 'money', 'wealth', 'profit',
                    'buy', 'own', 'collection', 'brand', 'expensive',
                    'investment', 'business', 'career', 'ambition'
                }
            }
        }
        
        # Intensificateurs émotionnels
        self.emotional_intensifiers = {
            'french': {
                'très', 'vraiment', 'extrêmement', 'tellement', 'si',
                'incroyablement', 'énormément', 'profondément', 'complètement'
            },
            'english': {
                'very', 'really', 'extremely', 'so', 'incredibly',
                'tremendously', 'deeply', 'completely', 'absolutely'
            }
        }
        
        # Patterns d'authenticité émotionnelle
        self.authentic_emotion_patterns = [
            re.compile(r'\b(un\s+peu|somewhat|rather|assez|quite)\s+\w+(ment)?\b'),
            re.compile(r'\b(mais|but|cependant|however|pourtant|yet)\b'),
            re.compile(r'\b(d\'abord|first|puis|then|maintenant|now|finalement|finally)\b'),
            re.compile(r'\bpourquoi\s+(je|i)\b|\bcomment\s+(je|i)\b', re.IGNORECASE)
        ]
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score de sentiment pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur avec biography
            posts: Liste des posts de l'utilisateur
            
        Returns:
            Score de sentiment brut (sera normalisé par BaseScorer)
            
        Raises:
            ScoreCalculationError: Si erreur durant le calcul
        """
        try:
            # Extraction des données
            bio = user.biography or ''
            
            if not posts or len(posts) == 0:
                logger.warning("Aucun post fourni pour analyse sentiment")
                return 0.5  # Score neutre
            
            # Calcul des scores composants
            global_sentiment = self._analyze_global_sentiment(bio, posts)
            emotional_intensity = self._analyze_emotional_intensity(bio, posts)
            emotional_diversity = self._analyze_emotional_diversity(bio, posts)
            temporal_evolution = self._analyze_temporal_evolution(posts)
            spiritual_tone = self._analyze_spiritual_tone(bio, posts)
            emotional_authenticity = self._analyze_emotional_authenticity(bio, posts)
            
            # Score composite pondéré
            sentiment_score = (
                self.weight_global_sentiment * global_sentiment +
                self.weight_emotional_intensity * emotional_intensity +
                self.weight_emotional_diversity * emotional_diversity +
                self.weight_temporal_evolution * temporal_evolution +
                self.weight_spiritual_tone * spiritual_tone +
                self.weight_emotional_authenticity * emotional_authenticity
            )
            
            logger.debug(
                f"Sentiment: global={global_sentiment:.3f}, "
                f"intensity={emotional_intensity:.3f}, diversity={emotional_diversity:.3f}, "
                f"temporal={temporal_evolution:.3f}, spiritual={spiritual_tone:.3f}, "
                f"authenticity={emotional_authenticity:.3f} -> {sentiment_score:.3f}"
            )
            
            return sentiment_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul sentiment: {str(e)}",
                e
            )
    
    def _analyze_global_sentiment(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """Analyse le sentiment global du contenu."""
        sentiment_scores = []
        
        # Analyse de la bio
        if bio:
            bio_sentiment = self._calculate_text_sentiment(bio)
            if bio_sentiment is not None:
                sentiment_scores.append(bio_sentiment)
        
        # Analyse des posts
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            if len(caption.strip()) > 10:
                post_sentiment = self._calculate_text_sentiment(caption)
                if post_sentiment is not None:
                    sentiment_scores.append(post_sentiment)
        
        if not sentiment_scores:
            return 0.5  # Neutre si pas de données
        
        # Calcul du sentiment global moyen
        avg_sentiment = np.mean(sentiment_scores)
        
        # Normalisation de [-1, 1] vers [0, 1]
        normalized_sentiment = (avg_sentiment + 1) / 2
        
        # Bonus pour consistance positive
        positive_ratio = sum(1 for s in sentiment_scores if s > self.sentiment_threshold)
        positive_ratio = self.safe_divide(positive_ratio, len(sentiment_scores))
        
        if positive_ratio > 0.7:  # 70%+ de contenu positif
            normalized_sentiment = min(normalized_sentiment * 1.1, 1.0)
        
        return normalized_sentiment
    
    def _analyze_emotional_intensity(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """Analyse l'intensité émotionnelle du contenu."""
        intensity_scores = []
        
        all_texts = []
        if bio :
            all_texts.append(bio)
        
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            if len(caption.strip()) > 15:
                all_texts.append(caption)
        
        for text in all_texts:
            intensity = self._calculate_emotional_intensity(text)
            if intensity > 0:
                intensity_scores.append(intensity)
        
        if not intensity_scores:
            return 0.3  # Faible intensité par défaut
        
        # Score d'intensité moyen
        avg_intensity = np.mean(intensity_scores)
        
        # L'intensité modérée est optimale
        if 0.4 <= avg_intensity <= 0.7:
            return avg_intensity
        elif avg_intensity < 0.4:
            return avg_intensity * 0.8  # Pénalité pour faible intensité
        else:
            return min(avg_intensity * 0.9, 1.0)  # Pénalité pour intensité excessive
    
    def _analyze_emotional_diversity(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """Analyse la diversité émotionnelle du contenu."""
        detected_emotions = defaultdict(int)
        total_emotional_content = 0
        
        all_texts = []
        if bio:
            all_texts.append(bio)
        
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            if caption:
                all_texts.append(caption)
        
        # Détection des émotions dans chaque texte
        for text in all_texts:
            if len(text.strip()) < 10:
                continue
            
            emotions_found = self._detect_emotions_in_text(text)
            if emotions_found:
                total_emotional_content += 1
                for emotion in emotions_found:
                    detected_emotions[emotion] += 1
        
        if total_emotional_content == 0:
            return 0.3  # Faible diversité si pas d'émotion détectée
        
        # Calcul de la diversité
        num_different_emotions = len(detected_emotions)
        max_possible_emotions = len(self.emotion_lexicons)
        
        diversity_score = self.safe_divide(num_different_emotions, max_possible_emotions)
        
        # Bonus pour distribution équilibrée
        if num_different_emotions > 1:
            emotion_counts = list(detected_emotions.values())
            emotion_variance = np.var(emotion_counts)
            mean_count = np.mean(emotion_counts)
            balance_bonus = 1.0 - min(self.safe_divide(emotion_variance, mean_count), 1.0)
            diversity_score = diversity_score * 0.8 + balance_bonus * 0.2
        
        return min(diversity_score, 1.0)
    
    def _analyze_temporal_evolution(self, posts: List[PostEntityDTO]) -> float:
        """Analyse l'évolution temporelle du sentiment."""
        if len(posts) < 5:
            return 0.5  # Score neutre si pas assez de données
        
        # Extraction des sentiments avec timestamps
        timestamped_sentiments = []
        
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            if len(caption.strip()) < 10:
                continue
            
            timestamp = post.posted_at
            if not timestamp:
                continue
            
            sentiment = self._calculate_text_sentiment(caption)
            if sentiment is not None:
                timestamped_sentiments.append((timestamp, sentiment))
        
        if len(timestamped_sentiments) < 3:
            return 0.5
        
        # Tri par ordre chronologique
        timestamped_sentiments.sort(key=lambda x: x[0])
        sentiments = [s[1] for s in timestamped_sentiments]
        
        # Analyse de l'évolution
        evolution_score = 0.5
        
        # 1. Tendance générale
        if len(sentiments) > 1:
            third = max(len(sentiments) // 3, 1)
            recent_avg = np.mean(sentiments[-third:])
            older_avg = np.mean(sentiments[:third])
            
            trend = recent_avg - older_avg
            if trend > 0.1:  # Amélioration
                evolution_score += 0.2
            elif trend < -0.2:  # Détérioration
                evolution_score -= 0.1
        
        # 2. Stabilité émotionnelle
        sentiment_variance = np.var(sentiments)
        if 0.1 <= sentiment_variance <= 0.4:  # Variance modérée
            evolution_score += 0.2
        elif sentiment_variance > 0.6:  # Trop instable
            evolution_score -= 0.1
        
        # 3. Récupération après périodes négatives
        recovery_bonus = self._detect_emotional_recovery(sentiments)
        evolution_score += recovery_bonus
        
        return np.clip(evolution_score, 0.0, 1.0)
    
    def _analyze_spiritual_tone(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """Analyse la tonalité spirituelle vs matérielle."""
        spiritual_indicators = 0
        material_indicators = 0
        total_content = 0
        
        all_texts = []
        if bio:
            all_texts.append(bio)
        
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            if caption:
                all_texts.append(caption)
        
        for text in all_texts:
            if len(text.strip()) < 15:
                continue
            
            total_content += 1
            text_lower = text.lower()
            
            # Détection d'indicateurs spirituels
            for lang, words in self.spiritual_sentiment_words['spiritual_positive'].items():
                for word in words:
                    if word in text_lower:
                        spiritual_indicators += 1
                        break
            
            # Détection d'indicateurs matériels
            for lang, words in self.spiritual_sentiment_words['material_positive'].items():
                for word in words:
                    if word in text_lower:
                        material_indicators += 1
                        break
        
        if total_content == 0:
            return 0.5
        
        # Score basé sur le ratio spirituel vs matériel
        total_indicators = spiritual_indicators + material_indicators
        
        if total_indicators == 0:
            return 0.5
        
        spiritual_ratio = self.safe_divide(spiritual_indicators, total_indicators)
        
        # Score favorisant le contenu spirituel
        if spiritual_ratio >= 0.7:
            return 0.9
        elif spiritual_ratio >= 0.5:
            return 0.7
        elif spiritual_ratio >= 0.3:
            return 0.5
        else:
            return 0.3
    
    def _analyze_emotional_authenticity(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """Analyse l'authenticité émotionnelle."""
        authenticity_scores = []
        
        all_texts = []
        if bio:
            all_texts.append(bio)
        
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            if len(caption.strip()) > 20:
                all_texts.append(caption)
        
        for text in all_texts:
            authenticity = self._calculate_emotional_authenticity(text)
            if authenticity > 0:
                authenticity_scores.append(authenticity)
        
        if not authenticity_scores:
            return 0.5
        
        return np.mean(authenticity_scores)
    
    def _calculate_text_sentiment(self, text: str) -> Optional[float]:
        """Calcule le sentiment d'un texte."""
        if not text or len(text.strip()) < 5:
            return None
        
        sentiment_scores = []
        
        # 1. VADER
        if HAS_VADER and self.vader_analyzer:
            try:
                vader_scores = self.vader_analyzer.polarity_scores(text)
                compound_score = vader_scores['compound']
                sentiment_scores.append(compound_score)
            except Exception as e:
                logger.debug(f"Erreur VADER: {e}")
        
        # 2. TextBlob
        if HAS_TEXTBLOB:
            try:
                blob = TextBlob(text)
                polarity = blob.sentiment.polarity
                sentiment_scores.append(polarity)
            except Exception as e:
                logger.debug(f"Erreur TextBlob: {e}")
        
        # 3. Lexique (fallback)
        lexicon_sentiment = self._calculate_lexicon_sentiment(text)
        if lexicon_sentiment is not None:
            sentiment_scores.append(lexicon_sentiment)
        
        if sentiment_scores:
            return np.mean(sentiment_scores)
        
        return None
    
    def _calculate_lexicon_sentiment(self, text: str) -> Optional[float]:
        """Calcule le sentiment basé sur des lexiques."""
        if not text:
            return None
        
        text_lower = text.lower()
        positive_count = 0.0
        negative_count = 0.0
        
        # Mots positifs
        positive_words = set()
        for emotion_name in ['joy', 'love']:
            if emotion_name in self.emotion_lexicons:
                for lang, words in self.emotion_lexicons[emotion_name].items():
                    positive_words.update(words)
        
        # Mots négatifs
        negative_words = set()
        for emotion_name in ['sadness', 'anger', 'fear']:
            if emotion_name in self.emotion_lexicons:
                for lang, words in self.emotion_lexicons[emotion_name].items():
                    negative_words.update(words)
        
        # Comptage avec intensificateurs
        words_in_text = text_lower.split()
        for i, word in enumerate(words_in_text):
            intensifier = 1.0
            if i > 0:
                prev_word = words_in_text[i-1]
                for lang, intensifiers in self.emotional_intensifiers.items():
                    if prev_word in intensifiers:
                        intensifier = 1.5
                        break
            
            if word in positive_words:
                positive_count += intensifier
            elif word in negative_words:
                negative_count += intensifier
        
        total_emotional_words = positive_count + negative_count
        if total_emotional_words == 0:
            return 0.0
        
        sentiment = self.safe_divide(positive_count - negative_count, total_emotional_words)
        return sentiment
    
    def _calculate_emotional_intensity(self, text: str) -> float:
        """Calcule l'intensité émotionnelle d'un texte."""
        if not text:
            return 0.0
        
        intensity_score = 0.0
        text_lower = text.lower()
        
        # 1. Ponctuation expressive
        exclamations = len(re.findall(r'!', text))
        questions = len(re.findall(r'\?', text))
        intensity_score += min((exclamations + questions * 0.5) * 0.1, 0.3)
        
        # 2. Majuscules
        caps_words = len(re.findall(r'\b[A-Z]{2,}\b', text))
        intensity_score += min(caps_words * 0.15, 0.25)
        
        # 3. Intensificateurs
        for lang, intensifiers in self.emotional_intensifiers.items():
            for intensifier in intensifiers:
                intensity_score += len(re.findall(r'\b' + re.escape(intensifier) + r'\b', text_lower)) * 0.1
        
        # 4. Répétitions
        repeated_chars = len(re.findall(r'(.)\1{2,}', text))
        intensity_score += min(repeated_chars * 0.1, 0.2)
        
        # 5. Émotions fortes
        strong_emotions = ['anger', 'fear', 'surprise', 'love']
        for emotion in strong_emotions:
            if emotion in self.emotion_lexicons:
                for lang, words in self.emotion_lexicons[emotion].items():
                    for word in words:
                        if word in text_lower:
                            intensity_score += 0.1
        
        return min(intensity_score, 1.0)
    
    def _detect_emotions_in_text(self, text: str) -> List[str]:
        """Détecte les émotions présentes dans un texte."""
        if not text:
            return []
        
        text_lower = text.lower()
        detected_emotions = []
        
        for emotion_name, emotion_data in self.emotion_lexicons.items():
            for lang, words in emotion_data.items():
                for word in words:
                    if re.search(r'\b' + re.escape(word) + r'\b', text_lower):
                        detected_emotions.append(emotion_name)
                        break
                if emotion_name in detected_emotions:
                    break
        
        return detected_emotions
    
    def _detect_emotional_recovery(self, sentiments: List[float]) -> float:
        """Détecte la récupération émotionnelle."""
        if len(sentiments) < 4:
            return 0.0
        
        recovery_bonus = 0.0
        
        for i in range(len(sentiments) - 2):
            if (sentiments[i] < -0.3 and 
                sentiments[i + 1] < -0.1 and 
                sentiments[i + 2] > 0.1):
                recovery_bonus += 0.1
        
        return min(recovery_bonus, 0.3)
    
    def _calculate_emotional_authenticity(self, text: str) -> float:
        """Calcule l'authenticité émotionnelle."""
        if not text:
            return 0.0
        
        authenticity_score = 0.0
        
        # 1. Nuances émotionnelles
        for pattern in self.authentic_emotion_patterns:
            matches = len(pattern.findall(text))
            authenticity_score += min(matches * 0.15, 0.3)
        
        # 2. Progression émotionnelle
        emotions_detected = self._detect_emotions_in_text(text)
        if len(emotions_detected) > 1:
            authenticity_score += min(len(emotions_detected) * 0.1, 0.25)
        
        # 3. Évitement des clichés
        emotional_cliches = [
            r'\b(so\s+happy|si\s+heureux|best\s+day\s+ever|meilleur\s+jour)\b',
            r'\b(living\s+my\s+best\s+life|je\s+vis\s+ma\s+meilleure\s+vie)\b',
            r'\b(blessed\s+and\s+grateful|béni\s+et\s+reconnaissant)\b'
        ]
        
        cliche_penalty = 0
        for pattern in emotional_cliches:
            if re.search(pattern, text, re.IGNORECASE):
                cliche_penalty += 0.1
        
        authenticity_score -= min(cliche_penalty, 0.2)
        
        # 4. Spécificité émotionnelle
        specific_emotional_details = len(re.findall(
            r'\b(parce\s+que|because|quand|when|si|if|depuis\s+que|since)\b', 
            text, re.IGNORECASE
        ))
        authenticity_score += min(specific_emotional_details * 0.1, 0.2)
        
        return np.clip(authenticity_score, 0.0, 1.0)
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_sentiment_breakdown(self, 
                               user: UserEntityDTO, 
                               posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une analyse détaillée du score de sentiment.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts de l'utilisateur
            
        Returns:
            Analyse détaillée du sentiment avec tous les composants
        """
        if not posts:
            posts = []
        
        bio = user.biography or ''
        
        # Calcul des scores composants
        global_sentiment = self._analyze_global_sentiment(bio, posts)
        emotional_intensity = self._analyze_emotional_intensity(bio, posts)
        emotional_diversity = self._analyze_emotional_diversity(bio, posts)
        temporal_evolution = self._analyze_temporal_evolution(posts)
        spiritual_tone = self._analyze_spiritual_tone(bio, posts)
        emotional_authenticity = self._analyze_emotional_authenticity(bio, posts)
        
        final_score = (
            self.weight_global_sentiment * global_sentiment +
            self.weight_emotional_intensity * emotional_intensity +
            self.weight_emotional_diversity * emotional_diversity +
            self.weight_temporal_evolution * temporal_evolution +
            self.weight_spiritual_tone * spiritual_tone +
            self.weight_emotional_authenticity * emotional_authenticity
        )
        
        # Analyse détaillée des émotions
        detailed_emotions = self._get_detailed_emotion_analysis(bio, posts)
        sentiment_timeline = self._get_sentiment_timeline(posts)
        
        return {
            'final_score': final_score,
            'component_scores': {
                'global_sentiment': {
                    'score': global_sentiment,
                    'weight': self.weight_global_sentiment,
                    'contribution': self.weight_global_sentiment * global_sentiment,
                    'description': 'Sentiment général positif/négatif du contenu'
                },
                'emotional_intensity': {
                    'score': emotional_intensity,
                    'weight': self.weight_emotional_intensity,
                    'contribution': self.weight_emotional_intensity * emotional_intensity,
                    'description': 'Intensité et force des émotions exprimées'
                },
                'emotional_diversity': {
                    'score': emotional_diversity,
                    'weight': self.weight_emotional_diversity,
                    'contribution': self.weight_emotional_diversity * emotional_diversity,
                    'description': 'Variété des émotions exprimées'
                },
                'temporal_evolution': {
                    'score': temporal_evolution,
                    'weight': self.weight_temporal_evolution,
                    'contribution': self.weight_temporal_evolution * temporal_evolution,
                    'description': 'Évolution du sentiment dans le temps'
                },
                'spiritual_tone': {
                    'score': spiritual_tone,
                    'weight': self.weight_spiritual_tone,
                    'contribution': self.weight_spiritual_tone * spiritual_tone,
                    'description': 'Tonalité spirituelle vs matérielle'
                },
                'emotional_authenticity': {
                    'score': emotional_authenticity,
                    'weight': self.weight_emotional_authenticity,
                    'contribution': self.weight_emotional_authenticity * emotional_authenticity,
                    'description': 'Authenticité et nuance des émotions'
                }
            },
            'emotion_analysis': detailed_emotions,
            'sentiment_timeline': sentiment_timeline,
            'analysis_tools': {
                'vader_available': HAS_VADER and self.vader_analyzer is not None,
                'textblob_available': HAS_TEXTBLOB
            },
            'sentiment_assessment': self._assess_sentiment_profile(final_score, detailed_emotions),
            'recommendations': self._generate_sentiment_recommendations(
                global_sentiment, emotional_intensity, emotional_diversity,
                temporal_evolution, spiritual_tone, emotional_authenticity
            )
        }
    
    def _get_detailed_emotion_analysis(self, 
                                       bio: str, 
                                       posts: List[PostEntityDTO]) -> Dict[str, Any]:
        """Fournit une analyse détaillée des émotions détectées."""
        emotion_counts = defaultdict(int)
        emotion_examples = defaultdict(list)
        total_texts = 0
        
        all_texts = []
        if bio:
            all_texts.append(('bio', bio))
        
        for i, post in enumerate(posts[:self.max_posts_analyze]):
            caption = post.caption or ''
            if caption:
                all_texts.append((f'post_{i}', caption))
        
        for source, text in all_texts:
            if len(text.strip()) < 10:
                continue
            
            total_texts += 1
            detected = self._detect_emotions_in_text(text)
            
            for emotion in detected:
                emotion_counts[emotion] += 1
                if len(emotion_examples[emotion]) < 3:  # Max 3 exemples
                    sentences = re.split(r'[.!?]+', text)
                    for sentence in sentences:
                        if any(word in sentence.lower() 
                              for lang_words in self.emotion_lexicons[emotion].values()
                              for word in lang_words):
                            preview = sentence.strip()
                            if len(preview) > 100:
                                preview = preview[:100] + '...'
                            emotion_examples[emotion].append({
                                'source': source,
                                'text': preview
                            })
                            break
        
        # Calcul des pourcentages
        emotion_percentages = {}
        for emotion, count in emotion_counts.items():
            emotion_percentages[emotion] = self.safe_divide(count * 100, total_texts)
        
        dominant_emotion = None
        if emotion_counts:
            dominant_emotion = max(emotion_counts.items(), key=lambda x: x[1])[0]
        
        return {
            'detected_emotions': dict(emotion_counts),
            'emotion_percentages': emotion_percentages,
            'emotion_examples': dict(emotion_examples),
            'dominant_emotion': dominant_emotion,
            'total_analyzed_texts': total_texts
        }
    
    def _get_sentiment_timeline(self, posts: List[PostEntityDTO]) -> List[Dict[str, Any]]:
        """Génère une timeline du sentiment."""
        timeline = []
        
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            timestamp = post.posted_at
            
            if caption and timestamp:
                sentiment = self._calculate_text_sentiment(caption)
                emotions = self._detect_emotions_in_text(caption)
                
                preview = caption
                if len(preview) > 100:
                    preview = preview[:100] + '...'
                
                timeline.append({
                    'timestamp': timestamp.isoformat() if isinstance(timestamp, datetime) else str(timestamp),
                    'sentiment_score': sentiment,
                    'emotions': emotions,
                    'caption_preview': preview
                })
        
        # Tri chronologique (plus récent en premier)
        timeline.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return timeline
    
    def _assess_sentiment_profile(self, 
                                  score: float, 
                                  emotion_analysis: Dict[str, Any]) -> Dict[str, str]:
        """Évalue le profil émotionnel basé sur le score et l'analyse."""
        dominant_emotion = emotion_analysis.get('dominant_emotion', 'unknown')
        
        if score >= 0.8:
            level = 'very_positive'
            description = f'Profil très positif - Dominé par {dominant_emotion} avec expression émotionnelle riche'
        elif score >= 0.65:
            level = 'positive'
            description = f'Profil positif - Bon équilibre émotionnel avec tendance {dominant_emotion}'
        elif score >= 0.5:
            level = 'balanced'
            description = f'Profil équilibré - Expressions émotionnelles variées, émotion principale: {dominant_emotion}'
        elif score >= 0.35:
            level = 'mixed'
            description = f'Profil mixte - Alternance d\'émotions positives et négatives'
        else:
            level = 'concerning'
            description = f'Profil préoccupant - Dominance d\'émotions négatives ou manque d\'expression émotionnelle'
        
        return {
            'level': level,
            'description': description,
            'dominant_emotion': dominant_emotion
        }
    
    def _generate_sentiment_recommendations(self, 
                                           global_sentiment: float, 
                                           emotional_intensity: float,
                                           emotional_diversity: float, 
                                           temporal_evolution: float,
                                           spiritual_tone: float, 
                                           emotional_authenticity: float) -> List[str]:
        """Génère des recommandations d'amélioration basées sur les scores."""
        recommendations = []
        
        # Recommandations d'amélioration
        if global_sentiment < 0.4:
            recommendations.append(
                "Intégrer davantage de contenu positif et d'expressions de gratitude"
            )
        
        if emotional_intensity < 0.3:
            recommendations.append(
                "Exprimer les émotions de façon plus authentique et engageante"
            )
        
        if emotional_diversity < 0.4:
            recommendations.append(
                "Diversifier les émotions exprimées pour une communication plus riche"
            )
        
        if temporal_evolution < 0.4:
            recommendations.append(
                "Maintenir une évolution émotionnelle positive dans le temps"
            )
        
        if spiritual_tone < 0.5:
            recommendations.append(
                "Intégrer plus d'éléments spirituels et de réflexions profondes"
            )
        
        if emotional_authenticity < 0.5:
            recommendations.append(
                "Privilégier l'authenticité émotionnelle aux clichés et formules génériques"
            )
        
        # Recommandations positives
        if all(score > 0.7 for score in [global_sentiment, emotional_authenticity]):
            recommendations.append(
                "✓ Excellente authenticité émotionnelle ! Continuez à partager vos vraies émotions"
            )
        
        if spiritual_tone > 0.7:
            recommendations.append(
                "✓ Belle dimension spirituelle dans vos contenus, continuez dans cette voie"
            )
        
        if emotional_diversity > 0.7:
            recommendations.append(
                "✓ Grande richesse émotionnelle, votre contenu est expressif et nuancé"
            )
        
        # Si tout va bien
        if not recommendations:
            recommendations.append(
                "✓ Excellent profil émotionnel global, continuez ainsi !"
            )
        
        return recommendations