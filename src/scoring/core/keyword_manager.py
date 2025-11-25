"""
Gestionnaire de mots-clés singleton global OPTIMISÉ.
✅ Patterns pré-compilés pour performance maximale
✅ Lexiques émotionnels centralisés
✅ Pas de duplication avec keywords.py
"""

import re
from typing import List, Pattern, Dict, Optional, Set
import logging

logger = logging.getLogger(__name__)


class KeywordManager:
    """
    Gestionnaire centralisé de mots-clés avec pattern Singleton.
    
    ⚠️ IMPORTANT: Initialisé automatiquement au premier import.
    Tous les scorers partagent la MÊME instance.
    """
    
    _instance: Optional['KeywordManager'] = None
    _initialized: bool = False
    
    def __new__(cls):
        """Crée ou retourne l'instance unique."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialise le gestionnaire UNE SEULE FOIS."""
        if KeywordManager._initialized:
            return
        
        logger.info("🔧 Initialisation du KeywordManager singleton...")
        
        # Import des classes de mots-clés depuis keywords.py
        from src.scoring.core.keywords import (
            ReligiousKeywords,
            NonReligiousKeywords,
            ReligiousPatterns,
            NonReligiousPatterns,
            StudentKeywords,
            StudentPatterns,
            EmotionLexicon,
            CityIndicators
        )
        # ==================== IMPORT DES DONNÉES VILLE ====================
        CityIndicators.initialize()
        self._compiled_city_patterns: Dict[str, Pattern] = {}

        for city_name in CityIndicators.get_all_cities():
            compiled = CityIndicators.get_city_pattern(city_name)
            if compiled:
                self._compiled_city_patterns[city_name] = compiled

        
        # ==================== LEXIQUES DE BASE ====================
        
        self._religious_keywords: List[str] = ReligiousKeywords.get_all_keywords()
        self._non_religious_keywords: List[str] = NonReligiousKeywords.get_all_keywords()
        self._student_keywords: List[str] = StudentKeywords.get_all_keywords()
        
        # ==================== PATTERNS BRUTS ====================
        
        self._religious_patterns: List[Pattern] = ReligiousPatterns.get_compiled_patterns()
        self._non_religious_patterns: List[Pattern] = NonReligiousPatterns.get_compiled_patterns()
        self._student_patterns: List[Pattern] = StudentPatterns.get_compiled_patterns()
        
        # ==================== LEXIQUES ÉMOTIONNELS ====================
        
        EmotionLexicon.initialize()
        
        self._emotion_words: Dict[str, Set[str]] = EmotionLexicon.get_emotion_words()
        self._positive_words: Set[str] = EmotionLexicon.get_positive_words()
        self._negative_words: Set[str] = EmotionLexicon.get_negative_words()
        self._spiritual_words: Set[str] = EmotionLexicon.get_spiritual_words()
        self._material_words: Set[str] = EmotionLexicon.get_material_words()
        self._intensifiers: Set[str] = EmotionLexicon.get_intensifiers()
        
        # ==================== PATTERNS ÉMOTIONNELS ====================
        
        self._authentic_emotion_patterns: List[Pattern] = EmotionLexicon.AUTHENTIC_PATTERNS
        self._exclamation_pattern: Pattern = EmotionLexicon.EXCLAMATION_PATTERN
        self._question_pattern: Pattern = EmotionLexicon.QUESTION_PATTERN
        self._caps_words_pattern: Pattern = EmotionLexicon.CAPS_PATTERN
        self._repeated_chars_pattern: Pattern = EmotionLexicon.REPEATED_CHARS_PATTERN
        
        # ==================== PRÉ-COMPILATION OPTIMISÉE ====================
        
        self._compile_optimized_patterns()
        
        # ==================== PATTERNS UTILITAIRES ====================
        
        self._hashtag_pattern = re.compile(r'#(\w+)', re.IGNORECASE)
        self._bible_ref_pattern = re.compile(r'\b\w+\s+\d+[:\s]\d+\b')
        
        # Extraction des hashtags religieux
        self._religious_hashtags = {
            kw.replace('#', '').lower() 
            for kw in self._religious_keywords 
            if kw.startswith('#')
        }
        
        KeywordManager._initialized = True
        
        logger.info(
            f"✅ KeywordManager initialisé: "
            f"{len(self._religious_keywords)} mots religieux, "
            f"{len(self._compiled_religious_patterns)} patterns religieux, "
            f"{len(self._emotion_words)} catégories émotionnelles"
        )
    
    def _compile_optimized_patterns(self):
        """🚀 Compile tous les patterns regex optimisés pour performance maximale."""
        
        # === PATTERNS RELIGIEUX OPTIMISÉS ===
        self._compiled_religious_patterns = []
        for keyword in self._religious_keywords:
            if not keyword.startswith('#'):
                try:
                    pattern = re.compile(
                        r'\b' + re.escape(keyword.lower()) + r'\b',
                        re.IGNORECASE
                    )
                    self._compiled_religious_patterns.append(pattern)
                except re.error:
                    logger.warning(f"Impossible de compiler le pattern: {keyword}")
        
        # === PATTERNS NON-RELIGIEUX OPTIMISÉS ===
        self._compiled_non_religious_patterns = []
        for keyword in self._non_religious_keywords:
            try:
                pattern = re.compile(
                    r'\b' + re.escape(keyword.lower()) + r'\b',
                    re.IGNORECASE
                )
                self._compiled_non_religious_patterns.append(pattern)
            except re.error:
                logger.warning(f"Impossible de compiler le pattern: {keyword}")
        
        # === PATTERNS ÉMOTIONNELS OPTIMISÉS (par catégorie) ===
        self._compiled_emotion_patterns: Dict[str, List[Pattern]] = {}
        
        for emotion, words in self._emotion_words.items():
            patterns = []
            for word in words:
                try:
                    pattern = re.compile(
                        r'\b' + re.escape(word.lower()) + r'\b',
                        re.IGNORECASE
                    )
                    patterns.append(pattern)
                except re.error:
                    logger.warning(f"Impossible de compiler le mot émotionnel: {word}")
            
            self._compiled_emotion_patterns[emotion] = patterns
        
        logger.info(
            f"✓ Patterns compilés: "
            f"{len(self._compiled_religious_patterns)} religieux, "
            f"{len(self._compiled_non_religious_patterns)} non-religieux, "
            f"{sum(len(p) for p in self._compiled_emotion_patterns.values())} émotionnels"
        )
    
    # ==================== GETTERS - LEXIQUES DE BASE ====================
    
    def get_religious_keywords(self) -> List[str]:
        """Retourne tous les mots-clés religieux."""
        return self._religious_keywords
    
    def get_non_religious_keywords(self) -> List[str]:
        """Retourne tous les mots-clés non-religieux."""
        return self._non_religious_keywords
    
    def get_student_keywords(self) -> List[str]:
        """Retourne tous les mots-clés étudiants."""
        return self._student_keywords
    
    # ==================== GETTERS - PATTERNS BRUTS ====================
    
    def get_religious_patterns(self) -> List[Pattern]:
        """Retourne les patterns religieux de keywords.py."""
        return self._religious_patterns
    
    def get_non_religious_patterns(self) -> List[Pattern]:
        """Retourne les patterns non-religieux de keywords.py."""
        return self._non_religious_patterns
    
    def get_student_patterns(self) -> List[Pattern]:
        """Retourne les patterns étudiants."""
        return self._student_patterns
    
    # ==================== GETTERS - PATTERNS PRÉ-COMPILÉS ====================
    
    def get_compiled_religious_patterns(self) -> List[Pattern]:
        """🚀 Retourne les patterns religieux PRÉ-COMPILÉS (optimisé)."""
        return self._compiled_religious_patterns
    
    def get_compiled_non_religious_patterns(self) -> List[Pattern]:
        """🚀 Retourne les patterns non-religieux PRÉ-COMPILÉS (optimisé)."""
        return self._compiled_non_religious_patterns
    
    # ==================== GETTERS - LEXIQUES ÉMOTIONNELS ====================
    
    def get_emotion_words(self) -> Dict[str, Set[str]]:
        """Retourne le dictionnaire complet des émotions."""
        return self._emotion_words
    
    def get_positive_words(self) -> Set[str]:
        """Retourne les mots positifs."""
        return self._positive_words
    
    def get_negative_words(self) -> Set[str]:
        """Retourne les mots négatifs."""
        return self._negative_words
    
    def get_spiritual_words(self) -> Set[str]:
        """Retourne les mots spirituels."""
        return self._spiritual_words
    
    def get_material_words(self) -> Set[str]:
        """Retourne les mots matériels."""
        return self._material_words
    
    def get_intensifiers(self) -> Set[str]:
        """Retourne les intensificateurs émotionnels."""
        return self._intensifiers
    
    # ==================== GETTERS - PATTERNS ÉMOTIONNELS ====================
    
    def get_compiled_emotion_patterns(self) -> Dict[str, List[Pattern]]:
        """🚀 Retourne les patterns émotionnels PRÉ-COMPILÉS par catégorie."""
        return self._compiled_emotion_patterns
    
    def get_authentic_emotion_patterns(self) -> List[Pattern]:
        """Retourne les patterns d'authenticité émotionnelle."""
        return self._authentic_emotion_patterns
    
    def get_exclamation_pattern(self) -> Pattern:
        """Retourne le pattern de ponctuation exclamative."""
        return self._exclamation_pattern
    
    def get_question_pattern(self) -> Pattern:
        """Retourne le pattern de ponctuation interrogative."""
        return self._question_pattern
    
    def get_caps_words_pattern(self) -> Pattern:
        """Retourne le pattern de mots en MAJUSCULES."""
        return self._caps_words_pattern
    
    def get_repeated_chars_pattern(self) -> Pattern:
        """Retourne le pattern de caractères répétés."""
        return self._repeated_chars_pattern
    
    # ==================== GETTERS - PATTERNS UTILITAIRES ====================
    
    def get_hashtag_pattern(self) -> Pattern:
        """🚀 Retourne le pattern hashtag unique (optimisé)."""
        return self._hashtag_pattern
    
    def get_bible_ref_pattern(self) -> Pattern:
        """🚀 Retourne le pattern références bibliques (optimisé)."""
        return self._bible_ref_pattern
    
    def get_religious_hashtags(self) -> Set[str]:
        """Retourne le set de hashtags religieux (sans #)."""
        return self._religious_hashtags
    

    # ==================== GETTERS - VILLES ====================

    def get_city_patterns(self, city_name: str) -> Optional[Dict[str, List[Pattern]]]:
        """Retourne le dict de patterns pré-compilés d'une ville (aliases, landmarks, hashtags)."""
        return self._compiled_city_patterns.get(city_name.lower())

    def get_city_hashtags(self, city_name: str) -> Set[str]:
        """Retourne le set de hashtags pour une ville."""
        city_data = self._compiled_city_patterns.get(city_name.lower())
        return city_data.get("hashtags", set()) if city_data else set()

    def get_all_cities(self) -> List[str]:
        """Retourne la liste des villes configurées."""
        return list(self._compiled_city_patterns.keys())




# ==================== INSTANCE GLOBALE ====================

# 🎯 Instance globale partagée par TOUS les scorers
keyword_manager = KeywordManager()


# ==================== FONCTION D'INITIALISATION ====================

def initialize_keyword_manager():
    """
    Force l'initialisation du KeywordManager.
    
    À appeler dans main.py au démarrage de l'API:
    
    ```python
    from src.scoring.core.keyword_manager import initialize_keyword_manager
    initialize_keyword_manager()
    ```
    
    Note: Pas obligatoire car l'initialisation se fait automatiquement
    au premier import, mais permet de contrôler le moment exact.
    """
    global keyword_manager
    if not KeywordManager._initialized:
        keyword_manager = KeywordManager()
        logger.info("✅ KeywordManager initialisé manuellement")
    else:
        logger.info("✅ KeywordManager déjà initialisé")
    return keyword_manager