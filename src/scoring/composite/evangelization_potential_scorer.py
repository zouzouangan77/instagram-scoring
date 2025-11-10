"""
Scorer composite du potentiel d'évangélisation (Evangelization Potential).

Ce scorer composite principal combine la réceptivité spirituelle avec
l'influence, le contexte géographique et démographique pour identifier
les meilleures cibles d'évangélisation.
"""

from typing import Dict, Any, List, Optional, Tuple
import logging
import numpy as np

from src.scoring.core.base_scorer import BaseScorer, ScoreCalculationError
from src.scoring.core.score_registry import register_scorer
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

logger = logging.getLogger(__name__)


@register_scorer(
    category='composite',
    dependencies=[
        'gospel_receptivity_composite',
        'influence',
        'geographic',
        'authority',
        'student',
        'activity'
    ]
)
class EvangelizationPotentialScorer(BaseScorer):
    """
    Scorer composite principal du potentiel d'évangélisation.
    
    Combine plusieurs dimensions pour identifier les profils prioritaires:
    
    1. Gospel Receptivity (45%) : Réceptivité spirituelle de base
    2. Influence (15%) : Capacité à toucher d'autres personnes
    3. Geographic (15%) : Proximité géographique (Rouen)
    4. Authority (10%) : Crédibilité et professionnalisme du profil
    5. Student (10%) : Cible étudiante prioritaire
    6. Activity (5%) : Niveau d'activité sur la plateforme
    
    Le score final guide la stratégie d'évangélisation:
    - 0.0-0.35 : Potentiel faible - Contact de masse
    - 0.35-0.55 : Potentiel moyen - Contact personnalisé
    - 0.55-0.75 : Potentiel élevé - Priorité haute, suivi régulier
    - 0.75-1.0 : Potentiel exceptionnel - Contact immédiat, relation one-to-one
    """
    
    # Configuration du scorer
    REQUIRED_USER_FIELDS = ['biography']  # Hérité des dépendances
    REQUIRES_POSTS = True                  # Hérité des dépendances
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer de potentiel d'évangélisation.
        
        Args:
            config: Configuration contenant les poids des composants et modifiers
        """
        super().__init__(config)
        
        # Poids des composants (depuis weights_config.yaml)
        component_weights = config.get('weights', {})
        self.weight_gospel_receptivity = component_weights.get('gospel_receptivity_composite', 0.45)
        self.weight_influence = component_weights.get('influence', 0.15)
        self.weight_geographic = component_weights.get('geographic', 0.15)
        self.weight_authority = component_weights.get('authority', 0.10)
        self.weight_student = component_weights.get('student', 0.10)
        self.weight_activity = component_weights.get('activity', 0.05)
        
        # Validation : les poids doivent sommer à 1.0
        total_weight = sum([
            self.weight_gospel_receptivity,
            self.weight_influence,
            self.weight_geographic,
            self.weight_authority,
            self.weight_student,
            self.weight_activity
        ])
        
        if abs(total_weight - 1.0) > 0.01:
            logger.warning(
                f"Les poids ne somment pas à 1.0 ({total_weight:.3f}), "
                f"normalisation automatique"
            )
            # Normalisation
            self.weight_gospel_receptivity /= total_weight
            self.weight_influence /= total_weight
            self.weight_geographic /= total_weight
            self.weight_authority /= total_weight
            self.weight_student /= total_weight
            self.weight_activity /= total_weight
        
        # Méthode de calcul
        self.calculation_method = config.get('calculation_method', 'weighted_sum')
        
        # Seuils de potentiel
        thresholds = config.get('thresholds', {})
        self.threshold_low = thresholds.get('low', 0.35)
        self.threshold_medium = thresholds.get('medium', 0.55)
        self.threshold_high = thresholds.get('high', 0.75)
        self.threshold_exceptional = thresholds.get('exceptional', 0.90)
        
        # Composants requis et optionnels
        self.required_components = config.get('required_components', [
            'gospel_receptivity_composite',
            'influence',
            'geographic'
        ])
        self.optional_components = config.get('optional_components', [
            'student',
            'activity',
            'authority'
        ])
        
        # Modifiers (boost/malus)
        self.modifiers = config.get('modifiers', {})
        self.enable_modifiers = len(self.modifiers) > 0
        
        # Scores des composants (seront injectés par le pipeline)
        self._component_scores: Dict[str, float] = {}
        
        logger.info(
            f"✓ EvangelizationPotentialScorer initialisé "
            f"(gospel={self.weight_gospel_receptivity:.0%}, "
            f"influence={self.weight_influence:.0%}, "
            f"geo={self.weight_geographic:.0%}, "
            f"modifiers={'✓' if self.enable_modifiers else '✗'})"
        )
    
    def set_dependency_scores(self, scores: Dict[str, float]):
        """
        Injecte les scores des dépendances.
        
        Cette méthode est appelée par le pipeline pour fournir
        les scores des scorers dont dépend ce composite.
        
        Args:
            scores: Dictionnaire {scorer_name: score}
        """
        self._component_scores = scores
        logger.debug(
            f"Scores de dépendances injectés: {len(scores)} composants "
            f"({', '.join(scores.keys())})"
        )
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score de potentiel d'évangélisation.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts (utilisés par les composants)
            
        Returns:
            Score composite de potentiel (0-1)
            
        Raises:
            ScoreCalculationError: Si composants requis manquants ou erreur de calcul
        """
        try:
            # Validation des composants requis
            missing_required = self._validate_required_components()
            if missing_required:
                raise ScoreCalculationError(
                    self.name,
                    f"Composants requis manquants: {', '.join(missing_required)}"
                )
            
            # Log des composants optionnels manquants
            missing_optional = self._validate_optional_components()
            if missing_optional:
                logger.debug(
                    f"Composants optionnels manquants: {', '.join(missing_optional)}"
                )
            
            # Extraction des scores des composants
            gospel_receptivity = self._component_scores.get('gospel_receptivity_composite', 0.0)
            influence = self._component_scores.get('influence', 0.0)
            geographic = self._component_scores.get('geographic', 0.0)
            authority = self._component_scores.get('authority', 0.0)
            student = self._component_scores.get('student', 0.0)
            activity = self._component_scores.get('activity', 0.0)
            
            # Calcul du score composite de base
            if self.calculation_method == 'weighted_sum':
                base_score = self._calculate_weighted_sum(
                    gospel_receptivity, influence, geographic,
                    authority, student, activity
                )
            else:
                logger.warning(
                    f"Méthode '{self.calculation_method}' non supportée, "
                    f"utilisation de weighted_sum"
                )
                base_score = self._calculate_weighted_sum(
                    gospel_receptivity, influence, geographic,
                    authority, student, activity
                )
            
            # Application des modifiers (boost/malus)
            if self.enable_modifiers:
                final_score = self._apply_modifiers(
                    base_score,
                    gospel_receptivity,
                    influence,
                    geographic,
                    authority,
                    student,
                    activity
                )
                
                if final_score != base_score:
                    logger.debug(
                        f"Modifiers appliqués: {base_score:.3f} → {final_score:.3f}"
                    )
            else:
                final_score = base_score
            
            # Clamp entre 0 et 1
            final_score = np.clip(final_score, 0.0, 1.0)
            
            # Logging détaillé
            logger.debug(
                f"Evangelization Potential: "
                f"gospel={gospel_receptivity:.3f}×{self.weight_gospel_receptivity:.0%}, "
                f"influence={influence:.3f}×{self.weight_influence:.0%}, "
                f"geo={geographic:.3f}×{self.weight_geographic:.0%}, "
                f"authority={authority:.3f}×{self.weight_authority:.0%}, "
                f"student={student:.3f}×{self.weight_student:.0%}, "
                f"activity={activity:.3f}×{self.weight_activity:.0%} "
                f"→ {final_score:.3f}"
            )
            
            return final_score
            
        except ScoreCalculationError:
            raise
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul potentiel d'évangélisation: {str(e)}",
                e
            )
    
    def _validate_required_components(self) -> List[str]:
        """
        Valide que tous les composants requis sont disponibles.
        
        Returns:
            Liste des composants requis manquants (vide si tout OK)
        """
        missing = []
        
        for component in self.required_components:
            if component not in self._component_scores:
                missing.append(component)
                logger.warning(f"⚠ Composant requis manquant: {component}")
        
        return missing
    
    def _validate_optional_components(self) -> List[str]:
        """
        Identifie les composants optionnels manquants.
        
        Returns:
            Liste des composants optionnels manquants
        """
        missing = []
        
        for component in self.optional_components:
            if component not in self._component_scores:
                missing.append(component)
        
        return missing
    
    def _calculate_weighted_sum(self,
                               gospel_receptivity: float,
                               influence: float,
                               geographic: float,
                               authority: float,
                               student: float,
                               activity: float) -> float:
        """
        Calcul par somme pondérée.
        
        Args:
            gospel_receptivity: Score de réceptivité
            influence: Score d'influence
            geographic: Score géographique
            authority: Score d'autorité
            student: Score étudiant
            activity: Score d'activité
            
        Returns:
            Score composite
        """
        return (
            self.weight_gospel_receptivity * gospel_receptivity +
            self.weight_influence * influence +
            self.weight_geographic * geographic +
            self.weight_authority * authority +
            self.weight_student * student +
            self.weight_activity * activity
        )
    
    def _apply_modifiers(self,
                        base_score: float,
                        gospel_receptivity: float,
                        influence: float,
                        geographic: float,
                        authority: float,
                        student: float,
                        activity: float) -> float:
        """
        Applique les modifiers (boost/malus) selon les règles configurées.
        
        Args:
            base_score: Score de base avant modifiers
            [autres args]: Scores des composants pour évaluer les conditions
            
        Returns:
            Score final après application des modifiers
        """
        final_score = base_score
        applied_modifiers = []
        
        # Récupération du score authenticity si disponible
        authenticity = self._component_scores.get('authenticity', 0.5)
        
        # ==================== BOOSTS ====================
        
        # 1. Student Rouen Boost
        student_rouen_config = self.modifiers.get('student_rouen_boost', {})
        if student_rouen_config:
            if student > 0.6 and geographic > 0.6:
                multiplier = student_rouen_config.get('multiplier', 1.2)
                max_boost = student_rouen_config.get('max_boost', 0.15)
                
                boost = min((multiplier - 1.0) * base_score, max_boost)
                final_score = min(final_score + boost, 1.0)
                applied_modifiers.append(f"student_rouen_boost: +{boost:.3f}")
        
        # 2. Authentic Influencer Boost
        authentic_influencer_config = self.modifiers.get('authentic_influencer_boost', {})
        if authentic_influencer_config:
            if influence > 0.7 and authenticity > 0.7:
                multiplier = authentic_influencer_config.get('multiplier', 1.15)
                max_boost = authentic_influencer_config.get('max_boost', 0.10)
                
                boost = min((multiplier - 1.0) * base_score, max_boost)
                final_score = min(final_score + boost, 1.0)
                applied_modifiers.append(f"authentic_influencer_boost: +{boost:.3f}")
        
        # ==================== MALUS ====================
        
        # 3. Low Activity Penalty
        low_activity_config = self.modifiers.get('low_activity_penalty', {})
        if low_activity_config:
            if activity < 0.2:
                multiplier = low_activity_config.get('multiplier', 0.85)
                max_penalty = low_activity_config.get('max_penalty', 0.10)
                
                penalty = min((1.0 - multiplier) * base_score, max_penalty)
                final_score = max(final_score - penalty, 0.0)
                applied_modifiers.append(f"low_activity_penalty: -{penalty:.3f}")
        
        # Logging des modifiers appliqués
        if applied_modifiers:
            logger.debug(f"Modifiers: {', '.join(applied_modifiers)}")
        
        return final_score
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_evangelization_breakdown(self, 
                                    user: UserEntityDTO,
                                    posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une analyse complète du potentiel d'évangélisation.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts
            
        Returns:
            Analyse détaillée avec tous les composants et recommandations
        """
        # Calcul du score principal
        final_score = self.calculate(user, posts)
        
        # Extraction des scores des composants
        gospel_receptivity = self._component_scores.get('gospel_receptivity_composite', 0.0)
        influence = self._component_scores.get('influence', 0.0)
        geographic = self._component_scores.get('geographic', 0.0)
        authority = self._component_scores.get('authority', 0.0)
        student = self._component_scores.get('student', 0.0)
        activity = self._component_scores.get('activity', 0.0)
        authenticity = self._component_scores.get('authenticity', 0.0)
        
        # Calcul des contributions
        contributions = self._calculate_contributions(
            gospel_receptivity, influence, geographic,
            authority, student, activity
        )
        
        # Évaluation du niveau de potentiel
        potential_level = self._assess_potential_level(final_score)
        
        # Identification du profil type
        profile_type = self._identify_profile_type(
            gospel_receptivity, influence, geographic, student
        )
        
        # Analyse des forces et faiblesses
        strengths, weaknesses = self._identify_strengths_weaknesses(
            gospel_receptivity, influence, geographic,
            authority, student, activity
        )
        
        # Recommandations d'action
        recommendations = self._generate_action_recommendations(
            final_score, gospel_receptivity, influence,
            geographic, student, profile_type
        )
        
        return {
            'final_score': final_score,
            'potential_level': potential_level,
            'profile_type': profile_type,
            'component_scores': {
                'gospel_receptivity_composite': {
                    'score': gospel_receptivity,
                    'weight': self.weight_gospel_receptivity,
                    'contribution': contributions['gospel_receptivity_composite'],
                    'contribution_percentage': self.safe_divide(
                        contributions['gospel_receptivity_composite'],
                        final_score
                    ) * 100 if final_score > 0 else 0,
                    'description': 'Réceptivité spirituelle de base'
                },
                'influence': {
                    'score': influence,
                    'weight': self.weight_influence,
                    'contribution': contributions['influence'],
                    'contribution_percentage': self.safe_divide(
                        contributions['influence'],
                        final_score
                    ) * 100 if final_score > 0 else 0,
                    'description': 'Capacité à toucher d\'autres personnes'
                },
                'geographic': {
                    'score': geographic,
                    'weight': self.weight_geographic,
                    'contribution': contributions['geographic'],
                    'contribution_percentage': self.safe_divide(
                        contributions['geographic'],
                        final_score
                    ) * 100 if final_score > 0 else 0,
                    'description': 'Proximité géographique (Rouen)'
                },
                'authority': {
                    'score': authority,
                    'weight': self.weight_authority,
                    'contribution': contributions['authority'],
                    'contribution_percentage': self.safe_divide(
                        contributions['authority'],
                        final_score
                    ) * 100 if final_score > 0 else 0,
                    'description': 'Crédibilité du profil'
                },
                'student': {
                    'score': student,
                    'weight': self.weight_student,
                    'contribution': contributions['student'],
                    'contribution_percentage': self.safe_divide(
                        contributions['student'],
                        final_score
                    ) * 100 if final_score > 0 else 0,
                    'description': 'Cible étudiante prioritaire'
                },
                'activity': {
                    'score': activity,
                    'weight': self.weight_activity,
                    'contribution': contributions['activity'],
                    'contribution_percentage': self.safe_divide(
                        contributions['activity'],
                        final_score
                    ) * 100 if final_score > 0 else 0,
                    'description': 'Niveau d\'activité'
                }
            },
            'analysis': {
                'strengths': strengths,
                'weaknesses': weaknesses,
                'dominant_component': self._find_dominant_component(contributions),
                'missing_optional_components': self._validate_optional_components(),
                'calculation_method': self.calculation_method,
                'modifiers_applied': self.enable_modifiers
            },
            'recommendations': recommendations,
            'priority_actions': self._get_priority_actions(potential_level, profile_type),
            'user_info': {
                'username': user.name,
                'bio_length': len(user.biography) if user.biography else 0,
                'total_posts': len(posts) if posts else 0
            }
        }
    
    def _calculate_contributions(self,
                                gospel_receptivity: float,
                                influence: float,
                                geographic: float,
                                authority: float,
                                student: float,
                                activity: float) -> Dict[str, float]:
        """Calcule les contributions pondérées de chaque composant."""
        return {
            'gospel_receptivity_composite': self.weight_gospel_receptivity * gospel_receptivity,
            'influence': self.weight_influence * influence,
            'geographic': self.weight_geographic * geographic,
            'authority': self.weight_authority * authority,
            'student': self.weight_student * student,
            'activity': self.weight_activity * activity
        }
    
    def _assess_potential_level(self, score: float) -> Dict[str, str]:
        """
        Évalue le niveau de potentiel d'évangélisation.
        
        Args:
            score: Score composite final
            
        Returns:
            Dictionnaire avec niveau, label et stratégie
        """
        if score >= self.threshold_exceptional:
            level = 'exceptional'
            label = 'Potentiel Exceptionnel'
            description = (
                'Profil priorité absolue : réceptivité spirituelle très élevée, '
                'influence notable et contexte favorable. Cible idéale pour évangélisation approfondie.'
            )
            strategy = 'Contact immédiat, relation one-to-one, suivi rapproché, mentorat spirituel'
            urgency = 'IMMÉDIAT'
            
        elif score >= self.threshold_high:
            level = 'high'
            label = 'Potentiel Élevé'
            description = (
                'Excellent potentiel : bonne réceptivité spirituelle avec contexte favorable. '
                'Très bonne cible pour engagement personnalisé.'
            )
            strategy = 'Contact personnalisé, invitation événements spécifiques, suivi régulier'
            urgency = 'HAUTE PRIORITÉ'
            
        elif score >= self.threshold_medium:
            level = 'medium'
            label = 'Potentiel Moyen'
            description = (
                'Potentiel modéré : réceptivité ou contexte partiellement favorable. '
                'Approche personnalisée recommandée.'
            )
            strategy = 'Contact personnalisé, contenu adapté, invitation événements ouverts'
            urgency = 'PRIORITÉ NORMALE'
            
        elif score >= self.threshold_low:
            level = 'low'
            label = 'Potentiel Faible'
            description = (
                'Potentiel limité : réceptivité faible ou contexte peu favorable. '
                'Approche progressive recommandée.'
            )
            strategy = 'Contact de masse, contenu inspirant générique, présence bienveillante'
            urgency = 'PRIORITÉ BASSE'
            
        else:
            level = 'very_low'
            label = 'Potentiel Très Faible'
            description = (
                'Potentiel très limité : peu d\'indicateurs favorables. '
                'Approche très progressive.'
            )
            strategy = 'Contact non-intrusif, témoignages authentiques, respect du cheminement'
            urgency = 'SUIVI À LONG TERME'
        
        return {
            'level': level,
            'label': label,
            'description': description,
            'strategy': strategy,
            'urgency': urgency,
            'score': score,
            'percentage': f"{score * 100:.1f}%"
        }
    
    def _identify_profile_type(self,
                              gospel_receptivity: float,
                              influence: float,
                              geographic: float,
                              student: float) -> Dict[str, Any]:
        """
        Identifie le type de profil pour personnaliser l'approche.
        
        Returns:
            Type de profil avec caractéristiques principales
        """
        # Étudiant rouennais réceptif
        if student >= 0.7 and geographic > 0.6 and gospel_receptivity > 0.6:
            return {
                'type': 'student_rouen_receptive',
                'label': 'Étudiant Rouennais Réceptif',
                'description': 'Cible prioritaire : étudiant local avec forte réceptivité spirituelle',
                'approach': 'Campus ministry, groupes de jeunes, accompagnement étudiant'
            }
        
        # Influenceur spirituel
        if influence > 0.7 and gospel_receptivity > 0.6:
            return {
                'type': 'spiritual_influencer',
                'label': 'Influenceur Spirituel',
                'description': 'Leader d\'opinion avec engagement spirituel fort',
                'approach': 'Mentorat, formation leadership, partenariat ministry'
            }
        
        # Local engagé
        if geographic > 0.7 and gospel_receptivity > 0.5:
            return {
                'type': 'local_engaged',
                'label': 'Local Engagé',
                'description': 'Profil local avec intérêt spirituel marqué',
                'approach': 'Événements communautaires, groupes de quartier, visites'
            }
        
        # Chercheur spirituel
        if gospel_receptivity > 0.5 and gospel_receptivity < 0.7:
            return {
                'type': 'spiritual_seeker',
                'label': 'Chercheur Spirituel',
                'description': 'En recherche spirituelle, ouvert aux discussions',
                'approach': 'Café-discussion, études Alpha, partage de témoignages'
            }
        
        # Potentiel caché
        if influence > 0.5 or student > 0.5 or geographic > 0.5:
            return {
                'type': 'hidden_potential',
                'label': 'Potentiel Caché',
                'description': 'Contexte favorable mais réceptivité à développer',
                'approach': 'Approche progressive, présence bienveillante, événements ouverts'
            }
        
        # Général
        return {
            'type': 'general',
            'label': 'Profil Général',
            'description': 'Profil standard nécessitant évaluation approfondie',
            'approach': 'Approche adaptative selon évolution'
        }
    
    def _identify_strengths_weaknesses(self,
                                      gospel_receptivity: float,
                                      influence: float,
                                      geographic: float,
                                      authority: float,
                                      student: float,
                                      activity: float) -> Tuple[List[str], List[str]]:
        """Identifie les forces et faiblesses du profil."""
        strengths = []
        weaknesses = []
        
        # Gospel Receptivity
        if gospel_receptivity >= 0.7:
            strengths.append("🌟 Excellente réceptivité spirituelle - Profil très ouvert")
        elif gospel_receptivity >= 0.5:
            strengths.append("✓ Bonne réceptivité spirituelle - Intérêt marqué")
        elif gospel_receptivity < 0.3:
            weaknesses.append("⚠ Faible réceptivité spirituelle - Approche progressive nécessaire")
        
        # Influence
        if influence >= 0.7:
            strengths.append("🌟 Fort influenceur - Potentiel de toucher beaucoup de personnes")
        elif influence >= 0.5:
            strengths.append("✓ Influence notable - Capacité à impacter son réseau")
        elif influence < 0.3:
            weaknesses.append("⚠ Faible influence - Impact limité sur le réseau")
        
        # Geographic
        if geographic >= 0.7:
            strengths.append("📍 Proximité géographique excellente - Accessibilité optimale")
        elif geographic >= 0.5:
            strengths.append("✓ Bonne proximité géographique - Rencontres possibles")
        elif geographic < 0.3:
            weaknesses.append("⚠ Éloignement géographique - Contact limité aux réseaux sociaux")
        
        # Student
        if student >= 0.7:
            strengths.append("🎓 Profil étudiant confirmé - Cible prioritaire campus")
        elif student >= 0.5:
            strengths.append("✓ Indicateurs étudiants présents")
        
        # Authority
        if authority >= 0.7:
            strengths.append("✓ Forte crédibilité - Profil professionnel reconnu")
        elif authority < 0.3:
            weaknesses.append("⚠ Crédibilité limitée - Vérifier authenticité du profil")
        
        # Activity
        if activity >= 0.7:
            strengths.append("✓ Très actif - Engagement régulier sur la plateforme")
        elif activity < 0.2:
            weaknesses.append("⚠ Faible activité - Risque de profil inactif")
        
        return strengths, weaknesses
    
    def _generate_action_recommendations(self,
                                        final_score: float,
                                        gospel_receptivity: float,
                                        influence: float,
                                        geographic: float,
                                        student: float,
                                        profile_type: Dict[str, Any]) -> List[str]:
        """Génère des recommandations d'action concrètes."""
        recommendations = []
        
        # Recommandations selon le score final
        if final_score >= 0.75:
            recommendations.append("🎯 PRIORITÉ ABSOLUE : Contacter dans les 48h")
            recommendations.append("📞 Établir un contact direct (DM personnalisé)")
            recommendations.append("🤝 Proposer une rencontre en personne (café, visite église)")
            recommendations.append("📖 Proposer accompagnement spirituel ou étude biblique")
        
        elif final_score >= 0.55:
            recommendations.append("✓ HAUTE PRIORITÉ : Contacter dans la semaine")
            recommendations.append("💬 Message personnalisé basé sur son contenu")
            recommendations.append("🎉 Inviter aux événements communautaires (cultes, groupes)")
            recommendations.append("📱 Partager du contenu inspirant adapté à son profil")
        
        elif final_score >= 0.35:
            recommendations.append("→ Contact personnalisé dans le mois")
            recommendations.append("💭 Engager la conversation sur des sujets d'intérêt commun")
            recommendations.append("🎪 Inviter aux événements ouverts (concerts, conférences)")
            recommendations.append("📚 Partager des témoignages authentiques")
        
        else:
            recommendations.append("→ Approche douce et non-intrusive")
            recommendations.append("👀 Observer et interagir naturellement avec le contenu")
            recommendations.append("🌱 Partager du contenu inspirant général")
            recommendations.append("⏳ Patience et respect du cheminement personnel")
        
        # Recommandations selon le type de profil
        profile_approach = profile_type.get('approach', '')
        if profile_approach:
            recommendations.append(f"📋 Approche spécifique : {profile_approach}")
        
        # Recommandations spécifiques
        if student > 0.6 and geographic > 0.6:
            recommendations.append("🎓 CAMPUS STRATEGY : Inviter aux événements étudiants PSU/CMCI")
        
        if influence > 0.7:
            recommendations.append("📢 INFLUENCER STRATEGY : Proposer collaboration ou témoignage public")
        
        if gospel_receptivity > 0.7 and final_score < 0.6:
            recommendations.append("⚡ OPPORTUNITÉ : Haute réceptivité malgré score moyen - Prioriser le contact")
        
        return recommendations
    
    def _get_priority_actions(self,
                             potential_level: Dict[str, str],
                             profile_type: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Génère la liste des actions prioritaires avec délais.
        
        Returns:
            Liste d'actions avec priorité, délai et description
        """
        actions = []
        urgency = potential_level.get('urgency', 'NORMAL')
        
        if urgency == 'IMMÉDIAT':
            actions.append({
                'priority': 1,
                'action': 'Contact direct personnalisé',
                'deadline': '24-48h',
                'description': 'Envoyer un message direct personnalisé basé sur son contenu'
            })
            actions.append({
                'priority': 2,
                'action': 'Proposition de rencontre',
                'deadline': '1 semaine',
                'description': 'Proposer un café ou une visite pour faire connaissance'
            })
            actions.append({
                'priority': 3,
                'action': 'Suivi régulier',
                'deadline': 'Continu',
                'description': 'Établir une relation de confiance et un accompagnement'
            })
        
        elif urgency == 'HAUTE PRIORITÉ':
            actions.append({
                'priority': 1,
                'action': 'Message personnalisé',
                'deadline': '3-7 jours',
                'description': 'Contact via DM avec référence à son contenu'
            })
            actions.append({
                'priority': 2,
                'action': 'Invitation événement',
                'deadline': '2 semaines',
                'description': 'Inviter au prochain événement communautaire pertinent'
            })
        
        elif urgency == 'PRIORITÉ NORMALE':
            actions.append({
                'priority': 1,
                'action': 'Engagement progressif',
                'deadline': '2-4 semaines',
                'description': 'Interagir avec le contenu, commenter, liker'
            })
            actions.append({
                'priority': 2,
                'action': 'Invitation événement ouvert',
                'deadline': '1 mois',
                'description': 'Inviter à un événement non-intrusif'
            })
        
        else:
            actions.append({
                'priority': 1,
                'action': 'Présence bienveillante',
                'deadline': 'Long terme',
                'description': 'Être présent et disponible sans forcer'
            })
        
        return actions
    
    def _find_dominant_component(self, contributions: Dict[str, float]) -> str:
        """Trouve le composant dominant dans le score."""
        if not contributions:
            return 'unknown'
        
        dominant = max(contributions.items(), key=lambda x: x[1])
        return dominant[0]
    
    def __repr__(self) -> str:
        return (
            f"EvangelizationPotentialScorer("
            f"gospel={self.weight_gospel_receptivity:.0%}, "
            f"influence={self.weight_influence:.0%}, "
            f"geo={self.weight_geographic:.0%}, "
            f"modifiers={'✓' if self.enable_modifiers else '✗'})"
        )
