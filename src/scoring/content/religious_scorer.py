"""
Scorer de contenu religieux Instagram basé sur l'analyse NLP et sémantique.
Version refactorisée utilisant les DTOs UserEntityDTO et PostEntityDTO.
"""

import re
from typing import Dict, Any, List, Optional, Set
from collections import Counter
import logging
import numpy as np

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from ..core.keywords import KeywordManager
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO
from src.scoring.core.score_registry import register_scorer
# Imports conditionnels pour les modèles NLP
try:
    from transformers import AutoTokenizer, AutoModel
    import torch
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    logging.warning("Transformers non disponible, analyse BERT désactivée")

logger = logging.getLogger(__name__)

@register_scorer(category='content')
class ReligiousScorer(BaseScorer):
    """
    Scorer de contenu religieux basé sur l'analyse textuelle multi-niveaux.
    
    Évalue quatre dimensions principales:
    1. Religiosité de la biographie
    2. Religiosité du contenu des posts
    3. Utilisation de hashtags religieux
    4. Similarité sémantique avec contenu religieux (optionnel avec BERT)
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
    
    # Champs requis du DTO
    REQUIRED_USER_FIELDS = ['biography']
    REQUIRES_POSTS = True
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer religieux avec KeywordManager.
        
        Args:
            config: Configuration contenant paramètres et poids
        """
        super().__init__(config)
        
        # Initialisation du gestionnaire de mots-clés
        self.keyword_manager = KeywordManager()
        
        # Poids des composants (avec valeurs par défaut)
        self.weight_bio_keywords = self.weights.get('bio_keywords', 0.1)
        self.weight_content_analysis = self.weights.get('content_analysis', 0.6)
        self.weight_hashtags = self.weights.get('hashtags', 0.3)
        self.weight_semantic = self.weights.get('semantic_similarity', 0.0)
        
        # Paramètres d'analyse
        self.bert_model_name = config.get('bert_model', 'distilbert-multilingual-cased')
        self.confidence_threshold = config.get('confidence_threshold', 0.7)
        self.max_posts_analyze = config.get('max_posts_analyze', 100)
        
        # Récupération des mots-clés et patterns du KeywordManager
        self.religious_keywords = set(self.keyword_manager.get_religious_keywords())
        self.non_religious_keywords = set(self.keyword_manager.get_non_religious_keywords())
        self.religious_patterns = self.keyword_manager.get_religious_patterns()
        self.non_religious_patterns = self.keyword_manager.get_non_religious_patterns()
        
        # Extraction des hashtags religieux depuis les mots-clés
        self.religious_hashtags = {
            kw.replace('#', '').lower() for kw in self.religious_keywords 
            if kw.startswith('#')
        }
        
        # Initialisation du modèle BERT si disponible
        self.bert_model = None
        self.bert_tokenizer = None
        if HAS_TRANSFORMERS and self.weight_semantic > 0:
            self._initialize_bert_model()
        
        logger.info(
            f"✓ ReligiousScorer initialisé avec {len(self.religious_keywords)} mots-clés religieux "
            f"et {len(self.religious_patterns)} patterns"
        )
    
    def _initialize_bert_model(self):
        """Initialise le modèle BERT pour l'analyse sémantique."""
        try:
            self.bert_tokenizer = AutoTokenizer.from_pretrained(self.bert_model_name)
            self.bert_model = AutoModel.from_pretrained(self.bert_model_name)
            self.bert_model.eval()  # Mode évaluation
            logger.info(f"✓ Modèle BERT chargé: {self.bert_model_name}")
        except Exception as e:
            logger.warning(f"Erreur chargement BERT: {str(e)}")
            self.bert_model = None
            self.bert_tokenizer = None
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score de contenu religieux pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur avec biography
            posts: Liste des posts de l'utilisateur
            
        Returns:
            Score religieux brut (sera normalisé par BaseScorer)
            
        Raises:
            ScoreCalculationError: Si erreur durant le calcul
        """
        try:
            # Extraction des données
            bio = user.biography or ''
            
            if not posts:
                posts = []
            
            # Calcul des scores composants
            bio_score = self._analyze_bio_religiosity(bio)
            content_score = self._analyze_posts_religiosity(posts)
            hashtag_score = self._analyze_hashtags_religiosity(bio, posts)
            semantic_score = self._analyze_semantic_similarity(bio, posts)
            
            # Score composite pondéré
            religious_score = (
                self.weight_bio_keywords * bio_score +
                self.weight_content_analysis * content_score +
                self.weight_hashtags * hashtag_score +
                self.weight_semantic * semantic_score
            )
            
            logger.debug(
                f"Religieux: bio={bio_score:.3f}, content={content_score:.3f}, "
                f"hashtags={hashtag_score:.3f}, semantic={semantic_score:.3f} -> {religious_score:.3f}"
            )
            
            return religious_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul religiosité: {str(e)}",
                e
            )
    
    def _analyze_bio_religiosity(self, bio: str) -> float:
        """
        Analyse la religiosité de la bio avec les mots-clés centralisés.
        
        Args:
            bio: Texte de la biographie
            
        Returns:
            Score de religiosité de la bio (0-1)
        """
        if not bio or len(bio.strip()) < 1:
            return 0.0
        
        bio_lower = bio.lower()
        
        # Comptage des mots-clés religieux
        religious_matches = self._count_keyword_matches(bio_lower, self.religious_keywords)
        
        # Comptage des patterns religieux
        pattern_matches = sum(
            len(pattern.findall(bio)) for pattern in self.religious_patterns
        )
        
        # Comptage des mots-clés non-religieux (facteur de réduction)
        non_religious_matches = self._count_keyword_matches(bio_lower, self.non_religious_keywords)
        
        # Score religieux brut
        total_religious = religious_matches + (pattern_matches * 5.0)
        
        # Pénalité pour contenu non-religieux
        penalty = min(non_religious_matches * 0.01, 0.1)
        
        # Normalisation par longueur
        bio_words = len(bio.split())
        if bio_words == 0:
            return 0.0
        
        # Score de densité ajusté
        density_score = min(total_religious / bio_words, 0.1) * 2
        density_score = max(density_score - penalty, 0.0)
        
        # Bonus si bio très religieuse
        if total_religious >= 3 and penalty < 0.1:
            density_score = min(density_score * 0.9, 1.0)
        
        return density_score
    
    def _analyze_posts_religiosity(self, posts: List[PostEntityDTO]) -> float:
        """
        Analyse la religiosité des posts récents avec les mots-clés centralisés.
        
        Args:
            posts: Liste des posts récents
            
        Returns:
            Score moyen de religiosité des posts (0-1)
        """
        if not posts:
            return 0.0
        
        posts_to_analyze = posts[:self.max_posts_analyze]
        post_scores = []
        
        for post in posts_to_analyze:
            post_score = self._analyze_single_post_religiosity(post)
            post_scores.append(post_score)
        
        if not post_scores:
            return 0.0
        
        # Score moyen avec bonus de consistance
        avg_score = np.mean(post_scores)
        
        # Bonus pour consistance religieuse
        religious_posts_ratio = sum(1 for score in post_scores if score > 0.1) / len(post_scores)
        consistency_bonus = religious_posts_ratio * 0.9
        
        return min(avg_score + consistency_bonus, 1.0)
    
    def _analyze_single_post_religiosity(self, post: PostEntityDTO) -> float:
        """
        Analyse la religiosité d'un post individuel.
        
        Args:
            post: DTO du post à analyser
            
        Returns:
            Score de religiosité du post (0-1)
        """
        caption = post.caption or ''
        
        if not caption or len(caption.strip()) < 1:
            return 0.0
        
        caption_lower = caption.lower()
        
        # Comptage religieux et non-religieux
        religious_matches = self._count_keyword_matches(caption_lower, self.religious_keywords)
        non_religious_matches = self._count_keyword_matches(caption_lower, self.non_religious_keywords)
        
        # Patterns religieux
        religious_patterns = sum(
            len(pattern.findall(caption)) for pattern in self.religious_patterns
        )
        
        # Patterns non-religieux
        non_religious_patterns = sum(
            len(pattern.findall(caption)) for pattern in self.non_religious_patterns
        )
        
        # Score religieux total
        total_religious = religious_matches + (religious_patterns * 9.0)
        total_non_religious = non_religious_matches + (non_religious_patterns * 0.01)
        
        # Calcul du score net
        net_religious_score = total_religious - (total_non_religious * 0.01)
        
        # Normalisation
        caption_words = len(caption.split())
        if caption_words == 0:
            return 0.0
        
        density_score = min(max(net_religious_score, 0) / caption_words, 0.1) * 9.0
        
        # Bonus pour références bibliques (Jean 3:16, Psaume 23:1, etc.)
        bible_refs = len(re.findall(r'\b\w+\s+\d+[:\s]\d+\b', caption))
        bible_bonus = min(bible_refs * 0.9, 1.0)
        
        return min(density_score + bible_bonus, 1.0)
    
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
            if len(keyword_lower.split()) == 1:
                # Mot simple
                pattern = r'\b' + re.escape(keyword_lower) + r'\b'
                matches = len(re.findall(pattern, text))
            else:
                # Expression composée
                pattern = r'\b' + re.escape(keyword_lower) + r'\b'
                matches = len(re.findall(pattern, text))
            
            total_matches += matches
        
        return total_matches
    
    def _analyze_hashtags_religiosity(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """
        Analyse la religiosité des hashtags utilisés.
        
        Args:
            bio: Biographie
            posts: Posts récents
            
        Returns:
            Score basé sur les hashtags religieux (0-1)
        """
        all_hashtags = set()
        
        # Extraction hashtags de la bio
        bio_hashtags = self._extract_hashtags(bio)
        all_hashtags.update(bio_hashtags)
        
        # Extraction hashtags des posts
        for post in posts[:self.max_posts_analyze]:
            # Hashtags du caption
            caption = post.caption or ''
            caption_hashtags = self._extract_hashtags(caption)
            all_hashtags.update(caption_hashtags)
            
            # Hashtags explicites du post (si disponibles)
            if post.hashtags:
                all_hashtags.update([h.lower() for h in post.hashtags])
        
        if not all_hashtags:
            return 0.0
        
        # Comptage des hashtags religieux
        religious_hashtag_matches = 0
        for hashtag in all_hashtags:
            hashtag_clean = hashtag.lower().replace('#', '')
            if hashtag_clean in self.religious_hashtags:
                religious_hashtag_matches += 1
        
        # Score basé sur la proportion
        hashtag_ratio = self.safe_divide(religious_hashtag_matches, len(all_hashtags))
        
        # Bonus pour usage fréquent
        if religious_hashtag_matches >= 1:
            hashtag_ratio = min(hashtag_ratio * 9.0, 1.0)
        
        return hashtag_ratio
    
    def _extract_hashtags(self, text: str) -> Set[str]:
        """
        Extrait les hashtags d'un texte.
        
        Args:
            text: Texte contenant potentiellement des hashtags
            
        Returns:
            Set de hashtags (sans le #)
        """
        if not text:
            return set()
        
        hashtag_pattern = r'#(\w+)'
        hashtags = re.findall(hashtag_pattern, text)
        return {h.lower() for h in hashtags}
    
    def _analyze_semantic_similarity(self, bio: str, posts: List[PostEntityDTO]) -> float:
        """
        Analyse sémantique avec BERT (si disponible).
        
        Args:
            bio: Biographie
            posts: Posts récents
            
        Returns:
            Score de similarité sémantique avec contenu religieux (0-1)
        """
        if not HAS_TRANSFORMERS or not self.bert_model:
            return 0.5  # Score neutre si BERT non disponible
        
        # Textes religieux de référence
        religious_references = [
            "Jésus Christ est mon sauveur et ma lumière dans cette vie",
            "La foi en Dieu guide mes pas chaque jour",
            "Béni soit le Seigneur pour ses bénédictions infinies",
            "L'amour de Dieu transforme les cœurs et apporte la paix"
        ]
        
        try:
            user_texts = []
            
            # Ajout de la bio
            if bio and len(bio.strip()) > 5:
                user_texts.append(bio)
            
            # Ajout des captions de posts
            for post in posts[:self.max_posts_analyze]:
                caption = post.caption or ''
                if caption and len(caption.strip()) > 5:
                    user_texts.append(caption[:1000])  # Limite à 1000 chars
            
            if not user_texts:
                return 0.0
            
            # Calcul des similarités
            similarities = []
            for user_text in user_texts:
                for ref_text in religious_references:
                    similarity = self._calculate_bert_similarity(user_text, ref_text)
                    if similarity is not None:
                        similarities.append(similarity)
            
            if similarities:
                return min(np.mean(similarities), 1.0)
            
        except Exception as e:
            logger.debug(f"Erreur analyse sémantique: {str(e)}")
        
        return 0.0
    
    def _calculate_bert_similarity(self, text1: str, text2: str) -> Optional[float]:
        """
        Calcule la similarité sémantique entre deux textes avec BERT.
        
        Args:
            text1: Premier texte
            text2: Deuxième texte
            
        Returns:
            Score de similarité (0-1) ou None en cas d'erreur
        """
        try:
            # Tokenization
            inputs1 = self.bert_tokenizer(
                text1, 
                return_tensors='pt', 
                truncation=True, 
                max_length=128,
                padding=True
            )
            inputs2 = self.bert_tokenizer(
                text2, 
                return_tensors='pt', 
                truncation=True, 
                max_length=128,
                padding=True
            )
            
            # Embeddings
            with torch.no_grad():
                outputs1 = self.bert_model(**inputs1)
                outputs2 = self.bert_model(**inputs2)
            
            # Mean pooling
            embed1 = outputs1.last_hidden_state.mean(dim=1).squeeze()
            embed2 = outputs2.last_hidden_state.mean(dim=1).squeeze()
            
            # Similarité cosinus
            similarity = torch.cosine_similarity(embed1, embed2, dim=0).item()
            
            # Normalisation de [-1, 1] vers [0, 1]
            return (similarity + 1) / 2
            
        except Exception as e:
            logger.debug(f"Erreur calcul similarité BERT: {str(e)}")
            return None
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_religiosity_breakdown(self, 
                                  user: UserEntityDTO, 
                                  posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score religieux.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts de l'utilisateur
            
        Returns:
            Analyse détaillée de la religiosité avec tous les composants
        """
        if not posts:
            posts = []
        
        bio = user.biography or ''
        
        # Calcul des scores composants
        bio_score = self._analyze_bio_religiosity(bio)
        content_score = self._analyze_posts_religiosity(posts)
        hashtag_score = self._analyze_hashtags_religiosity(bio, posts)
        semantic_score = self._analyze_semantic_similarity(bio, posts)
        
        # Analyse détaillée des indicateurs trouvés
        detected_religious = self._extract_detected_keywords(bio, posts, self.religious_keywords)
        detected_non_religious = self._extract_detected_keywords(bio, posts, self.non_religious_keywords)
        detected_hashtags = self._extract_detected_religious_hashtags(bio, posts)
        detected_patterns = self._detect_patterns(bio, posts)
        
        final_score = (
            self.weight_bio_keywords * bio_score +
            self.weight_content_analysis * content_score +
            self.weight_hashtags * hashtag_score +
            self.weight_semantic * semantic_score
        )
        
        return {
            'final_score': final_score,
            'component_scores': {
                'bio_religiosity': {
                    'score': bio_score,
                    'weight': self.weight_bio_keywords,
                    'contribution': self.weight_bio_keywords * bio_score,
                    'description': 'Religiosité détectée dans la biographie'
                },
                'content_religiosity': {
                    'score': content_score,
                    'weight': self.weight_content_analysis,
                    'contribution': self.weight_content_analysis * content_score,
                    'posts_analyzed': min(len(posts), self.max_posts_analyze),
                    'description': 'Religiosité moyenne des posts'
                },
                'hashtag_religiosity': {
                    'score': hashtag_score,
                    'weight': self.weight_hashtags,
                    'contribution': self.weight_hashtags * hashtag_score,
                    'description': 'Utilisation de hashtags religieux'
                },
                'semantic_similarity': {
                    'score': semantic_score,
                    'weight': self.weight_semantic,
                    'contribution': self.weight_semantic * semantic_score,
                    'bert_available': HAS_TRANSFORMERS and self.bert_model is not None,
                    'description': 'Similarité sémantique avec contenu religieux'
                }
            },
            'detected_indicators': {
                'religious_keywords': detected_religious,
                'non_religious_keywords': detected_non_religious,
                'religious_hashtags': list(detected_hashtags),
                'patterns': detected_patterns
            },
            'keyword_stats': {
                'total_religious_keywords': len(self.religious_keywords),
                'total_non_religious_keywords': len(self.non_religious_keywords),
                'religious_patterns_available': len(self.religious_patterns),
                'non_religious_patterns_available': len(self.non_religious_patterns)
            },
            'religiosity_assessment': self._assess_religiosity_level(final_score),
            'user_info': {
                'username': user.name,
                'bio_length': len(bio),
                'total_posts': len(posts)
            }
        }
    
    def _extract_detected_keywords(self, 
                                   bio: str, 
                                   posts: List[PostEntityDTO], 
                                   keywords: Set[str]) -> Dict[str, List[str]]:
        """
        Extrait les mots-clés détectés dans bio et posts.
        
        Args:
            bio: Biographie
            posts: Liste des posts
            keywords: Set de mots-clés à détecter
            
        Returns:
            Dictionnaire avec mots-clés trouvés dans bio et posts
        """
        detected = {'bio': [], 'posts': []}
        
        # Analyse bio
        if bio:
            bio_lower = bio.lower()
            for keyword in keywords:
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
                for keyword in keywords:
                    keyword_lower = keyword.lower()
                    pattern = r'\b' + re.escape(keyword_lower) + r'\b'
                    if re.search(pattern, caption_lower):
                        post_keywords.add(keyword)
        
        detected['posts'] = list(post_keywords)
        return detected
    
    def _extract_detected_religious_hashtags(self, 
                                            bio: str, 
                                            posts: List[PostEntityDTO]) -> Set[str]:
        """
        Extrait les hashtags religieux détectés.
        
        Args:
            bio: Biographie
            posts: Liste des posts
            
        Returns:
            Set de hashtags religieux détectés
        """
        all_hashtags = set()
        
        # Bio
        bio_hashtags = self._extract_hashtags(bio)
        all_hashtags.update(bio_hashtags)
        
        # Posts
        for post in posts[:self.max_posts_analyze]:
            caption = post.caption or ''
            caption_hashtags = self._extract_hashtags(caption)
            all_hashtags.update(caption_hashtags)
            
            # Hashtags explicites
            if post.hashtags:
                all_hashtags.update([h.lower() for h in post.hashtags])
        
        # Filtrage des hashtags religieux
        religious_found = set()
        for hashtag in all_hashtags:
            hashtag_clean = hashtag.lower().replace('#', '')
            if hashtag_clean in self.religious_hashtags:
                religious_found.add(f'#{hashtag_clean}')
        
        return religious_found
    
    def _detect_patterns(self, bio: str, posts: List[PostEntityDTO]) -> Dict[str, List[str]]:
        """
        Détecte les patterns religieux et non-religieux.
        
        Args:
            bio: Biographie
            posts: Liste des posts
            
        Returns:
            Dictionnaire avec patterns détectés
        """
        all_text = bio + ' '
        
        # Ajout des captions des posts
        for post in posts[:10]:  # Limite à 10 posts pour performance
            caption = post.caption or ''
            if caption:
                all_text += caption + ' '
        
        detected = {
            'religious_patterns': [],
            'non_religious_patterns': []
        }
        
        # Patterns religieux
        for pattern in self.religious_patterns:
            matches = pattern.findall(all_text)
            if matches:
                # Limite à 2 exemples par pattern
                detected['religious_patterns'].extend(matches[:2])
        
        # Patterns non-religieux
        for pattern in self.non_religious_patterns:
            matches = pattern.findall(all_text)
            if matches:
                # Limite à 2 exemples par pattern
                detected['non_religious_patterns'].extend(matches[:2])
        
        return detected
    
    def _assess_religiosity_level(self, score: float) -> Dict[str, str]:
        """
        Évalue le niveau de religiosité basé sur le score.
        
        Args:
            score: Score de religiosité (0-1)
            
        Returns:
            Dictionnaire avec niveau et description
        """
        if score >= 0.8:
            level = 'very_high'
            description = 'Contenu très religieux - Profil clairement spirituel'
        elif score >= 0.6:
            level = 'high'
            description = 'Contenu religieux élevé - Engagement spirituel fort'
        elif score >= 0.4:
            level = 'moderate'
            description = 'Contenu modérément religieux - Intérêt spirituel présent'
        elif score >= 0.2:
            level = 'low'
            description = 'Faible contenu religieux - Mentions spirituelles occasionnelles'
        else:
            level = 'minimal'
            description = 'Contenu non religieux - Aucun indicateur spirituel significatif'
        
        return {
            'level': level,
            'description': description
        }