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
    
    def _preprocess_text_for_matching(self, text: str) -> str:
        """
        🔧 Preprocessing pour détecter les mots étudiants collés.
        
        Transformations :
        - "BigData_EngineeringSchool" → "BigData Engineering School"
        - "StudentLife" → "Student Life"
        - "user-university-name" → "user university name"
        """
        if not text:
            return ''
        
        # 1. Remplace underscores, tirets, points par espaces
        text = re.sub(r'[_\-\.]+', ' ', text)
        
        # 2. Sépare CamelCase (StudentLife → Student Life)
        text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
        
        # 3. Sépare mots étudiants collés (top 50 mots les plus courants)
        common_student_words = sorted(
            list(self.student_keywords)[:50],
            key=len,
            reverse=True
        )
        
        text_lower = text.lower()
        for word in common_student_words:
            word = word.strip()
            if len(word) < 3:  # Ignore mots trop courts
                continue
            
            # Pattern : [mot][studentword] → [mot] [studentword]
            pattern = re.compile(r'(\w+)(' + re.escape(word) + r')', re.IGNORECASE)
            text = pattern.sub(r'\1 \2', text)
            
            # Pattern inverse : [studentword][mot] → [studentword] [mot]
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
        """
        Calcule le score de probabilité qu'un utilisateur soit étudiant.
        """
        try:
            logger.info(f"📚 Calcul étudiant pour {user.id}")
            
            # ✅ FIX: Séparation pour bonus spécifiques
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
                    f"Étudiant: Analyse de '{user.id}' "
                    f"(username: '{username_raw}', name: '{name_raw}')"
                )
            
            # Calcul des scores composants
            bio_score = self._analyze_bio_student_indicators(combined_text, username_processed)
            content_score = self._analyze_posts_student_indicators(posts)
            pattern_score = self._analyze_student_patterns(combined_text, posts)
            
            # ✅ NOUVEAUX BONUS pour sources fiables
            username_bonus = 0.0
            name_bonus = 0.0
            
            # Bonus USERNAME (source ultra-fiable)
            username_student_score = self._calculate_text_student_score(username_processed)
            if username_student_score > 0.3:
                username_bonus = min(username_student_score * 0.3, 0.30)
                logger.debug(
                    f"✓ BONUS USERNAME: '{username_raw}' → score={username_student_score:.2f}, "
                    f"bonus={username_bonus:.2f}"
                )
            
            # Bonus NAME/Display Name (source très fiable)
            name_student_score = self._calculate_text_student_score(name_processed)
            if name_student_score > 0.3:
                name_bonus = min(name_student_score * 0.25, 0.25)
                logger.debug(
                    f"✓ BONUS NAME: '{name_raw}' → score={name_student_score:.2f}, "
                    f"bonus={name_bonus:.2f}"
                )
            
            # Appliquer les bonus au score bio
            total_bonus = username_bonus + name_bonus
            bio_score = min(bio_score + total_bonus, 1.0)
            
            # ✅ RENORMALISATION ADAPTATIVE DES POIDS
            has_posts = len(posts) > 0
            has_bio = combined_text and len(combined_text.strip()) > 5
            
            if not has_posts and has_bio:
                # Cas 1: Seulement bio disponible → 100% bio
                effective_weights = {
                    'bio': 1.0,
                    'content': 0.0,
                    'patterns': 0.0
                }
                logger.debug("Renormalisation: bio seule (pas de posts)")
                
            elif has_posts and not has_bio:
                # Cas 2: Seulement posts disponibles → redistribution
                total_remaining = self.weight_content_analysis + self.weight_patterns
                effective_weights = {
                    'bio': 0.0,
                    'content': self.weight_content_analysis / total_remaining,
                    'patterns': self.weight_patterns / total_remaining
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
                    'patterns': self.weight_patterns
                }
            
            # Score composite pondéré avec poids effectifs
            student_score = (
                effective_weights['bio'] * bio_score +
                effective_weights['content'] * content_score +
                effective_weights['patterns'] * pattern_score
            )
            
            logger.debug(
                f"Score étudiant: {student_score:.3f} "
                f"(bio={bio_score:.2f}×{effective_weights['bio']:.2f} "
                f"[username_bonus={username_bonus:.2f}, name_bonus={name_bonus:.2f}], "
                f"content={content_score:.2f}×{effective_weights['content']:.2f}, "
                f"patterns={pattern_score:.2f}×{effective_weights['patterns']:.2f})"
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
    
    
    def _calculate_text_student_score(self, text: str) -> float:
        """
        Calcule rapidement le score étudiant d'un texte court (username, name).
        
        Args:
            text: Texte preprocessé
            
        Returns:
            Score étudiant (0-1)
        """
        if not text or len(text.strip()) < 2:
            return 0.0
        
        text_lower = text.lower()
        text_words = set(text_lower.split())
        
        # Comptage mots-clés étudiants
        keyword_matches = 0
        
        for keyword in self.student_keywords:
            kw_lower = keyword.lower()
            if len(kw_lower) > 0:
                # Match complet pour mots simples
                if len(kw_lower.split()) == 1:
                    if kw_lower in text_words:
                        keyword_matches += 1
                else:
                    # Match substring pour expressions
                    if kw_lower in text_lower:
                        keyword_matches += 2  # Bonus pour expressions complètes
        
        # Comptage patterns étudiants
        pattern_matches = sum(
            len(p.findall(text_lower)) for p in self.student_patterns
        )
        
        # Score total
        total_student = keyword_matches + (pattern_matches * 2.0)
        
        # Normalisation par longueur
        text_words_count = len(text_lower.split())
        if text_words_count == 0:
            return 0.0
        
        # Densité
        density_score = min(total_student / text_words_count, 1.0)
        
        # Bonus si très dense
        if density_score > 0.5:
            density_score = min(density_score * 1.2, 1.0)
        
        return density_score
    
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