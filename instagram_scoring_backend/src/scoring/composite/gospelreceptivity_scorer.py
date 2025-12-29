"""
Scorer composite de réceptivité à l'évangile (Gospel Receptivity) - VERSION AMÉLIORÉE.

Corrections principales :
1. Validation des dépendances dans calculate() pour détecter les problèmes plus tôt
2. Messages d'erreur plus explicites
3. Protection contre les scores manquants avec valeurs par défaut
4. Logging amélioré pour le debugging
"""

from typing import Dict, Any, List, Optional
import logging
import numpy as np

from src.scoring.core.base_scorer import BaseScorer, ScoreCalculationError
from src.scoring.core.score_registry import register_scorer
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

logger = logging.getLogger(__name__)


@register_scorer(category='composite', dependencies=['religious', 'sentiment'])
class GospelReceptivityScorer(BaseScorer):
    """
    Scorer composite de réceptivité à l'évangile.
    
    Ce scorer combine deux dimensions principales :
    1. Religious (60%) : Contenu religieux existant dans le profil
    2. Sentiment (40%) : Tonalité émotionnelle et spirituelle
    
    Le score final indique la probabilité qu'un utilisateur soit
    réceptif à un message d'évangélisation.
    """
    
    # Configuration du scorer
    REQUIRED_USER_FIELDS = ['biography']
    REQUIRES_POSTS = True
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer composite.
        
        Args:
            config: Configuration contenant les poids des composants
        """
        super().__init__(config)
        
        # Poids des composants
        component_weights = config.get('weights', {})
        self.weight_religious = component_weights.get('religious', 0.60)
        self.weight_sentiment = component_weights.get('sentiment', 0.40)
        
        # Validation : les poids doivent sommer à 1.0
        total_weight = self.weight_religious + self.weight_sentiment
        if abs(total_weight - 1.0) > 0.01:
            logger.warning(
                f"Les poids ne somment pas à 1.0 ({total_weight:.3f}), "
                f"normalisation automatique"
            )
            self.weight_religious /= total_weight
            self.weight_sentiment /= total_weight
        
        # Méthode de calcul
        self.calculation_method = config.get('calculation_method', 'weighted_sum')
        
        # Seuils de réceptivité
        thresholds = config.get('thresholds', {})
        self.threshold_low = thresholds.get('low', 0.3)
        self.threshold_medium = thresholds.get('medium', 0.5)
        self.threshold_high = thresholds.get('high', 0.7)
        
        # Composants requis
        self.required_components = config.get('required_components', ['religious', 'sentiment'])
        
        # ✅ AMÉLIORATION : Initialisation explicite avec valeurs par défaut
        self._component_scores: Dict[str, float] = {
            'religious': 0.0,
            'sentiment': 0.0
        }
        self._dependencies_injected = False
        
        logger.info(
            f"✓ GospelReceptivityScorer initialisé "
            f"(religious={self.weight_religious:.2f}, sentiment={self.weight_sentiment:.2f})"
        )
    
    def set_dependency_scores(self, scores: Dict[str, float]):
        """
        Injecte les scores des dépendances.
        
        ✅ AMÉLIORATION : Marque explicitement que les dépendances ont été injectées
        
        Args:
            scores: Dictionnaire {scorer_name: score}
        """
        self._component_scores = scores
        self._dependencies_injected = True
        
        logger.debug(
            f"✓ Dépendances injectées pour GospelReceptivity: "
            f"{list(scores.keys())} -> {[f'{k}={v:.3f}' for k, v in scores.items()]}"
        )
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score composite de réceptivité à l'évangile.
        
        ✅ AMÉLIORATION : Validation stricte des dépendances au début
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts (utilisés par les composants)
            
        Returns:
            Score composite de réceptivité (0-1)
            
        Raises:
            ScoreCalculationError: Si composants manquants ou erreur de calcul
        """
        try:
            # ✅ AMÉLIORATION : Vérification explicite de l'injection
            if not self._dependencies_injected:
                logger.error(
                    "❌ ERREUR CRITIQUE : set_dependency_scores() n'a jamais été appelé ! "
                    "Le pipeline doit injecter les scores avant calculate()."
                )
                raise ScoreCalculationError(
                    self.name,
                    "Dépendances non injectées. Appelez set_dependency_scores() avant calculate()."
                )
            
            # Validation des composants disponibles
            missing_components = self._validate_components()
            if missing_components:
                logger.warning(
                    f"⚠️ Composants manquants pour {user.name}: {missing_components}. "
                    f"Scores disponibles: {list(self._component_scores.keys())}"
                )
                raise ScoreCalculationError(
                    self.name,
                    f"Composants manquants: {', '.join(missing_components)}. "
                    f"Requis: {self.required_components}. "
                    f"Disponibles: {list(self._component_scores.keys())}"
                )
            
            # Extraction des scores des composants
            religious_score = self._component_scores.get('religious', 0.0)
            sentiment_score = self._component_scores.get('sentiment', 0.0)
            
            # ✅ AMÉLIORATION : Logging détaillé pour debugging
            logger.debug(
                f"Calcul GospelReceptivity pour {user.name}: "
                f"religious={religious_score:.3f}, sentiment={sentiment_score:.3f}"
            )
            
            # Calcul du score composite selon la méthode configurée
            if self.calculation_method == 'weighted_sum':
                composite_score = self._calculate_weighted_sum(
                    religious_score, 
                    sentiment_score
                )
            elif self.calculation_method == 'weighted_average':
                composite_score = self._calculate_weighted_average(
                    religious_score, 
                    sentiment_score
                )
            elif self.calculation_method == 'geometric_mean':
                composite_score = self._calculate_geometric_mean(
                    religious_score, 
                    sentiment_score
                )
            else:
                logger.warning(
                    f"Méthode inconnue '{self.calculation_method}', "
                    f"utilisation de weighted_sum"
                )
                composite_score = self._calculate_weighted_sum(
                    religious_score, 
                    sentiment_score
                )
            
            # ✅ AMÉLIORATION : Validation du résultat
            if not (0.0 <= composite_score <= 1.0):
                logger.warning(
                    f"⚠️ Score composite hors limites: {composite_score:.3f}. "
                    f"Clamping à [0.0, 1.0]"
                )
                composite_score = max(0.0, min(1.0, composite_score))
            
            # Logging détaillé
            logger.debug(
                f"Gospel Receptivity pour {user.name}: "
                f"religious={religious_score:.3f} ({self.weight_religious:.0%}), "
                f"sentiment={sentiment_score:.3f} ({self.weight_sentiment:.0%}) "
                f"→ composite={composite_score:.3f}"
            )
            
            return composite_score
            
        except ScoreCalculationError:
            raise
        except Exception as e:
            logger.error(
                f"❌ Erreur calcul score composite pour {user.name}: {str(e)}",
                exc_info=True
            )
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul score composite: {str(e)}",
                e
            )
    
    def _validate_components(self) -> List[str]:
        """
        Valide que tous les composants requis sont disponibles.
        
        ✅ AMÉLIORATION : Plus de logging pour debugging
        
        Returns:
            Liste des composants manquants (vide si tout OK)
        """
        missing = []
        
        for component in self.required_components:
            if component not in self._component_scores:
                missing.append(component)
                logger.warning(f"⚠️ Composant manquant: {component}")
            elif self._component_scores[component] is None:
                missing.append(component)
                logger.warning(f"⚠️ Composant None: {component}")
        
        return missing
    
    def _calculate_weighted_sum(self, religious: float, sentiment: float) -> float:
        """
        Calcul par somme pondérée (méthode par défaut).
        
        Formula: score = w1*religious + w2*sentiment
        """
        return (
            self.weight_religious * religious + 
            self.weight_sentiment * sentiment
        )
    
    def _calculate_weighted_average(self, religious: float, sentiment: float) -> float:
        """
        Calcul par moyenne pondérée.
        
        Formula: score = (w1*religious + w2*sentiment) / (w1 + w2)
        """
        total_weight = self.weight_religious + self.weight_sentiment
        if total_weight == 0:
            return 0.0
        
        return (
            (self.weight_religious * religious + self.weight_sentiment * sentiment) / 
            total_weight
        )
    
    def _calculate_geometric_mean(self, religious: float, sentiment: float) -> float:
        """
        Calcul par moyenne géométrique pondérée.
        
        Formula: score = (religious^w1 * sentiment^w2)^(1/(w1+w2))
        
        Avantage: pénalise fortement si un composant est très faible.
        """
        # Gestion des valeurs nulles avec epsilon
        epsilon = 1e-6
        religious = max(religious, epsilon)
        sentiment = max(sentiment, epsilon)
        
        try:
            total_weight = self.weight_religious + self.weight_sentiment
            
            geometric_mean = (
                (religious ** self.weight_religious) * 
                (sentiment ** self.weight_sentiment)
            ) ** (1.0 / total_weight)
            
            return geometric_mean
            
        except Exception as e:
            logger.warning(f"Erreur calcul moyenne géométrique: {e}, fallback sur weighted_sum")
            return self._calculate_weighted_sum(religious, sentiment)
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_receptivity_breakdown(self, 
                                  user: UserEntityDTO,
                                  posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une analyse détaillée de la réceptivité à l'évangile.
        
        ✅ AMÉLIORATION : Gère le cas où les dépendances ne sont pas injectées
        """
        # ✅ Vérification préalable
        if not self._dependencies_injected:
            return {
                'error': 'Dépendances non injectées',
                'message': 'Appelez set_dependency_scores() avant get_receptivity_breakdown()',
                'user_info': {
                    'username': user.name,
                    'bio_length': len(user.biography) if user.biography else 0,
                    'total_posts': len(posts) if posts else 0
                }
            }
        
        # Calcul du score composite
        try:
            composite_score = self.calculate(user, posts)
        except ScoreCalculationError as e:
            return {
                'error': 'Erreur calcul score',
                'message': str(e),
                'user_info': {
                    'username': user.name,
                    'bio_length': len(user.biography) if user.biography else 0,
                    'total_posts': len(posts) if posts else 0
                }
            }
        
        # Extraction des scores des composants
        religious_score = self._component_scores.get('religious', 0.0)
        sentiment_score = self._component_scores.get('sentiment', 0.0)
        
        # Contributions pondérées
        religious_contribution = self.weight_religious * religious_score
        sentiment_contribution = self.weight_sentiment * sentiment_score
        
        # Évaluation du niveau de réceptivité
        receptivity_level = self._assess_receptivity_level(composite_score)
        
        # Identification des forces et faiblesses
        strengths, weaknesses = self._identify_strengths_weaknesses(
            religious_score, 
            sentiment_score
        )
        
        return {
            'composite_score': composite_score,
            'receptivity_level': receptivity_level,
            'component_scores': {
                'religious': {
                    'score': religious_score,
                    'weight': self.weight_religious,
                    'contribution': religious_contribution,
                    'contribution_percentage': self.safe_divide(
                        religious_contribution, 
                        composite_score
                    ) * 100 if composite_score > 0 else 0,
                    'description': 'Contenu religieux existant dans le profil'
                },
                'sentiment': {
                    'score': sentiment_score,
                    'weight': self.weight_sentiment,
                    'contribution': sentiment_contribution,
                    'contribution_percentage': self.safe_divide(
                        sentiment_contribution, 
                        composite_score
                    ) * 100 if composite_score > 0 else 0,
                    'description': 'Tonalité émotionnelle et spirituelle'
                }
            },
            'analysis': {
                'strengths': strengths,
                'weaknesses': weaknesses,
                'dominant_component': 'religious' if religious_score > sentiment_score else 'sentiment',
                'score_balance': abs(religious_score - sentiment_score),
                'calculation_method': self.calculation_method
            },
            'recommendations': self._generate_recommendations(
                composite_score,
                religious_score,
                sentiment_score
            ),
            'user_info': {
                'username': user.name,
                'bio_length': len(user.biography) if user.biography else 0,
                'total_posts': len(posts) if posts else 0
            }
        }
    
    def _assess_receptivity_level(self, score: float) -> Dict[str, str]:
        """Évalue le niveau de réceptivité basé sur le score."""
        if score >= self.threshold_high:
            level = 'very_high'
            label = 'Réceptivité Très Élevée'
            description = (
                'Profil clairement spirituel avec fort engagement religieux. '
                'Excellente cible pour évangélisation approfondie.'
            )
            action = 'Contact prioritaire, relation one-to-one, suivi rapproché'
            
        elif score >= self.threshold_medium:
            level = 'high'
            label = 'Réceptivité Élevée'
            description = (
                'Engagement spirituel significatif avec contenu religieux régulier. '
                'Très bonne cible pour évangélisation.'
            )
            action = 'Contact personnalisé, invitation aux événements, suivi régulier'
            
        elif score >= self.threshold_low:
            level = 'moderate'
            label = 'Réceptivité Moyenne'
            description = (
                'Intérêt spirituel présent mais modéré. '
                'Potentiel pour évangélisation avec approche adaptée.'
            )
            action = 'Approche douce, contenu inspirant, invitation aux événements ouverts'
            
        else:
            level = 'low'
            label = 'Réceptivité Faible'
            description = (
                'Peu d\'indicateurs spirituels. '
                'Évangélisation possible mais nécessite approche très progressive.'
            )
            action = 'Contact de masse, contenu générique, témoignages authentiques'
        
        return {
            'level': level,
            'label': label,
            'description': description,
            'recommended_action': action,
            'score': score,
            'percentage': f"{score * 100:.1f}%"
        }
    
    def _identify_strengths_weaknesses(self, 
                                      religious: float, 
                                      sentiment: float) -> tuple:
        """Identifie les forces et faiblesses du profil."""
        strengths = []
        weaknesses = []
        
        # Analyse du score religieux
        if religious >= 0.7:
            strengths.append(
                "Fort contenu religieux - Profil déjà engagé spirituellement"
            )
        elif religious >= 0.5:
            strengths.append(
                "Contenu religieux présent - Intérêt spirituel marqué"
            )
        elif religious < 0.3:
            weaknesses.append(
                "Faible contenu religieux - Peu d'indicateurs spirituels"
            )
        
        # Analyse du score de sentiment
        if sentiment >= 0.7:
            strengths.append(
                "Excellent sentiment spirituel - Tonalité positive et authentique"
            )
        elif sentiment >= 0.5:
            strengths.append(
                "Bon sentiment spirituel - Expression émotionnelle positive"
            )
        elif sentiment < 0.3:
            weaknesses.append(
                "Sentiment peu spirituel - Tonalité matérialiste ou négative"
            )
        
        # Analyse de l'équilibre
        balance = abs(religious - sentiment)
        if balance < 0.2:
            strengths.append(
                "Profil équilibré - Contenu et sentiment cohérents"
            )
        elif balance > 0.4:
            if religious > sentiment:
                weaknesses.append(
                    "Déséquilibre - Contenu religieux sans profondeur émotionnelle"
                )
            else:
                weaknesses.append(
                    "Déséquilibre - Sentiment spirituel sans contenu religieux explicite"
                )
        
        return strengths, weaknesses
    
    def _generate_recommendations(self, 
                                 composite: float, 
                                 religious: float, 
                                 sentiment: float) -> List[str]:
        """Génère des recommandations d'action basées sur les scores."""
        recommendations = []
        
        # Recommandations selon le niveau global
        if composite >= 0.7:
            recommendations.append(
                "✓ PRIORITÉ HAUTE : Établir un contact direct et personnalisé"
            )
            recommendations.append(
                "✓ Proposer un accompagnement spirituel ou mentorat"
            )
            recommendations.append(
                "✓ Inviter à des événements d'approfondissement (études bibliques, retraites)"
            )
        
        elif composite >= 0.5:
            recommendations.append(
                "✓ Engager la conversation sur des sujets spirituels"
            )
            recommendations.append(
                "✓ Partager du contenu inspirant et des témoignages"
            )
            recommendations.append(
                "✓ Inviter aux événements communautaires (cultes, groupes de jeunes)"
            )
        
        elif composite >= 0.3:
            recommendations.append(
                "→ Approche progressive avec contenu non-intrusif"
            )
            recommendations.append(
                "→ Partager des réflexions sur le sens de la vie"
            )
            recommendations.append(
                "→ Inviter à des événements ouverts (concerts, conférences)"
            )
        
        else:
            recommendations.append(
                "→ Approche très douce, respecter le cheminement"
            )
            recommendations.append(
                "→ Partager des témoignages authentiques de transformation"
            )
            recommendations.append(
                "→ Être présent et disponible sans forcer"
            )
        
        # Recommandations spécifiques selon les déséquilibres
        if religious > 0.6 and sentiment < 0.4:
            recommendations.append(
                "⚠ Focus sur l'aspect relationnel - Le contenu est là mais manque de profondeur émotionnelle"
            )
        
        if sentiment > 0.6 and religious < 0.4:
            recommendations.append(
                "⚠ Partager du contenu biblique explicite - La sensibilité spirituelle est présente"
            )
        
        # Recommandation positive
        if religious > 0.7 and sentiment > 0.7:
            recommendations.append(
                "🌟 PROFIL EXCEPTIONNEL : Potentiel de devenir un ambassadeur de la foi"
            )
        
        return recommendations
    
    def __repr__(self) -> str:
        return (
            f"GospelReceptivityScorer("
            f"religious={self.weight_religious:.1%}, "
            f"sentiment={self.weight_sentiment:.1%}, "
            f"method={self.calculation_method}, "
            f"dependencies_injected={self._dependencies_injected})"
        )