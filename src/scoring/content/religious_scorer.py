"""
Scorer de contenu religieux Instagram basé sur l'analyse NLP et sémantique.

Ce scorer évalue la présence et l'intensité du contenu religieux en analysant:
- Mots-clés religieux dans la bio et les posts
- Hashtags religieux utilisés
- Analyse sémantique avec BERT
- Contexte et sentiment spirituel
"""

import re
from typing import Dict, Any, List, Optional, Set
from collections import Counter
import logging
import numpy as np

from ..core.base_scorer import BaseScorer
from ..core.score_registry import register_scorer

# Imports conditionnels pour les modèles NLP
try:
    from transformers import pipeline, AutoTokenizer, AutoModel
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
    
    Analyse quatre dimensions principales:
    1. Mots-clés religieux dans bio et contenu
    2. Hashtags religieux et spirituels
    3. Analyse sémantique BERT (si disponible)
    4. Contexte et sentiment spirituel
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
    
    REQUIRED_FIELDS = ['bio', 'recent_posts']
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer religieux.
        
        Args:
            config: Configuration contenant mots-clés, hashtags, et paramètres NLP
        """
        super().__init__(config)
        
        # Poids des composants
        self.weight_bio_keywords = self.weights.get('bio_keywords', 0.3)
        self.weight_content_analysis = self.weights.get('content_analysis', 0.4)
        self.weight_hashtags = self.weights.get('hashtags', 0.2)
        self.weight_semantic = self.weights.get('semantic_similarity', 0.1)
        
        # Paramètres d'analyse
        self.params = config.get('parameters', {})
        self.bert_model_name = self.params.get('bert_model', 'distilbert-multilingual-cased')
        self.confidence_threshold = self.params.get('confidence_threshold', 0.7)
        self.max_posts_analyze = self.params.get('max_posts_analyze', 20)
        
        # Chargement des mots-clés religieux
        self.religious_keywords = self._load_religious_keywords(config)
        self.religious_hashtags = set(config.get('hashtags', []))
        
        # Initialisation du modèle BERT si disponible
        self.bert_model = None
        self.bert_tokenizer = None
        if HAS_TRANSFORMERS:
            self._initialize_bert_model()
        
        # Patterns de reconnaissance spirituelle
        self.spiritual_patterns = self._compile_spiritual_patterns()
        
        logger.debug(f"ReligiousScorer initialisé avec {len(self.religious_keywords)} mots-clés")
    
    def _load_religious_keywords(self, config: Dict[str, Any]) -> Dict[str, Set[str]]:
        """Charge les mots-clés religieux par langue."""
        keywords_config = config.get('keywords', {})
        
        # Mots-clés par défaut si non configurés
        default_keywords = {
            'french': {
                'dieu', 'jésus', 'christ', 'évangile', 'foi', 'prière', 'église', 
                'bible', 'spirituel', 'chrétien', 'bénédiction', 'salvation',
                'seigneur', 'saint', 'esprit', 'amour divin', 'grâce', 'paix',
                'témoin', 'serviteur', 'disciples', 'parole', 'vérité', 'lumière',
                'rédemption', 'miséricorde', 'providence', 'céleste', 'éternel'
            },
            'english': {
                'god', 'jesus', 'christ', 'gospel', 'faith', 'prayer', 'church',
                'bible', 'spiritual', 'christian', 'blessing', 'salvation',
                'lord', 'holy', 'spirit', 'divine love', 'grace', 'peace',
                'witness', 'servant', 'disciples', 'word', 'truth', 'light',
                'redemption', 'mercy', 'providence', 'heavenly', 'eternal'
            }
        }
        
        # Fusion avec configuration
        merged_keywords = {}
        for lang, default_words in default_keywords.items():
            config_words = set(keywords_config.get(lang, []))
            merged_keywords[lang] = default_words.union(config_words)
        
        return merged_keywords
    
    def _initialize_bert_model(self):
        """Initialise le modèle BERT pour l'analyse sémantique."""
        try:
            self.bert_tokenizer = AutoTokenizer.from_pretrained(self.bert_model_name)
            self.bert_model = AutoModel.from_pretrained(self.bert_model_name)
            self.bert_model.eval()  # Mode évaluation
            logger.info(f"Modèle BERT chargé: {self.bert_model_name}")
        except Exception as e:
            logger.warning(f"Erreur chargement BERT: {str(e)}")
            self.bert_model = None
            self.bert_tokenizer = None
    
    def _compile_spiritual_patterns(self) -> List[re.Pattern]:
        """Compile les patterns regex pour la détection spirituelle."""
        patterns = [
            # Expressions de louange
            re.compile(r'\b(gloire à|praise|alleluia|hosanna|amen)\b', re.IGNORECASE),
            
            # References bibliques
            re.compile(r'\b\w+\s+\d+[:\s]\d+\b'),  # Jean 3:16, Matthieu 5:3, etc.
            
            # Expressions de foi
            re.compile(r'\b(je crois|i believe|faith in|foi en|confiance en)\b', re.IGNORECASE),
            
            # Appels à la prière
            re.compile(r'\b(priez|pray|prions|prayer)\b', re.IGNORECASE),
            
            # Témoignages spirituels
            re.compile(r'\b(témoignage|testimony|miracle|blessing|bénédiction)\b', re.IGNORECASE)
        ]
        
        return patterns
    
    def calculate(self, user_data: Dict[str, Any]) -> float:
        """
        Calcule le score de contenu religieux pour un utilisateur.
        
        Args:
            user_data: Données utilisateur contenant bio et recent_posts
            
        Returns:
            Score religieux entre 0 et 1
        """
        # Extraction des données textuelles
        bio = self._safe_get(user_data, 'bio', '')
        recent_posts = self._safe_get(user_data, 'recent_posts', [])
        
        # Calcul des scores composants
        bio_score = self._analyze_bio_religiosity(bio)
        content_score = self._analyze_posts_religiosity(recent_posts)
        hashtag_score = self._analyze_hashtags_religiosity(bio, recent_posts)
        semantic_score = self._analyze_semantic_similarity(bio, recent_posts)
        
        # Score composite pondéré
        religious_score = (
            self.weight_bio_keywords * bio_score +
            self.weight_content_analysis * content_score +
            self.weight_hashtags * hashtag_score +
            self.weight_semantic * semantic_score
        )
        
        logger.debug(
            f"Religieux calculé: bio={bio_score:.3f}, content={content_score:.3f}, "
            f"hashtags={hashtag_score:.3f}, semantic={semantic_score:.3f} -> {religious_score:.3f}"
        )
        
        return religious_score
    
    def _analyze_bio_religiosity(self, bio: str) -> float:
        """
        Analyse la religiosité de la bio.
        
        Args:
            bio: Texte de la biographie
            
        Returns:
            Score de religiosité de la bio
        """
        if not bio or len(bio.strip()) < 5:
            return 0.0
        
        bio_lower = bio.lower()
        total_matches = 0
        
        # Comptage des mots-clés par langue
        for lang, keywords in self.religious_keywords.items():
            for keyword in keywords:
                # Recherche de mot complet (évite les faux positifs)
                pattern = r'\b' + re.escape(keyword) + r'\b'
                matches = len(re.findall(pattern, bio_lower))
                total_matches += matches
        
        # Bonus pour patterns spirituels
        pattern_matches = sum(
            len(pattern.findall(bio)) for pattern in self.spiritual_patterns
        )
        total_matches += pattern_matches * 0.5  # Pondération différente
        
        # Normalisation basée sur la longueur de la bio
        bio_words = len(bio.split())
        if bio_words == 0:
            return 0.0
        
        # Score basé sur la densité de mots religieux
        density_score = min(total_matches / bio_words, 0.5) * 2  # Max 50% de densité = score 1.0
        
        # Bonus si bio entièrement dédiée au spirituel
        if total_matches >= 3 and bio_words < 20:
            density_score = min(density_score * 1.5, 1.0)
        
        return density_score
    
    def _analyze_posts_religiosity(self, posts: List[Dict[str, Any]]) -> float:
        """
        Analyse la religiosité des posts récents.
        
        Args:
            posts: Liste des posts récents
            
        Returns:
            Score moyen de religiosité des posts
        """
        if not posts:
            return 0.0
        
        # Limitation du nombre de posts analysés
        posts_to_analyze = posts[:self.max_posts_analyze]
        post_scores = []
        
        for post in posts_to_analyze:
            post_score = self._analyze_single_post_religiosity(post)
            post_scores.append(post_score)
        
        if not post_scores:
            return 0.0
        
        # Score moyen avec bonus pour consistance
        avg_score = np.mean(post_scores)
        
        # Bonus si la majorité des posts ont du contenu religieux
        religious_posts_ratio = sum(1 for score in post_scores if score > 0.3) / len(post_scores)
        consistency_bonus = religious_posts_ratio * 0.2  # Max 20% de bonus
        
        return min(avg_score + consistency_bonus, 1.0)
    
    def _analyze_single_post_religiosity(self, post: Dict[str, Any]) -> float:
        """Analyse la religiosité d'un post individuel."""
        # Extraction du texte du post
        caption = self._extract_post_caption(post)
        
        if not caption or len(caption.strip()) < 10:
            return 0.0
        
        caption_lower = caption.lower()
        total_matches = 0
        
        # Analyse des mots-clés
        for lang, keywords in self.religious_keywords.items():
            for keyword in keywords:
                pattern = r'\b' + re.escape(keyword) + r'\b'
                matches = len(re.findall(pattern, caption_lower))
                total_matches += matches
        
        # Analyse des patterns spirituels
        pattern_matches = sum(
            len(pattern.findall(caption)) for pattern in self.spiritual_patterns
        )
        total_matches += pattern_matches * 0.7
        
        # Normalisation par longueur
        caption_words = len(caption.split())
        if caption_words == 0:
            return 0.0
        
        # Score de densité
        density_score = min(total_matches / caption_words, 0.3) * (1/0.3)  # Max 30% densité
        
        # Bonus pour références bibliques explicites
        bible_refs = len(re.findall(r'\b\w+\s+\d+[:\s]\d+\b', caption))
        bible_bonus = min(bible_refs * 0.3, 0.3)
        
        return min(density_score + bible_bonus, 1.0)
    
    def _extract_post_caption(self, post: Dict[str, Any]) -> str:
        """Extrait le texte d'un post."""
        # Différents formats possibles selon l'API
        caption_fields = ['caption', 'text', 'description']
        
        for field in caption_fields:
            if field in post:
                caption_data = post[field]
                
                # Gestion des formats caption complexes
                if isinstance(caption_data, dict):
                    return caption_data.get('text', '')
                elif isinstance(caption_data, str):
                    return caption_data
        
        return ''
    
    def _analyze_hashtags_religiosity(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """
        Analyse la religiosité des hashtags utilisés.
        
        Args:
            bio: Biographie
            posts: Posts récents
            
        Returns:
            Score basé sur les hashtags religieux
        """
        all_hashtags = set()
        
        # Extraction hashtags de la bio
        bio_hashtags = self._extract_hashtags(bio)
        all_hashtags.update(bio_hashtags)
        
        # Extraction hashtags des posts
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            post_hashtags = self._extract_hashtags(caption)
            all_hashtags.update(post_hashtags)
        
        if not all_hashtags:
            return 0.0
        
        # Comptage des hashtags religieux
        religious_hashtag_matches = 0
        for hashtag in all_hashtags:
            if hashtag.lower() in {tag.lower() for tag in self.religious_hashtags}:
                religious_hashtag_matches += 1
        
        # Score basé sur la proportion de hashtags religieux
        if len(all_hashtags) == 0:
            return 0.0
        
        hashtag_ratio = religious_hashtag_matches / len(all_hashtags)
        
        # Bonus pour utilisation fréquente de hashtags religieux
        if religious_hashtag_matches >= 3:
            hashtag_ratio = min(hashtag_ratio * 1.3, 1.0)
        
        return hashtag_ratio
    
    def _extract_hashtags(self, text: str) -> Set[str]:
        """Extrait les hashtags d'un texte."""
        if not text:
            return set()
        
        hashtag_pattern = r'#(\w+)'
        hashtags = re.findall(hashtag_pattern, text)
        return set(hashtags)
    
    def _analyze_semantic_similarity(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """
        Analyse sémantique avec BERT (si disponible).
        
        Args:
            bio: Biographie
            posts: Posts récents
            
        Returns:
            Score de similarité sémantique avec contenu religieux
        """
        if not HAS_TRANSFORMERS or not self.bert_model:
            return 0.5  # Score neutre si BERT non disponible
        
        # Textes de référence religieux pour comparaison
        religious_references = [
            "Jésus Christ est mon sauveur et ma lumière dans cette vie",
            "La foi en Dieu guide mes pas chaque jour",
            "Béni soit le Seigneur pour ses bénédictions infinies",
            "L'amour de Dieu transforme les cœurs et apporte la paix"
        ]
        
        try:
            # Combinaison du texte utilisateur
            user_texts = []
            if bio:
                user_texts.append(bio)
            
            for post in posts[:5]:  # Limite pour performance
                caption = self._extract_post_caption(post)
                if caption and len(caption) > 20:
                    user_texts.append(caption[:200])  # Limite longueur
            
            if not user_texts:
                return 0.0
            
            # Calcul de similarité moyenne
            similarities = []
            for user_text in user_texts:
                for ref_text in religious_references:
                    similarity = self._calculate_bert_similarity(user_text, ref_text)
                    if similarity is not None:
                        similarities.append(similarity)
            
            if similarities:
                avg_similarity = np.mean(similarities)
                return min(avg_similarity, 1.0)
            
        except Exception as e:
            logger.debug(f"Erreur analyse sémantique: {str(e)}")
        
        return 0.0
    
    def _calculate_bert_similarity(self, text1: str, text2: str) -> Optional[float]:
        """Calcule la similarité sémantique entre deux textes avec BERT."""
        try:
            # Tokenisation
            inputs1 = self.bert_tokenizer(text1, return_tensors='pt', truncate=True, max_length=128)
            inputs2 = self.bert_tokenizer(text2, return_tensors='pt', truncate=True, max_length=128)
            
            # Obtention des embeddings
            with torch.no_grad():
                outputs1 = self.bert_model(**inputs1)
                outputs2 = self.bert_model(**inputs2)
            
            # Moyenne des embeddings des tokens (CLS excluded)
            embed1 = outputs1.last_hidden_state.mean(dim=1).squeeze()
            embed2 = outputs2.last_hidden_state.mean(dim=1).squeeze()
            
            # Similarité cosinus
            similarity = torch.cosine_similarity(embed1, embed2, dim=0).item()
            
            # Normalisation [0, 1]
            return (similarity + 1) / 2
            
        except Exception as e:
            logger.debug(f"Erreur calcul similarité BERT: {str(e)}")
            return None
    
    def get_required_fields(self) -> List[str]:
        """Retourne les champs requis pour ce scorer."""
        return self.REQUIRED_FIELDS
    
    def get_religiosity_breakdown(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score religieux.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Analyse détaillée de la religiosité
        """
        if not self._validate_input_data(user_data):
            return {'error': 'Données insuffisantes pour analyse religieuse'}
        
        bio = self._safe_get(user_data, 'bio', '')
        recent_posts = self._safe_get(user_data, 'recent_posts', [])
        
        # Calcul des scores composants
        bio_score = self._analyze_bio_religiosity(bio)
        content_score = self._analyze_posts_religiosity(recent_posts)
        hashtag_score = self._analyze_hashtags_religiosity(bio, recent_posts)
        semantic_score = self._analyze_semantic_similarity(bio, recent_posts)
        
        # Analyse détaillée des mots-clés trouvés
        detected_keywords = self._extract_detected_keywords(bio, recent_posts)
        detected_hashtags = self._extract_detected_religious_hashtags(bio, recent_posts)
        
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
                    'contribution': self.weight_bio_keywords * bio_score
                },
                'content_religiosity': {
                    'score': content_score,
                    'weight': self.weight_content_analysis,
                    'contribution': self.weight_content_analysis * content_score,
                    'posts_analyzed': min(len(recent_posts), self.max_posts_analyze)
                },
                'hashtag_religiosity': {
                    'score': hashtag_score,
                    'weight': self.weight_hashtags,
                    'contribution': self.weight_hashtags * hashtag_score
                },
                'semantic_similarity': {
                    'score': semantic_score,
                    'weight': self.weight_semantic,
                    'contribution': self.weight_semantic * semantic_score,
                    'bert_available': HAS_TRANSFORMERS and self.bert_model is not None
                }
            },
            'detected_indicators': {
                'religious_keywords': detected_keywords,
                'religious_hashtags': list(detected_hashtags),
                'spiritual_patterns': self._detect_spiritual_patterns(bio, recent_posts)
            },
            'religiosity_assessment': self._assess_religiosity_level(final_score)
        }
    
    def _extract_detected_keywords(self, bio: str, posts: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Extrait les mots-clés religieux détectés."""
        detected = {'bio': [], 'posts': []}
        
        # Analyse bio
        if bio:
            bio_lower = bio.lower()
            for lang, keywords in self.religious_keywords.items():
                for keyword in keywords:
                    pattern = r'\b' + re.escape(keyword) + r'\b'
                    if re.search(pattern, bio_lower):
                        detected['bio'].append(keyword)
        
        # Analyse posts
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if caption:
                caption_lower = caption.lower()
                for lang, keywords in self.religious_keywords.items():
                    for keyword in keywords:
                        pattern = r'\b' + re.escape(keyword) + r'\b'
                        if re.search(pattern, caption_lower):
                            if keyword not in detected['posts']:
                                detected['posts'].append(keyword)
        
        return detected
    
    def _extract_detected_religious_hashtags(self, bio: str, posts: List[Dict[str, Any]]) -> Set[str]:
        """Extrait les hashtags religieux détectés."""
        all_hashtags = set()
        
        # Bio
        bio_hashtags = self._extract_hashtags(bio)
        all_hashtags.update(bio_hashtags)
        
        # Posts
        for post in posts:
            caption = self._extract_post_caption(post)
            post_hashtags = self._extract_hashtags(caption)
            all_hashtags.update(post_hashtags)
        
        # Filtrage des hashtags religieux
        religious_found = set()
        for hashtag in all_hashtags:
            if hashtag.lower() in {tag.lower().replace('#', '') for tag in self.religious_hashtags}:
                religious_found.add(f'#{hashtag}')
        
        return religious_found
    
    def _detect_spiritual_patterns(self, bio: str, posts: List[Dict[str, Any]]) -> List[str]:
        """Détecte les patterns spirituels dans le contenu."""
        all_text = bio + ' '
        
        for post in posts[:10]:
            caption = self._extract_post_caption(post)
            if caption:
                all_text += caption + ' '
        
        detected_patterns = []
        for pattern in self.spiritual_patterns:
            matches = pattern.findall(all_text)
            if matches:
                detected_patterns.extend(matches[:3])  # Max 3 exemples par pattern
        
        return detected_patterns
    
    def _assess_religiosity_level(self, score: float) -> Dict[str, str]:
        """Évalue le niveau de religiosité basé sur le score."""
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