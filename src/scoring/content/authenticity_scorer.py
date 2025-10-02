"""
Scorer d'authenticité du contenu Instagram basé sur l'analyse comportementale et stylistique.

Ce scorer évalue l'authenticité du contenu en analysant:
- Cohérence entre profil et contenu publié
- Détection de contenu sponsorisé vs organique
- Patterns de comportement naturel vs artificiel
- Personnalité authentique dans les textes
- Régularité et spontanéité des publications
"""

import re
from typing import Dict, Any, List, Optional, Set, Tuple
from collections import Counter, defaultdict
import logging
import numpy as np
from datetime import datetime, timedelta

from ..core.base_scorer import BaseScorer
from ..core.score_registry import register_scorer

logger = logging.getLogger(__name__)


@register_scorer(category='content')
class AuthenticityScorer(BaseScorer):
    """
    Scorer d'authenticité basé sur l'analyse comportementale et stylistique.
    
    Évalue cinq dimensions principales:
    1. Cohérence profil-contenu (alignement entre bio et posts)
    2. Organicité vs commercialisation (détection contenu sponsorisé)
    3. Naturalité comportementale (patterns humains vs bots)
    4. Personnalité authentique (voix unique et consistante)
    5. Spontanéité temporelle (rythme de publication naturel)
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
    
    #REQUIRED_FIELDS = ['bio', 'recent_posts', 'follower_count', 'following_count']
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer d'authenticité.
        
        Args:
            config: Configuration contenant poids et paramètres d'analyse
        """
        super().__init__(config)
        
        # Poids des composants
        self.weight_profile_consistency = self.weights.get('profile_consistency', 0.25)
        self.weight_organic_content = self.weights.get('organic_content', 0.3)
        self.weight_behavioral_naturalness = self.weights.get('behavioral_naturalness', 0.2)
        self.weight_authentic_personality = self.weights.get('authentic_personality', 0.15)
        self.weight_temporal_spontaneity = self.weights.get('temporal_spontaneity', 0.1)
        
        # Paramètres d'analyse
        self.params = config.get('parameters', {})
        self.max_posts_analyze = self.params.get('max_posts_analyze', 30)
        self.bot_threshold = self.params.get('bot_threshold', 0.7)
        self.commercial_threshold = self.params.get('commercial_threshold', 0.6)
        self.min_posts_for_analysis = self.params.get('min_posts_for_analysis', 5)
        
        # Initialisation des patterns de détection
        self._initialize_authenticity_patterns()
        
        logger.debug("AuthenticityScorer initialisé")
    
    def _initialize_authenticity_patterns(self):
        """Initialise les patterns pour la détection d'authenticité."""
        
        # Patterns de contenu sponsorisé/commercial
        self.commercial_patterns = [
            # Mentions explicites
            re.compile(r'\b(sponsorisé|sponsored|pub|ad|partenariat|partnership)\b', re.IGNORECASE),
            re.compile(r'\b(promo|promotion|discount|réduction|offre)\b', re.IGNORECASE),
            re.compile(r'\b(code\s+promo|promo\s+code|discount\s+code)\b', re.IGNORECASE),
            
            # Appels à l'achat
            re.compile(r'\b(acheter|buy|shop|commande|order|purchase)\b', re.IGNORECASE),
            re.compile(r'\b(lien\s+en\s+bio|link\s+in\s+bio|swipe\s+up)\b', re.IGNORECASE),
            re.compile(r'\b(disponible\s+sur|available\s+at|shop\s+now)\b', re.IGNORECASE),
            
            # Hashtags commerciaux
            re.compile(r'#(ad|pub|sponsored|promo|affiliate|collab)', re.IGNORECASE),
            
            # Language de marketing
            re.compile(r'\b(révolutionnaire|revolutionary|innovation|breakthrough)\b', re.IGNORECASE),
            re.compile(r'\b(garantie|guarantee|résultats|results|efficace|effective)\b', re.IGNORECASE)
        ]
        
        # Patterns de contenu automatisé/bot
        self.bot_patterns = [
            # Répétitions mécaniques
            re.compile(r'(.{10,50})\1{2,}'),  # Répétition de segments
            re.compile(r'\b(follow\s+for\s+follow|f4f|l4l|like\s+for\s+like)\b', re.IGNORECASE),
            
            # Templates génériques
            re.compile(r'\b(good\s+morning|bonjour)\s+(everyone|tous)', re.IGNORECASE),
            re.compile(r'\b(have\s+a\s+great\s+day|bonne\s+journée)\b', re.IGNORECASE),
            re.compile(r'\b(thanks\s+for\s+following|merci\s+de\s+me\s+suivre)\b', re.IGNORECASE),
            
            # Emojis excessifs (pattern approximatif)
            re.compile(r'[\u{1F600}-\u{1F64F}][\u{1F600}-\u{1F64F}][\u{1F600}-\u{1F64F}]+'),
            
            # Hashtags excessifs
            re.compile(r'(#\w+\s*){10,}')  # Plus de 10 hashtags consécutifs
        ]
        
        # Indicators d'authenticité personnelle
        self.personal_authenticity_indicators = [
            # Expressions personnelles
            re.compile(r'\b(je\s+pense|i\s+think|mon\s+opinion|my\s+opinion)\b', re.IGNORECASE),
            re.compile(r'\b(pour\s+moi|for\s+me|à\s+mon\s+avis|in\s+my\s+view)\b', re.IGNORECASE),
            re.compile(r'\b(j\'ai\s+vécu|i\s+experienced|ma\s+vie|my\s+life)\b', re.IGNORECASE),
            
            # Émotions authentiques
            re.compile(r'\b(ému|touché|moved|grateful|reconnaissant)\b', re.IGNORECASE),
            re.compile(r'\b(fier|proud|heureux|happy|triste|sad)\b', re.IGNORECASE),
            
            # Détails personnels
            re.compile(r'\b(ma\s+famille|my\s+family|mes\s+enfants|my\s+kids)\b', re.IGNORECASE),
            re.compile(r'\b(chez\s+moi|at\s+home|mon\s+travail|my\s+work)\b', re.IGNORECASE),
        ]
        
        # Vocabulary naturel vs artificiel
        self.natural_language_indicators = {
            'contractions': [
                r'\b(j\'ai|j\'étais|c\'est|n\'est|don\'t|can\'t|won\'t)\b',
                r'\b(I\'m|you\'re|we\'re|they\'re|I\'ve|you\'ve)\b'
            ],
            'informal_expressions': [
                r'\b(ouais|yeah|genre|like|vraiment|really|super|awesome)\b',
                r'\b(du coup|so|alors|well|bon|good|ok|okay)\b'
            ],
            'hesitations': [
                r'\b(euh|um|hmm|well|bon|enfin|actually)\b'
            ]
        }
        
        # Patterns temporels suspects
        self.suspicious_temporal_patterns = {
            'too_regular': 'Publications à intervalles trop réguliers',
            'night_posting': 'Publications fréquentes la nuit',
            'burst_posting': 'Rafales de publications',
            'no_variance': 'Aucune variation dans les horaires'
        }
    
    def calculate(self, user_data: Dict[str, Any], user_posts:List[Dict[str,Any]]) -> float:
        """
        Calcule le score d'authenticité pour un utilisateur.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Score d'authenticité entre 0 et 1
        """

        # Tentative d'extraction depuis la structure JSON complète d'abord
        user_json = self._safe_get(user_data, 'json', {})
        
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            bio = self._safe_get(user_info, 'biography', '')    
            follower_count = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)
            following_count = self._safe_get(user_info, 'edge_follow', {}).get('count', 0)
            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            bio = self._safe_get(user_data, 'bio', '')
            following_count = self._safe_get(user_data, 'followers_count', 0)
            following_count = self._safe_get(user_data, 'following_count', 0)
      
            
            logger.debug("Utilisation des champs directs (JSON non disponible)")
        

        # Extraction des données
        recent_posts = user_posts if user_posts else []
      
        
        if len(recent_posts) < self.min_posts_for_analysis:
            logger.warning(f"Pas assez de posts pour analyse authenticité: {len(recent_posts)}")
            return 0.5  # Score neutre
        
        # Calcul des scores composants
        profile_consistency = self._analyze_profile_consistency(bio, recent_posts)
        organic_content = self._analyze_organic_content(bio, recent_posts)
        behavioral_naturalness = self._analyze_behavioral_naturalness(
            recent_posts, follower_count, following_count
        )
        authentic_personality = self._analyze_authentic_personality(bio, recent_posts)
        temporal_spontaneity = self._analyze_temporal_spontaneity(recent_posts)
        
        # Score composite pondéré
        authenticity_score = (
            self.weight_profile_consistency * profile_consistency +
            self.weight_organic_content * organic_content +
            self.weight_behavioral_naturalness * behavioral_naturalness +
            self.weight_authentic_personality * authentic_personality +
            self.weight_temporal_spontaneity * temporal_spontaneity
        )
        
        logger.debug(
            f"Authenticité calculée: profile={profile_consistency:.3f}, "
            f"organic={organic_content:.3f}, behavioral={behavioral_naturalness:.3f}, "
            f"personality={authentic_personality:.3f}, temporal={temporal_spontaneity:.3f} "
            f"-> {authenticity_score:.3f}"
        )
        
        return authenticity_score
    
    def _analyze_profile_consistency(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """Analyse la cohérence entre profil et contenu."""
        if not bio:
            return 0.5  # Score neutre si pas de bio
        
        # Extraction des thèmes/intérêts de la bio
        bio_themes = self._extract_profile_themes(bio)
        bio_tone = self._analyze_text_tone(bio)
        
        # Analyse des posts pour cohérence
        posts_consistency_scores = []
        
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if not caption:
                continue
            
            # Cohérence thématique
            post_themes = self._extract_profile_themes(caption)
            theme_overlap = len(bio_themes.intersection(post_themes))
            theme_consistency = theme_overlap / max(len(bio_themes), 1) if bio_themes else 0
            
            # Cohérence de ton
            post_tone = self._analyze_text_tone(caption)
            tone_consistency = self._calculate_tone_similarity(bio_tone, post_tone)
            
            # Score de cohérence pour ce post
            post_consistency = (theme_consistency * 0.6 + tone_consistency * 0.4)
            posts_consistency_scores.append(post_consistency)
        
        if not posts_consistency_scores:
            return 0.5
        
        # Score moyen avec bonus pour consistance élevée
        avg_consistency = np.mean(posts_consistency_scores)
        consistency_variance = np.var(posts_consistency_scores)
        
        # Bonus si cohérence stable (faible variance)
        stability_bonus = max(0, 1.0 - consistency_variance * 2)
        
        final_score = min(avg_consistency + stability_bonus * 0.2, 1.0)
        return final_score
    
    def _analyze_organic_content(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """Analyse le caractère organique vs commercial du contenu."""
        commercial_indicators = 0
        total_content_pieces = 0
        
        # Analyse de la bio
        if bio:
            total_content_pieces += 1
            for pattern in self.commercial_patterns:
                if pattern.search(bio):
                    commercial_indicators += 1
                    break  # Un seul indicateur par contenu
        
        # Analyse des posts
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if not caption or len(caption.strip()) < 10:
                continue
            
            total_content_pieces += 1
            post_commercial_score = 0
            
            # Détection patterns commerciaux
            for pattern in self.commercial_patterns:
                if pattern.search(caption):
                    post_commercial_score += 1
            
            # Analyse du contexte commercial
            commercial_context = self._analyze_commercial_context(caption, post)
            post_commercial_score += commercial_context
            
            # Si score commercial élevé pour ce post
            if post_commercial_score >= 2:
                commercial_indicators += 1
        
        if total_content_pieces == 0:
            return 0.5
        
        # Calcul du score d'organicité
        commercial_ratio = commercial_indicators / total_content_pieces
        organic_score = 1.0 - min(commercial_ratio, 1.0)
        
        # Pénalité supplémentaire si trop commercial
        if commercial_ratio > self.commercial_threshold:
            penalty = (commercial_ratio - self.commercial_threshold) * 0.5
            organic_score = max(0, organic_score - penalty)
        
        return organic_score
    
    def _analyze_behavioral_naturalness(self, posts: List[Dict[str, Any]], 
                                      follower_count: int, following_count: int) -> float:
        """Analyse le caractère naturel du comportement."""
        naturalness_score = 1.0
        
        # 1. Analyse des patterns de bot dans le contenu
        bot_indicators = self._detect_bot_patterns(posts)
        naturalness_score -= min(bot_indicators * 0.3, 0.6)
        
        # 2. Analyse du ratio followers/following
        if follower_count > 0 and following_count > 0:
            ratio_naturalness = self._analyze_follow_ratio_naturalness(
                follower_count, following_count
            )
            naturalness_score = (naturalness_score * 0.7 + ratio_naturalness * 0.3)
        
        # 3. Variabilité dans le contenu (humains sont inconstants)
        content_variability = self._analyze_content_variability(posts)
        naturalness_score = (naturalness_score * 0.8 + content_variability * 0.2)
        
        # 4. Erreurs humaines naturelles (typos, imperfections)
        human_imperfections = self._detect_human_imperfections(posts)
        naturalness_score += min(human_imperfections * 0.1, 0.2)
        
        return max(0.0, min(1.0, naturalness_score))
    
    def _analyze_authentic_personality(self, bio: str, posts: List[Dict[str, Any]]) -> float:
        """Analyse l'authenticité de la personnalité exprimée."""
        personality_indicators = []
        
        all_texts = []
        if bio:
            all_texts.append(bio)
        
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if caption and len(caption.strip()) > 20:
                all_texts.append(caption)
        
        if not all_texts:
            return 0.5
        
        for text in all_texts:
            text_authenticity = 0.0
            
            # 1. Expressions personnelles authentiques
            for pattern in self.personal_authenticity_indicators:
                if pattern.search(text):
                    text_authenticity += 0.15
            
            # 2. Language naturel (contractions, expressions informelles)
            for category, patterns in self.natural_language_indicators.items():
                for pattern in patterns:
                    if re.search(pattern, text, re.IGNORECASE):
                        text_authenticity += 0.1
                        break
            
            # 3. Vulnérabilité et authenticité émotionnelle
            vulnerability_score = self._detect_vulnerability_indicators(text)
            text_authenticity += vulnerability_score * 0.3
            
            # 4. Détails spécifiques vs généralités
            specificity_score = self._analyze_content_specificity(text)
            text_authenticity += specificity_score * 0.2
            
            personality_indicators.append(min(text_authenticity, 1.0))
        
        # Score moyen avec bonus pour consistance
        if not personality_indicators:
            return 0.5
        
        avg_personality = np.mean(personality_indicators)
        
        # Bonus si personnalité consistante mais pas identique
        variance = np.var(personality_indicators)
        optimal_variance = 0.1  # Un peu de variation est naturelle
        consistency_bonus = 1.0 - min(abs(variance - optimal_variance) / optimal_variance, 0.5)
        
        return min(avg_personality * 0.8 + consistency_bonus * 0.2, 1.0)
    

    def _extract_post_timestamp(self, post: Dict[str, Any]) -> Optional[datetime]:
        """Extrait le timestamp d'un post."""
        timestamp_fields = [
            "posted_at",
            "created_at",
            ("json", "taken_at"),
            ("json", "caption", "created_at")
        ]
        
        for field in timestamp_fields:
            try:
                # Gestion des champs imbriqués
                if isinstance(field, tuple):
                    value = post
                    for f in field:
                        if isinstance(value, dict):
                            value = value.get(f)
                        else:
                            value = None
                            break
                else:
                    value = post.get(field)

                if not value:
                    continue

                # Si c'est déjà un datetime
                if isinstance(value, datetime):
                    return value

                # Si c'est un timestamp int/float
                if isinstance(value, (int, float)):
                    # Conversion des millisecondes en secondes si nécessaire
                    if value > 1e10:
                        value = value / 1000
                    return datetime.fromtimestamp(value)

                # Si c'est une chaîne de caractères
                if isinstance(value, str):
                    # Essai ISO avec timezone
                    try:
                        return datetime.fromisoformat(value.replace("Z", "+00:00"))
                    except ValueError:
                        pass

                    # Autres formats courants
                    for fmt in [
                        "%Y-%m-%d %H:%M:%S.%f",  # microsecondes
                        "%Y-%m-%d %H:%M:%S",
                        "%Y-%m-%dT%H:%M:%S"
                    ]:
                        try:
                            return datetime.strptime(value, fmt)
                        except ValueError:
                            continue

            except Exception as e:
                logger.debug(f"Erreur parsing timestamp pour '{field}': {e}")

        logger.debug(f"Aucun timestamp trouvé pour le post {post.get('post_id')}")
        return None



    def _analyze_temporal_spontaneity(self, posts: List[Dict[str, Any]]) -> float:
        """Analyse la spontanéité temporelle des publications Instagram."""
        
        if len(posts) < 3:
            return 0.5

        # Extraction robuste des timestamps avec la même logique que _extract_post_timestamp
        timestamps: List[datetime] = []
        for post in posts:
            ts = self._extract_post_timestamp(post) 
            if ts:
                timestamps.append(ts)

        if len(timestamps) < 3:
            return 0.5  # Pas assez de données temporelles fiables

        # Tri chronologique
        timestamps.sort()
        spontaneity_score = 1.0

        # 1. Régularité des intervalles
        intervals = [(timestamps[i+1] - timestamps[i]).total_seconds()
                    for i in range(len(timestamps)-1)]

        if len(intervals) > 1:
            interval_variance = np.var(intervals)
            interval_mean = np.mean(intervals)

            if interval_mean > 0:
                regularity_coefficient = interval_variance / (interval_mean ** 2)

                if regularity_coefficient < 0.1:  # Trop régulier
                    spontaneity_score -= 0.4
                elif regularity_coefficient > 10:  # Trop aléatoire
                    spontaneity_score -= 0.2

        # 2. Activité nocturne (2h–5h du matin)
        night_posts = sum(1 for ts in timestamps if 2 <= ts.hour <= 5)
        night_ratio = night_posts / len(timestamps)
        if night_ratio > 0.3:
            spontaneity_score -= night_ratio * 0.3

        # 3. Rafales de posts
        burst_penalty = self._detect_burst_posting(timestamps)
        spontaneity_score -= burst_penalty

        # 4. Variation dans les jours de la semaine
        weekday_distribution = self._analyze_weekday_distribution(timestamps)
        spontaneity_score += weekday_distribution * 0.2

        return max(0.0, min(1.0, spontaneity_score))

    
    def _extract_profile_themes(self, text: str) -> Set[str]:
        """Extrait les thèmes d'un texte de profil."""
        if not text:
            return set()
        
        theme_keywords = {
            'photography': r'\b(photo|photographie|photographer|appareil|camera)\b',
            'travel': r'\b(voyage|travel|trip|aventure|explorer|discover)\b',
            'food': r'\b(cuisine|food|restaurant|chef|cooking|manger)\b',
            'fitness': r'\b(fitness|sport|gym|training|musculation|yoga)\b',
            'fashion': r'\b(mode|fashion|style|look|outfit|clothes)\b',
            'art': r'\b(art|artistique|créatif|design|painting|drawing)\b',
            'music': r'\b(musique|music|musician|chant|guitar|piano)\b',
            'business': r'\b(business|entrepreneur|company|startup|work)\b',
            'family': r'\b(famille|family|kids|enfants|parents|maman|papa)\b',
            'lifestyle': r'\b(lifestyle|vie|life|quotidien|daily|routine)\b'
        }
        
        text_lower = text.lower()
        detected_themes = set()
        
        for theme, pattern in theme_keywords.items():
            if re.search(pattern, text_lower):
                detected_themes.add(theme)
        
        return detected_themes
    
    def _analyze_text_tone(self, text: str) -> Dict[str, float]:
        """Analyse le ton d'un texte."""
        if not text:
            return {'formal': 0.0, 'casual': 0.0, 'enthusiastic': 0.0, 'professional': 0.0}
        
        text_lower = text.lower()
        tone_scores = {}
        
        # Indicateurs de ton formel
        formal_indicators = [
            r'\b(veuillez|s\'il\s+vous\s+plaît|cordialement|respectueusement)\b',
            r'\b(please|thank\s+you|sincerely|respectfully)\b',
            r'\b(nous|vous|monsieur|madame|mr|mrs|ms)\b'
        ]
        formal_score = sum(1 for pattern in formal_indicators if re.search(pattern, text_lower))
        tone_scores['formal'] = min(formal_score / 3, 1.0)
        
        # Indicateurs de ton décontracté
        casual_indicators = [
            r'\b(salut|hey|yo|ouais|yeah|super|cool)\b',
            r'\b(genre|like|vraiment|really|trop|so)\b',
            r'[!]{2,}|\b(lol|mdr|haha)\b'
        ]
        casual_score = sum(1 for pattern in casual_indicators if re.search(pattern, text_lower))
        tone_scores['casual'] = min(casual_score / 3, 1.0)
        
        # Indicateurs d'enthousiasme
        enthusiasm_indicators = [
            r'[!]{1,}',
            r'\b(incroyable|amazing|fantastique|awesome|génial|great)\b',
            r'\b(j\'adore|i\s+love|passionné|passionate|excité|excited)\b'
        ]
        enthusiasm_score = sum(1 for pattern in enthusiasm_indicators if re.search(pattern, text_lower))
        tone_scores['enthusiastic'] = min(enthusiasm_score / 3, 1.0)
        
        # Indicateurs professionnels
        professional_indicators = [
            r'\b(projet|project|travail|work|équipe|team|objectif|goal)\b',
            r'\b(résultat|result|efficace|efficient|qualité|quality)\b',
            r'\b(expérience|experience|compétence|skill|expertise)\b'
        ]
        professional_score = sum(1 for pattern in professional_indicators if re.search(pattern, text_lower))
        tone_scores['professional'] = min(professional_score / 3, 1.0)
        
        return tone_scores
    
    def _calculate_tone_similarity(self, tone1: Dict[str, float], tone2: Dict[str, float]) -> float:
        """Calcule la similarité entre deux tons."""
        if not tone1 or not tone2:
            return 0.5
        
        similarities = []
        for tone_type in tone1.keys():
            if tone_type in tone2:
                # Similarité basée sur la différence absolue
                diff = abs(tone1[tone_type] - tone2[tone_type])
                similarity = 1.0 - diff
                similarities.append(similarity)
        
        return np.mean(similarities) if similarities else 0.5
    
    def _analyze_commercial_context(self, caption: str, post: Dict[str, Any]) -> float:
        """Analyse le contexte commercial d'un post."""
        commercial_score = 0.0
        
        # Présence d'URL/liens
        if re.search(r'https?://|www\.|\.[a-z]{2,3}/', caption):
            commercial_score += 0.5
        
        # Mentions de marques/produits
        brand_mentions = len(re.findall(r'@\w+', caption))
        if brand_mentions > 2:
            commercial_score += 0.3
        
        # Hashtags commerciaux
        hashtags = re.findall(r'#\w+', caption)
        commercial_hashtags = sum(1 for tag in hashtags 
                                 if any(pattern.search(tag) for pattern in self.commercial_patterns))
        if commercial_hashtags > 0:
            commercial_score += min(commercial_hashtags * 0.2, 0.4)
        
        # Language de vente/marketing
        sales_language = [
            r'\b(nouveau|new|latest|dernier|exclusif|exclusive)\b',
            r'\b(limité|limited|unique|spécial|special)\b',
            r'\b(offre|offer|deal|occasion|opportunity)\b'
        ]
        
        sales_count = sum(1 for pattern in sales_language 
                         if re.search(pattern, caption, re.IGNORECASE))
        commercial_score += min(sales_count * 0.15, 0.3)
        
        return min(commercial_score, 1.0)
    
    def _detect_bot_patterns(self, posts: List[Dict[str, Any]]) -> float:
        """Détecte les patterns de comportement automatisé."""
        bot_indicators = 0.0
        total_posts = 0
        
        for post in posts[:self.max_posts_analyze]:
            caption = self._extract_post_caption(post)
            if not caption:
                continue
            
            total_posts += 1
            post_bot_score = 0
            
            # Détection patterns de bot
            for pattern in self.bot_patterns:
                if pattern.search(caption):
                    post_bot_score += 1
            
            # Hashtags excessifs
            hashtag_count = len(re.findall(r'#\w+', caption))
            if hashtag_count > 15:
                post_bot_score += 1
            
            # Contenu générique/template
            generic_score = self._detect_generic_content(caption)
            post_bot_score += generic_score
            
            if post_bot_score >= 2:
                bot_indicators += 1
        
        if total_posts == 0:
            return 0.0
        
        return bot_indicators / total_posts
    
    def _analyze_follow_ratio_naturalness(self, followers: int, following: int) -> float:
        """Analyse le caractère naturel du ratio followers/following."""
        if followers == 0 and following == 0:
            return 0.5
        
        ratio = followers / max(following, 1)
        
        # Ratios naturels selon la taille du compte
        if followers < 1000:
            # Petits comptes: ratio équilibré normal
            if 0.1 <= ratio <= 10:
                return 1.0
            elif 0.01 <= ratio <= 100:
                return 0.7
            else:
                return 0.3
        elif followers < 10000:
            # Comptes moyens: peut avoir plus de followers
            if 0.5 <= ratio <= 50:
                return 1.0
            elif 0.05 <= ratio <= 200:
                return 0.8
            else:
                return 0.4
        else:
            # Grands comptes: ratio élevé acceptable
            if ratio >= 1:
                return 1.0
            elif ratio >= 0.1:
                return 0.8
            else:
                return 0.5
    
    def _analyze_content_variability(self, posts: List[Dict[str, Any]]) -> float:
        """Analyse la variabilité naturelle du contenu."""
        if len(posts) < 5:
            return 0.5
        
        captions = []
        for post in posts:
            caption = self._extract_post_caption(post)
            if caption and len(caption.strip()) > 10:
                captions.append(caption)
        
        if len(captions) < 3:
            return 0.5
        
        variability_scores = []
        
        # 1. Variabilité de longueur
        lengths = [len(caption.split()) for caption in captions]
        length_variance = np.var(lengths) / max(np.mean(lengths), 1)
        variability_scores.append(min(length_variance, 1.0))
        
        # 2. Variabilité lexicale
        all_words = set()
        caption_word_sets = []
        for caption in captions:
            words = set(re.findall(r'\b\w{3,}\b', caption.lower()))
            caption_word_sets.append(words)
            all_words.update(words)
        
        if all_words:
            overlap_scores = []
            for i in range(len(caption_word_sets)):
                for j in range(i + 1, len(caption_word_sets)):
                    overlap = len(caption_word_sets[i].intersection(caption_word_sets[j]))
                    union = len(caption_word_sets[i].union(caption_word_sets[j]))
                    if union > 0:
                        overlap_scores.append(1.0 - overlap / union)
            
            if overlap_scores:
                variability_scores.append(np.mean(overlap_scores))
        
        # 3. Variabilité de structure
        structure_scores = []
        for caption in captions:
            questions = len(re.findall(r'\?', caption))
            exclamations = len(re.findall(r'!', caption))
            hashtags = len(re.findall(r'#\w+', caption))
            structure_scores.append((questions, exclamations, hashtags))
        
        if len(structure_scores) > 1:
            structure_variance = np.var([sum(scores) for scores in structure_scores])
            variability_scores.append(min(structure_variance / 10, 1.0))
        
        return np.mean(variability_scores) if variability_scores else 0.5
    
    def _detect_human_imperfections(self, posts: List[Dict[str, Any]]) -> float:
        """Détecte les imperfections humaines naturelles."""
        imperfection_indicators = 0
        total_posts = 0
        
        for post in posts:
            caption = self._extract_post_caption(post)
            if not caption or len(caption.strip()) < 20:
                continue
            
            total_posts += 1
            
            # Typos courantes (patterns simplifiés)
            typo_patterns = [
                r'\bsa\b.*\bplace\b',  # "sa place" au lieu de "à sa place"
                r'\ba\b.*\bsa\b.*\bplace\b',  # Correction possible
                r'\bteh\b|\bthing\b',  # Typos anglais courants
                r'\w{3,}\w\1+',  # Lettres doublées par erreur
            ]
            
            for pattern in typo_patterns:
                if re.search(pattern, caption):
                    imperfection_indicators += 0.5
                    break
            
            # Hésitations et corrections
            hesitation_patterns = [
                r'\b(euh|um|hmm|well|enfin)\b',
                r'\b(actually|en\s+fait|correction)\b',
                r'\*[^*]+\*',  # Corrections entre astérisques
            ]
            
            for pattern in hesitation_patterns:
                if re.search(pattern, caption, re.IGNORECASE):
                    imperfection_indicators += 0.3
                    break
            
            # Ponctuation imparfaite mais naturelle
            if re.search(r'\.{2,}|[,;]\s*[,;]', caption):
                imperfection_indicators += 0.2
        
        if total_posts == 0:
            return 0.0
        
        return min(imperfection_indicators / total_posts, 1.0)
    
    def _detect_vulnerability_indicators(self, text: str) -> float:
        """Détecte les indicateurs de vulnérabilité/authenticité émotionnelle."""
        vulnerability_score = 0.0
        
        vulnerability_patterns = [
            # Admissions de difficultés
            r'\b(difficile|hard|struggle|challenging|pas\s+facile)\b',
            r'\b(j\'ai\s+du\s+mal|i\s+struggle|c\'est\s+compliqué)\b',
            
            # Émotions vulnérables
            r'\b(nerveux|nervous|anxieux|anxious|inquiet|worried)\b',
            r'\b(triste|sad|déçu|disappointed|frustré|frustrated)\b',
            
            # Partage personnel
            r'\b(j\'avoue|i\s+admit|je\s+dois\s+dire|i\s+must\s+say)\b',
            r'\b(honnêtement|honestly|sincèrement|sincerely)\b',
            
            # Incertitudes
            r'\b(peut-être|maybe|je\s+ne\s+sais\s+pas|i\s+don\'t\s+know)\b',
            r'\b(j\'espère|i\s+hope|on\s+verra|we\'ll\s+see)\b'
        ]
        
        for pattern in vulnerability_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                vulnerability_score += 0.2
        
        return min(vulnerability_score, 1.0)
    
    def _analyze_content_specificity(self, text: str) -> float:
        """Analyse la spécificité du contenu vs généralités."""
        specificity_score = 0.0
        
        # Détails spécifiques (noms, lieux, dates, nombres)
        specific_patterns = [
            r'\b[A-Z][a-z]+\b',  # Noms propres
            r'\b\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}\b',  # Dates
            r'\b\d+[hkm]?\b',  # Nombres avec unités
            r'\b(hier|aujourd\'hui|demain|lundi|mardi|yesterday|today|tomorrow|monday)\b'
        ]
        
        for pattern in specific_patterns:
            matches = len(re.findall(pattern, text))
            specificity_score += min(matches * 0.1, 0.3)
        
        # Pénalité pour généralités excessives
        generic_patterns = [
            r'\b(toujours|always|jamais|never|tout\s+le\s+monde|everyone)\b',
            r'\b(parfait|perfect|incroyable|amazing|fantastique|fantastic)\b'
        ]
        
        generic_count = 0
        for pattern in generic_patterns:
            generic_count += len(re.findall(pattern, text, re.IGNORECASE))
        
        if generic_count > 3:
            specificity_score -= 0.2
        
        return max(0.0, min(specificity_score, 1.0))
    
    def _detect_burst_posting(self, timestamps: List[datetime]) -> float:
        """Détecte les rafales de publications."""
        if len(timestamps) < 4:
            return 0.0
        
        burst_penalty = 0.0
        
        # Recherche de rafales (3+ posts en moins d'une heure)
        for i in range(len(timestamps) - 2):
            time_window = timestamps[i + 2] - timestamps[i]
            if time_window.total_seconds() < 3600:  # 1 heure
                burst_penalty += 0.1
        
        # Recherche de mega-rafales (5+ posts en moins de 3 heures)
        for i in range(len(timestamps) - 4):
            time_window = timestamps[i + 4] - timestamps[i]
            if time_window.total_seconds() < 10800:  # 3 heures
                burst_penalty += 0.2
        
        return min(burst_penalty, 0.5)
    
    def _analyze_weekday_distribution(self, timestamps: List[datetime]) -> float:
        """Analyse la distribution sur les jours de la semaine."""
        if len(timestamps) < 7:
            return 0.5
        
        weekday_counts = [0] * 7  # Lundi=0, Dimanche=6
        
        for timestamp in timestamps:
            weekday = timestamp.weekday()
            weekday_counts[weekday] += 1
        
        # Calcul de l'uniformité de la distribution
        total_posts = len(timestamps)
        expected_per_day = total_posts / 7
        
        variance = np.var(weekday_counts)
        uniformity = 1.0 - min(variance / (expected_per_day ** 2), 1.0)
        
        # Une distribution parfaitement uniforme est suspecte
        # Une distribution avec variation naturelle est meilleure
        if uniformity > 0.9:
            return 0.7  # Trop uniforme
        elif uniformity < 0.3:
            return 0.6  # Trop concentrée
        else:
            return uniformity
    
    def _detect_generic_content(self, text: str) -> float:
        """Détecte le contenu générique/template."""
        generic_score = 0.0
        
        # Templates de greeting/motivation
        generic_templates = [
            r'\b(good\s+morning\s+beautiful\s+people|bonjour\s+tout\s+le\s+monde)\b',
            r'\b(have\s+a\s+great\s+day|bonne\s+journée\s+à\s+tous)\b',
            r'\b(motivation\s+monday|manic\s+monday|wisdom\s+wednesday)\b',
            r'\b(throwback\s+thursday|flashback\s+friday|weekend\s+vibes)\b'
        ]
        
        for pattern in generic_templates:
            if re.search(pattern, text, re.IGNORECASE):
                generic_score += 0.3
        
        # Phrases motivationnelles génériques
        motivational_cliches = [
            r'\b(follow\s+your\s+dreams|suivez\s+vos\s+rêves)\b',
            r'\b(believe\s+in\s+yourself|croyez\s+en\s+vous)\b',
            r'\b(never\s+give\s+up|n\'abandonnez\s+jamais)\b',
            r'\b(be\s+yourself|soyez\s+vous-même)\b'
        ]
        
        for pattern in motivational_cliches:
            if re.search(pattern, text, re.IGNORECASE):
                generic_score += 0.2
        
        return min(generic_score, 1.0)
    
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
    
    
    def get_authenticity_breakdown(self, user_data: Dict[str, Any], user_posts:List[Dict[str,Any]]) -> Dict[str, Any]:
        """
        Fournit une analyse détaillée du score d'authenticité.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Analyse détaillée de l'authenticité
        """
        
        
        # Tentative d'extraction depuis la structure JSON complète d'abord
        user_json = self._safe_get(user_data, 'json', {})
        
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            bio = self._safe_get(user_info, 'biography', '')    
            follower_count = self._safe_get(user_info, 'edge_followed_by', {}).get('count', 0)
            following_count = self._safe_get(user_info, 'edge_follow', {}).get('count', 0)
            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            bio = self._safe_get(user_data, 'bio', '')
            following_count = self._safe_get(user_data, 'followers_count', 0)
            following_count = self._safe_get(user_data, 'following_count', 0)
      
            
            logger.debug("Utilisation des champs directs (JSON non disponible)")
        

        # Extraction des données
        recent_posts = user_posts if user_posts else []
        
        # Calcul des scores composants
        profile_consistency = self._analyze_profile_consistency(bio, recent_posts)
        organic_content = self._analyze_organic_content(bio, recent_posts)
        behavioral_naturalness = self._analyze_behavioral_naturalness(
            recent_posts, follower_count, following_count
        )
        authentic_personality = self._analyze_authentic_personality(bio, recent_posts)
        temporal_spontaneity = self._analyze_temporal_spontaneity(recent_posts)
        
        final_score = (
            self.weight_profile_consistency * profile_consistency +
            self.weight_organic_content * organic_content +
            self.weight_behavioral_naturalness * behavioral_naturalness +
            self.weight_authentic_personality * authentic_personality +
            self.weight_temporal_spontaneity * temporal_spontaneity
        )
        
        # Détection des indicateurs spécifiques
        commercial_indicators = self._count_commercial_indicators(bio, recent_posts)
        bot_indicators = self._count_bot_indicators(recent_posts)
        authenticity_indicators = self._count_authenticity_indicators(bio, recent_posts)
        
        return {
            'final_score': final_score,
            'component_scores': {
                'profile_consistency': {
                    'score': profile_consistency,
                    'weight': self.weight_profile_consistency,
                    'contribution': self.weight_profile_consistency * profile_consistency,
                    'description': 'Cohérence entre profil et contenu publié'
                },
                'organic_content': {
                    'score': organic_content,
                    'weight': self.weight_organic_content,
                    'contribution': self.weight_organic_content * organic_content,
                    'description': 'Caractère organique vs commercial du contenu'
                },
                'behavioral_naturalness': {
                    'score': behavioral_naturalness,
                    'weight': self.weight_behavioral_naturalness,
                    'contribution': self.weight_behavioral_naturalness * behavioral_naturalness,
                    'description': 'Naturalité du comportement vs patterns automatisés'
                },
                'authentic_personality': {
                    'score': authentic_personality,
                    'weight': self.weight_authentic_personality,
                    'contribution': self.weight_authentic_personality * authentic_personality,
                    'description': 'Expression authentique de la personnalité'
                },
                'temporal_spontaneity': {
                    'score': temporal_spontaneity,
                    'weight': self.weight_temporal_spontaneity,
                    'contribution': self.weight_temporal_spontaneity * temporal_spontaneity,
                    'description': 'Spontanéité et naturalité temporelle'
                }
            },
            'detected_indicators': {
                'commercial_patterns': commercial_indicators,
                'bot_patterns': bot_indicators,
                'authenticity_markers': authenticity_indicators,
                'follow_ratio': {
                    'followers': follower_count,
                    'following': following_count,
                    'ratio': follower_count / max(following_count, 1)
                }
            },
            'analysis_summary': {
                'total_posts_analyzed': min(len(recent_posts), self.max_posts_analyze),
                'posts_with_timestamps': sum(1 for post in recent_posts 
                                           if 'timestamp' in post or 'created_at' in post),
                'bio_analyzed': bool(bio)
            },
            'authenticity_assessment': self._assess_authenticity_level(final_score),
            'recommendations': self._generate_authenticity_recommendations(
                profile_consistency, organic_content, behavioral_naturalness,
                authentic_personality, temporal_spontaneity
            )
        }
    
    def _count_commercial_indicators(self, bio: str, posts: List[Dict[str, Any]]) -> Dict[str, int]:
        """Compte les indicateurs commerciaux détectés."""
        indicators = {
            'sponsored_content': 0,
            'promotional_language': 0,
            'call_to_action': 0,
            'commercial_hashtags': 0,
            'brand_mentions': 0
        }
        
        all_texts = [bio] if bio else []
        all_texts.extend([self._extract_post_caption(post) for post in posts])
        
        for text in all_texts:
            if not text:
                continue
            
            # Contenu sponsorisé
            if any(pattern.search(text) for pattern in self.commercial_patterns[:3]):
                indicators['sponsored_content'] += 1
            
            # Language promotionnel
            if re.search(r'\b(promo|discount|offer|deal|special)\b', text, re.IGNORECASE):
                indicators['promotional_language'] += 1
            
            # Appels à l'action
            if re.search(r'\b(buy|shop|click|swipe|link)\b', text, re.IGNORECASE):
                indicators['call_to_action'] += 1
            
            # Hashtags commerciaux
            hashtags = re.findall(r'#\w+', text)
            commercial_hashtags = sum(1 for tag in hashtags 
                                    if re.search(r'(ad|promo|shop|sale)', tag, re.IGNORECASE))
            indicators['commercial_hashtags'] += commercial_hashtags
            
            # Mentions de marques
            indicators['brand_mentions'] += len(re.findall(r'@\w+', text))
        
        return indicators
    
    def _count_bot_indicators(self, posts: List[Dict[str, Any]]) -> Dict[str, int]:
        """Compte les indicateurs de comportement automatisé."""
        indicators = {
            'repetitive_patterns': 0,
            'excessive_hashtags': 0,
            'generic_content': 0,
            'unnatural_timing': 0
        }
        
        for post in posts:
            caption = self._extract_post_caption(post)
            if not caption:
                continue
            
            # Patterns répétitifs
            if any(pattern.search(caption) for pattern in self.bot_patterns):
                indicators['repetitive_patterns'] += 1
            
            # Hashtags excessifs
            hashtag_count = len(re.findall(r'#\w+', caption))
            if hashtag_count > 15:
                indicators['excessive_hashtags'] += 1
            
            # Contenu générique
            if self._detect_generic_content(caption) > 0.5:
                indicators['generic_content'] += 1
        
        return indicators
    
    def _count_authenticity_indicators(self, bio: str, posts: List[Dict[str, Any]]) -> Dict[str, int]:
        """Compte les indicateurs d'authenticité."""
        indicators = {
            'personal_expressions': 0,
            'vulnerability_markers': 0,
            'natural_language': 0,
            'specific_details': 0,
            'emotional_authenticity': 0
        }
        
        all_texts = [bio] if bio else []
        all_texts.extend([self._extract_post_caption(post) for post in posts])
        
        for text in all_texts:
            if not text:
                continue
            
            # Expressions personnelles
            if any(pattern.search(text) for pattern in self.personal_authenticity_indicators):
                indicators['personal_expressions'] += 1
            
            # Marqueurs de vulnérabilité
            if self._detect_vulnerability_indicators(text) > 0.3:
                indicators['vulnerability_markers'] += 1
            
            # Language naturel
            natural_count = 0
            for category, patterns in self.natural_language_indicators.items():
                for pattern in patterns:
                    if re.search(pattern, text, re.IGNORECASE):
                        natural_count += 1
                        break
            if natural_count > 0:
                indicators['natural_language'] += 1
            
            # Détails spécifiques
            if self._analyze_content_specificity(text) > 0.5:
                indicators['specific_details'] += 1
            
            # Authenticité émotionnelle
            emotion_words = re.findall(
                r'\b(heureux|triste|fier|nerveux|excité|happy|sad|proud|nervous|excited)\b', 
                text, re.IGNORECASE
            )
            if len(emotion_words) > 0:
                indicators['emotional_authenticity'] += 1
        
        return indicators
    
    def _assess_authenticity_level(self, score: float) -> Dict[str, str]:
        """Évalue le niveau d'authenticité basé sur le score."""
        if score >= 0.8:
            level = 'very_authentic'
            description = 'Très authentique - Profil et contenu cohérents avec personnalité naturelle'
        elif score >= 0.65:
            level = 'authentic'
            description = 'Authentique - Comportement naturel avec quelques éléments commerciaux'
        elif score >= 0.5:
            level = 'mixed'
            description = 'Mixte - Combine éléments authentiques et commerciaux/automatisés'
        elif score >= 0.35:
            level = 'questionable'
            description = 'Authenticité questionnable - Nombreux patterns commerciaux/automatisés'
        else:
            level = 'inauthentic'
            description = 'Peu authentique - Comportement principalement commercial/automatisé'
        
        return {
            'level': level,
            'description': description
        }
    
    def _generate_authenticity_recommendations(self, profile_consistency: float, 
                                             organic_content: float, behavioral_naturalness: float,
                                             authentic_personality: float, 
                                             temporal_spontaneity: float) -> List[str]:
        """Génère des recommandations pour améliorer l'authenticité."""
        recommendations = []
        
        if profile_consistency < 0.5:
            recommendations.append("Améliorer la cohérence entre bio et contenu publié")
        
        if organic_content < 0.5:
            recommendations.append("Réduire le contenu commercial et promouvoir plus de contenu organique")
        
        if behavioral_naturalness < 0.5:
            recommendations.append("Éviter les patterns répétitifs et adopter un style plus naturel")
        
        if authentic_personality < 0.5:
            recommendations.append("Exprimer davantage sa personnalité unique et partager des expériences personnelles")
        
        if temporal_spontaneity < 0.5:
            recommendations.append("Varier les horaires et fréquences de publication pour plus de naturel")
        
        # Recommandations spécifiques pour très bons scores
        if all(score > 0.7 for score in [profile_consistency, organic_content, authentic_personality]):
            recommendations.append("Excellent niveau d'authenticité ! Continuez à être vous-même")
        
        return recommendations