"""
Scorer de détection de profils étudiants Instagram basé sur l'analyse NLP et sémantique.
Version refactorisée utilisant les DTOs UserEntityDTO et PostEntityDTO.
Utilise le KeywordManager centralisé pour identifier les indicateurs d'étudiants.
"""

import re
from typing import Dict, Any, List, Set, Optional
import logging
import numpy as np

from src.scoring.core.score_registry import register_scorer

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from ..core.keywords import KeywordManager
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

logger = logging.getLogger(__name__)

@register_scorer(category='demographie')
class StudentScorer(BaseScorer):
    """
    Scorer de détection de profils étudiants basé sur l'analyse textuelle multi-niveaux.
    
    Évalue trois dimensions principales:
    1. Indicateurs étudiants dans la biographie
    2. Contenu académique dans les posts
    3. Patterns linguistiques typiques des étudiants
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
    
    # Champs requis du DTO
    REQUIRED_USER_FIELDS = ['biography', 'name']
    REQUIRES_POSTS = True
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer étudiant avec KeywordManager.
        
        Args:
            config: Configuration contenant paramètres et poids
        """
        super().__init__(config)
        
        # Initialisation du gestionnaire de mots-clés
        self.keyword_manager = KeywordManager()
        
        # Poids des composants
        self.weight_bio_keywords = self.weights.get('bio_keywords', 0.35)
        self.weight_content_analysis = self.weights.get('content_analysis', 0.45)
        self.weight_patterns = self.weights.get('patterns', 0.20)
        
        # Paramètres d'analyse
        self.params = config.get('parameters', {})
        self.confidence_threshold = self.params.get('confidence_threshold', 0.6)
        self.max_posts_analyze = self.params.get('max_posts_analyze', 50)
        
        # Récupération des mots-clés et patterns du KeywordManager
        self.student_keywords = set(self.keyword_manager.get_student_keywords())
        self.student_patterns = self.keyword_manager.get_student_patterns()
        
        # Mots-clés d'âge typique étudiant (18-30 ans)
        self.age_indicators = {
            '18', '19', '20', '21', '22', '23', '24', '25', '26', '27', '28', '29', '30',
            'ans', 'years old', 'yo'
        }
        
        logger.info(
            f"✓ StudentScorer initialisé avec {len(self.student_keywords)} mots-clés étudiants "
            f"et {len(self.student_patterns)} patterns"
        )
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score de probabilité qu'un utilisateur soit étudiant.
        
        Args:
            user: DTO de l'utilisateur avec biography et name
            posts: Liste des posts de l'utilisateur
            
        Returns:
            Score étudiant brut (sera normalisé par BaseScorer)
            
        Raises:
            ScoreCalculationError: Si erreur durant le calcul
        """
        try:
            # Extraction des données
            bio = user.biography or ''
            username = user.name or ''
            
            if not posts:
                posts = []
            
            # Calcul des scores composants
            bio_score = self._analyze_bio_student_indicators(bio, username)
            content_score = self._analyze_posts_student_indicators(posts)
            pattern_score = self._analyze_student_patterns(bio, posts)
            
            # Score composite pondéré
            student_score = (
                self.weight_bio_keywords * bio_score +
                self.weight_content_analysis * content_score +
                self.weight_patterns * pattern_score
            )
            
            logger.debug(
                f"Étudiant: bio={bio_score:.3f}, content={content_score:.3f}, "
                f"patterns={pattern_score:.3f} -> {student_score:.3f}"
            )
            
            return student_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul probabilité étudiant: {str(e)}",
                e
            )
    
    def _analyze_bio_student_indicators(self, bio: str, username: str) -> float:
        """
        Analyse la bio pour détecter des indicateurs d'étudiant.
        
        Args:
            bio: Texte de la biographie
            username: Nom d'utilisateur
            
        Returns:
            Score de probabilité étudiant basé sur la bio (0-1)
        """
        if not bio or len(bio.strip()) < 1:
            return 0.0
        
        bio_lower = bio.lower()
        username_lower = username.lower()
        
        # Comptage des mots-clés étudiants
        student_matches = self._count_keyword_matches(bio_lower, self.student_keywords)
        
        # Détection d'indicateurs d'âge
        age_matches = self._detect_age_indicators(bio)
        
        # Détection de diplômes/niveaux d'études dans la bio
        degree_indicators = self._detect_degree_indicators(bio_lower)
        
        # Détection d'établissements éducatifs
        institution_matches = self._detect_institutions(bio_lower)
        
        # Bonus pour username typique étudiant
        username_bonus = 0.0
        if any(kw in username_lower for kw in ['student', 'etudiant', 'univ', 'fac']):
            username_bonus = 0.15
        
        # Calcul du score
        total_indicators = (
            student_matches * 1.0 +
            age_matches * 0.5 +
            degree_indicators * 2.0 +
            institution_matches * 1.5
        )
        
        # Normalisation
        bio_words = len(bio.split())
        if bio_words == 0:
            return 0.0
        
        density_score = min(total_indicators / max(bio_words, 5), 1.0)
        
        # Bonus pour bio explicitement étudiante
        if student_matches >= 2 or degree_indicators >= 1:
            density_score = min(density_score * 1.3, 1.0)
        
        final_score = min(density_score + username_bonus, 1.0)
        
        return final_score
    
    def _analyze_posts_student_indicators(self, posts: List[PostEntityDTO]) -> float:
        """
        Analyse les posts pour détecter des indicateurs d'étudiant.
        
        Args:
            posts: Liste des posts récents
            
        Returns:
            Score moyen de probabilité étudiant basé sur les posts (0-1)
        """
        if not posts:
            return 0.0
        
        posts_to_analyze = posts[:self.max_posts_analyze]
        post_scores = []
        
        for post in posts_to_analyze:
            post_score = self._analyze_single_post_student_indicators(post)
            post_scores.append(post_score)
        
        if not post_scores:
            return 0.0
        
        # Score moyen avec bonus de consistance
        avg_score = np.mean(post_scores)
        
        # Bonus pour consistance de contenu étudiant
        student_posts_ratio = sum(1 for score in post_scores if score > 0.15) / len(post_scores)
        consistency_bonus = student_posts_ratio * 0.25
        
        return min(avg_score + consistency_bonus, 1.0)
    
    def _analyze_single_post_student_indicators(self, post: PostEntityDTO) -> float:
        """
        Analyse un post individuel pour détecter des indicateurs d'étudiant.
        
        Args:
            post: DTO du post à analyser
            
        Returns:
            Score de probabilité étudiant pour ce post (0-1)
        """
        caption = post.caption or ''
        
        if not caption or len(caption.strip()) < 1:
            return 0.0
        
        caption_lower = caption.lower()
        
        # Comptage des mots-clés étudiants
        student_matches = self._count_keyword_matches(caption_lower, self.student_keywords)
        
        # Détection de mentions de cours, examens, campus
        academic_contexts = self._detect_academic_contexts(caption_lower)
        
        # Hashtags étudiants
        student_hashtags = self._count_student_hashtags(caption, post.hashtags)
        
        # Score total
        total_indicators = (
            student_matches * 1.0 +
            academic_contexts * 1.5 +
            student_hashtags * 0.8
        )
        
        # Normalisation
        caption_words = len(caption.split())
        if caption_words == 0:
            return 0.0
        
        density_score = min(total_indicators / max(caption_words, 10), 1.0)
        
        return density_score
    
    def _analyze_student_patterns(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """
        Analyse les patterns linguistiques typiques des étudiants.
        
        Args:
            bio: Biographie
            posts: Posts récents
            
        Returns:
            Score basé sur les patterns détectés (0-1)
        """
        all_text = bio + ' '
        
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            if caption:
                all_text += caption + ' '
        
        if not all_text.strip():
            return 0.0
        
        # Comptage des patterns étudiants
        pattern_matches = 0
        detected_patterns = []
        
        for pattern in self.student_patterns:
            matches = pattern.findall(all_text)
            if matches:
                pattern_matches += len(matches)
                detected_patterns.extend(matches[:2])
        
        # Normalisation
        text_length = len(all_text.split())
        if text_length == 0:
            return 0.0
        
        pattern_score = min((pattern_matches * 2.0) / max(text_length, 20), 1.0)
        
        # Bonus pour diversité des patterns
        if len(detected_patterns) >= 3:
            pattern_score = min(pattern_score * 1.2, 1.0)
        
        return pattern_score
    
    def _count_keyword_matches(self, text: str, keywords: Set[str]) -> int:
        """
        Compte les occurrences de mots-clés dans un texte.
        
        Args:
            text: Texte à analyser (en minuscules)
            keywords: Set de mots-clés à rechercher
            
        Returns:
            Nombre total de correspondances
        """
        total_matches = 0
        
        for keyword in keywords:
            keyword_lower = keyword.lower()
            
            # Recherche de mot complet pour éviter les faux positifs
            if ' ' in keyword_lower:
                # Expression composée
                pattern = r'\b' + re.escape(keyword_lower) + r'\b'
            else:
                # Mot simple
                pattern = r'\b' + re.escape(keyword_lower) + r'\b'
            
            matches = len(re.findall(pattern, text))
            total_matches += matches
        
        return total_matches
    
    def _detect_age_indicators(self, bio: str) -> int:
        """
        Détecte les indicateurs d'âge typiques d'étudiants dans la bio.
        
        Args:
            bio: Biographie
            
        Returns:
            Nombre d'indicateurs d'âge étudiant détectés
        """
        if not bio:
            return 0
        
        bio_lower = bio.lower()
        age_count = 0
        
        # Patterns d'âge
        age_patterns = [
            r'\b(\d{2})\s*(ans|years?\s+old|yo)\b',
            r'\b(18|19|20|21|22|23|24|25|26|27|28|29|30)\b'
        ]
        
        for pattern in age_patterns:
            matches = re.findall(pattern, bio_lower)
            if matches:
                # Vérifier si l'âge est dans la tranche étudiante
                for match in matches:
                    age_str = match[0] if isinstance(match, tuple) else match
                    try:
                        age = int(age_str)
                        if 18 <= age <= 30:
                            age_count += 1
                    except (ValueError, IndexError):
                        continue
        
        return age_count
    
    def _detect_degree_indicators(self, text: str) -> int:
        """
        Détecte les mentions de diplômes ou niveaux d'études.
        
        Args:
            text: Texte à analyser
            
        Returns:
            Nombre de mentions de diplômes
        """
        degree_keywords = [
            'licence', 'bachelor', 'master', 'm1', 'm2', 'doctorat', 'phd',
            'bts', 'but', 'iut', 'l1', 'l2', 'l3', 'ingénieur',
            'première année', 'deuxième année', 'troisième année',
            'first year', 'second year', 'third year'
        ]
        
        count = 0
        for keyword in degree_keywords:
            pattern = r'\b' + re.escape(keyword) + r'\b'
            if re.search(pattern, text):
                count += 1
        
        return count
    
    def _detect_institutions(self, text: str) -> int:
        """
        Détecte les mentions d'établissements éducatifs.
        
        Args:
            text: Texte à analyser
            
        Returns:
            Nombre de mentions d'institutions
        """
        institution_keywords = [
            'université', 'university', 'fac', 'faculté', 'campus',
            'école', 'school', 'institut', 'college'
        ]
        
        count = 0
        for keyword in institution_keywords:
            pattern = r'\b' + re.escape(keyword) + r'\b'
            if re.search(pattern, text):
                count += 1
        
        return count
    
    def _detect_academic_contexts(self, text: str) -> int:
        """
        Détecte les contextes académiques (cours, examens, etc.).
        
        Args:
            text: Texte à analyser
            
        Returns:
            Nombre de contextes académiques détectés
        """
        academic_contexts = [
            'cours', 'class', 'exam', 'examen', 'partiel', 'td', 'tp',
            'révision', 'study', 'campus', 'fac', 'université', 'university',
            'amphi', 'bibliothèque', 'library', 'prof', 'teacher'
        ]
        
        count = 0
        for context in academic_contexts:
            pattern = r'\b' + re.escape(context) + r'\b'
            matches = len(re.findall(pattern, text))
            count += matches
        
        return count
    
    def _count_student_hashtags(self, caption: str, hashtags: Optional[List[str]] = None) -> int:
        """
        Compte les hashtags typiques d'étudiants.
        
        Args:
            caption: Texte du caption
            hashtags: Liste explicite de hashtags (optionnel)
            
        Returns:
            Nombre de hashtags étudiants détectés
        """
        student_hashtags = {
            'student', 'etudiant', 'studentlife', 'vieetudiante',
            'university', 'universite', 'college', 'campus',
            'exam', 'examen', 'study', 'studying', 'revision',
            'studygram', 'studyhard', 'studentproblems'
        }
        
        count = 0
        
        # Vérifier dans le caption
        if caption:
            caption_lower = caption.lower()
            for hashtag in student_hashtags:
                # Chercher avec et sans #
                if f'#{hashtag}' in caption_lower or f' {hashtag} ' in caption_lower:
                    count += 1
        
        # Vérifier dans la liste de hashtags explicites
        if hashtags:
            for hashtag in hashtags:
                hashtag_clean = hashtag.lower().replace('#', '')
                if hashtag_clean in student_hashtags:
                    count += 1
        
        return count
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_student_breakdown(self, 
                             user: UserEntityDTO, 
                             posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score étudiant.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts de l'utilisateur
            
        Returns:
            Analyse détaillée de la probabilité d'être étudiant
        """
        if not posts:
            posts = []
        
        bio = user.biography or ''
        username = user.name or ''
        
        # Calcul des scores composants
        bio_score = self._analyze_bio_student_indicators(bio, username)
        content_score = self._analyze_posts_student_indicators(posts)
        pattern_score = self._analyze_student_patterns(bio, posts)
        
        # Score final
        final_score = (
            self.weight_bio_keywords * bio_score +
            self.weight_content_analysis * content_score +
            self.weight_patterns * pattern_score
        )
        
        # Analyse détaillée des indicateurs trouvés
        detected_keywords = self._extract_detected_student_keywords(bio, posts)
        detected_patterns = self._extract_detected_student_patterns(bio, posts)
        academic_indicators = self._extract_academic_indicators(bio, posts)
        
        return {
            'final_score': final_score,
            'component_scores': {
                'bio_analysis': {
                    'score': bio_score,
                    'weight': self.weight_bio_keywords,
                    'contribution': self.weight_bio_keywords * bio_score,
                    'description': 'Analyse de la biographie pour indicateurs étudiants'
                },
                'content_analysis': {
                    'score': content_score,
                    'weight': self.weight_content_analysis,
                    'contribution': self.weight_content_analysis * content_score,
                    'posts_analyzed': min(len(posts), self.max_posts_analyze),
                    'description': 'Analyse du contenu académique dans les posts'
                },
                'pattern_analysis': {
                    'score': pattern_score,
                    'weight': self.weight_patterns,
                    'contribution': self.weight_patterns * pattern_score,
                    'description': 'Analyse des patterns linguistiques étudiants'
                }
            },
            'detected_indicators': {
                'student_keywords': detected_keywords,
                'student_patterns': detected_patterns[:10],  # Limiter pour lisibilité
                'academic_contexts': academic_indicators
            },
            'keyword_stats': {
                'total_student_keywords': len(self.student_keywords),
                'student_patterns_available': len(self.student_patterns)
            },
            'probability_assessment': self._assess_student_probability(final_score),
            'user_info': {
                'username': username,
                'bio_length': len(bio),
                'total_posts': len(posts)
            }
        }
    
    def _extract_detected_student_keywords(self, 
                                          bio: str, 
                                          posts: List[PostEntityDTO]) -> Dict[str, List[str]]:
        """
        Extrait les mots-clés étudiants détectés dans bio et posts.
        
        Args:
            bio: Biographie
            posts: Liste des posts
            
        Returns:
            Dictionnaire avec mots-clés trouvés dans bio et posts
        """
        detected = {'bio': [], 'posts': []}
        
        # Analyse bio
        if bio:
            bio_lower = bio.lower()
            for keyword in self.student_keywords:
                keyword_lower = keyword.lower()
                pattern = r'\b' + re.escape(keyword_lower) + r'\b'
                if re.search(pattern, bio_lower):
                    detected['bio'].append(keyword)
        
        # Analyse posts
        post_keywords = set()
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            if caption:
                caption_lower = caption.lower()
                for keyword in self.student_keywords:
                    keyword_lower = keyword.lower()
                    pattern = r'\b' + re.escape(keyword_lower) + r'\b'
                    if re.search(pattern, caption_lower):
                        post_keywords.add(keyword)
        
        detected['posts'] = list(post_keywords)[:20]  # Limiter
        return detected
    
    def _extract_detected_student_patterns(self, 
                                          bio: str, 
                                          posts: List[PostEntityDTO]) -> List[str]:
        """
        Extrait les patterns étudiants détectés.
        
        Args:
            bio: Biographie
            posts: Liste des posts
            
        Returns:
            Liste des patterns détectés
        """
        all_text = bio + ' '
        
        for post in posts[:10]:  # Limiter pour performance
            caption = post.caption or ''
            if caption:
                all_text += caption + ' '
        
        detected_patterns = []
        
        for pattern in self.student_patterns:
            matches = pattern.findall(all_text)
            if matches:
                detected_patterns.extend([str(m) for m in matches[:2]])
        
        return detected_patterns
    
    def _extract_academic_indicators(self, 
                                    bio: str, 
                                    posts: List[PostEntityDTO]) -> Dict[str, Any]:
        """
        Extrait les indicateurs académiques spécifiques.
        
        Args:
            bio: Biographie
            posts: Liste des posts
            
        Returns:
            Dictionnaire des indicateurs académiques
        """
        all_text = bio + ' '
        
        for post in posts[:20]:
            caption = post.caption or ''
            if caption:
                all_text += caption + ' '
        
        all_text_lower = all_text.lower()
        
        indicators = {
            'degrees_mentioned': self._detect_degree_indicators(all_text_lower),
            'institutions_mentioned': self._detect_institutions(all_text_lower),
            'age_range_detected': self._detect_age_indicators(bio) > 0,
            'academic_contexts': self._detect_academic_contexts(all_text_lower)
        }
        
        return indicators
    
    def _assess_student_probability(self, score: float) -> Dict[str, str]:
        """
        Évalue la probabilité qu'un utilisateur soit étudiant basé sur le score.
        
        Args:
            score: Score étudiant (0-1)
            
        Returns:
            Dictionnaire avec niveau et description
        """
        if score >= 0.75:
            level = 'very_high'
            description = 'Très forte probabilité - Profil clairement étudiant'
        elif score >= 0.60:
            level = 'high'
            description = 'Forte probabilité - Nombreux indicateurs d\'étudiant'
        elif score >= 0.40:
            level = 'moderate'
            description = 'Probabilité modérée - Quelques indicateurs d\'étudiant'
        elif score >= 0.20:
            level = 'low'
            description = 'Faible probabilité - Peu d\'indicateurs d\'étudiant'
        else:
            level = 'minimal'
            description = 'Très faible probabilité - Profil non étudiant'
        
        return {
            'level': level,
            'description': description
        }