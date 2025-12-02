# src/scoring/synthesis/evangelization_synthesis.py

"""
Synthèse du potentiel d'évangélisation - VERSION FINALE.

Cette classe génère un rapport structuré et interprétable pour guider
les actions d'évangélisation, en s'appuyant sur les scores individuels calculés.
"""
from typing import Dict, Any, Optional, List
import logging

from db_data.models.user.user_entity_dto import UserEntityDTO

logger = logging.getLogger(__name__)

from src.utils.synthesis import ActionRecommendation, ActivityAssessment, ApproachType, AuthorityAssessment, EvangelizationSynthesis, InfluenceAssessment, LocationAssessment, PriorityLevel, ReceptivityAssessment, StudentAssessment

class EvangelizationSynthesizer:
    """
    Générateur de synthèses d'évangélisation.
    
    Transforme les scores calculés en rapport structuré et actionnable.
    """
    
    def __init__(self, target_city: str = "rouen"):
        """
        Initialise le synthétiseur.
        
        Args:
            target_city: Ville cible pour la géolocalisation
        """
        self.target_city = target_city
        logger.info(f"✓ EvangelizationSynthesizer initialisé pour {target_city}")
    
    def synthesize(
        self,
        user: UserEntityDTO,
        scores: Dict[str, float],
        additional_metrics: Optional[Dict[str, Any]] = None
    ) -> EvangelizationSynthesis:
        """
        Génère la synthèse complète pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur
            scores: Scores calculés par les différents scorers
            additional_metrics: Métriques additionnelles (followers, posts/week, etc.)
            
        Returns:
            Synthèse complète d'évangélisation
        """
        from datetime import datetime
        
        # Extraction des métriques additionnelles
        metrics = additional_metrics or {}
        followers = metrics.get('followers', user.nbFollowers or 0)
        posts_per_week = metrics.get('posts_per_week', 0.0)
        ratio = metrics.get('ratio', 1.0)
        is_verified = metrics.get('is_verified', False)
        is_business = metrics.get('is_business', False)
        has_url = metrics.get('has_url', bool(user.externalUrl))
        
        # Déterminer si le compte est privé
        account_private = self._extract_private_status(user)
        
        # Génération des évaluations individuelles
        receptivity = ReceptivityAssessment.from_score(
            scores.get('gospel_receptivity', 0.0),
            scores.get('religious', 0.0),
            scores.get('sentiment', 0.0)
        )
        
        student = StudentAssessment.from_score(
            scores.get('student', 0.0)
        )
        
        influence = InfluenceAssessment.from_score(
            scores.get('influence', 0.0),
            followers,
            ratio
        )
        
        activity = ActivityAssessment.from_score(
            scores.get('activity', 0.0),
            posts_per_week
        )
        
        location = LocationAssessment.from_score(
            scores.get('geographic', 0.0),
            self.target_city
        )
        
        authority = AuthorityAssessment.from_score(
            scores.get('authority', 0.0),
            is_verified,
            is_business,
            has_url
        )
        
        # Calcul du score global et type de profil
        overall_score = self._calculate_overall_score(scores)
        profile_type = self._identify_profile_type(
            receptivity, student, influence, location
        )
        
        # Génération de la recommandation d'action
        recommendation = self._generate_recommendation(
            overall_score,
            receptivity,
            student,
            influence,
            activity,
            location,
            authority,
            profile_type,
            account_private
        )
        
        return EvangelizationSynthesis(
            user_id=str(user.id),
            username=user.name,
            account_private=account_private,
            receptivity=receptivity,
            student=student,
            influence=influence,
            activity=activity,
            location=location,
            authority=authority,
            recommendation=recommendation,
            overall_score=overall_score,
            profile_type=profile_type,
            computed_at=datetime.now().isoformat()
        )
    
    def _extract_private_status(self, user: UserEntityDTO) -> bool:
        """Extrait le statut privé du compte."""
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                return user_info.get('is_private', False)
            except (AttributeError, TypeError):
                pass
        return False
    
    def _calculate_overall_score(self, scores: Dict[str, float]) -> float:
        """
        Calcule le score global pondéré.
        
        Utilise les mêmes poids que dans weights_config.yaml
        """
        weights = {
            'gospel_receptivity': 0.45,
            'influence': 0.15,
            'geographic': 0.15,
            'authority': 0.10,
            'student': 0.10,
            'activity': 0.05
        }
        
        total = 0.0
        for component, weight in weights.items():
            total += weight * scores.get(component, 0.0)
        
        return min(max(total, 0.0), 1.0)
    
    def _identify_profile_type(
        self,
        receptivity: ReceptivityAssessment,
        student: StudentAssessment,
        influence: InfluenceAssessment,
        location: LocationAssessment
    ) -> str:
        """Identifie le type de profil pour personnalisation."""
        
        # Étudiant local réceptif (cible prioritaire)
        if student.score >= 0.7 and location.score >= 0.6 and receptivity.score >= 0.6:
            return "🎓 Étudiant local hautement réceptif"
        
        # Influenceur spirituel
        if influence.score >= 0.7 and receptivity.score >= 0.6:
            return "📢 Influenceur spirituel"
        
        # Local engagé
        if location.score >= 0.7 and receptivity.score >= 0.5:
            return "📍 Profil local engagé spirituellement"
        
        # Chercheur spirituel
        if receptivity.score >= 0.5:
            return "🔍 Chercheur spirituel"
        
        # Étudiant à développer
        if student.score >= 0.7:
            return "🎓 Étudiant - potentiel à développer"
        
        # Local à développer
        if location.score >= 0.6:
            return "📍 Local - approche progressive"
        
        # Profil général
        return "👤 Profil général"
    
    def _generate_recommendation(
        self,
        overall_score: float,
        receptivity: ReceptivityAssessment,
        student: StudentAssessment,
        influence: InfluenceAssessment,
        activity: ActivityAssessment,
        location: LocationAssessment,
        authority: AuthorityAssessment,
        profile_type: str,
        account_private: bool
    ) -> ActionRecommendation:
        """Génère la recommandation d'action finale."""
        
        # Détermination de la priorité
        if overall_score >= 0.75:
            priority = PriorityLevel.CRITICAL
            timeline = "Immédiat (24-48h)"
        elif overall_score >= 0.55:
            priority = PriorityLevel.HIGH
            timeline = "Court terme (3-7 jours)"
        elif overall_score >= 0.35:
            priority = PriorityLevel.MEDIUM
            timeline = "Moyen terme (2-4 semaines)"
        else:
            priority = PriorityLevel.LOW
            timeline = "Long terme (suivi progressif)"
        
        # Détermination de l'approche
        if student.score >= 0.7 and location.score >= 0.6:
            approach = ApproachType.CAMPUS
        elif influence.score >= 0.7 and receptivity.score >= 0.6:
            approach = ApproachType.PARTNERSHIP
        elif overall_score >= 0.55:
            approach = ApproachType.PERSONAL
        elif overall_score >= 0.35:
            approach = ApproachType.GROUP
        else:
            approach = ApproachType.MASS
        
        # Détermination des canaux
        channels = []
        if not account_private:
            channels.append("DM Instagram")
            if activity.score >= 0.5:
                channels.append("Commentaires sur posts")
        if location.score >= 0.6:
            channels.append("Rencontre en personne")
        if student.score >= 0.6:
            channels.append("Événements campus")
        channels.append("Invitation événements église")
        
        # Ajustement si compte privé
        if account_private:
            channels = ["Demande de suivi Instagram"] + channels[1:]
        
        # Tonalité du message
        if student.score >= 0.6:
            message_tone = "Amical, jeune, authentique"
        elif influence.score >= 0.7:
            message_tone = "Professionnel, respectueux, collaboratif"
        elif receptivity.score >= 0.7:
            message_tone = "Fraternel, spirituel, encourageant"
        else:
            message_tone = "Chaleureux, non-intrusif, bienveillant"
        
        # Actions spécifiques
        specific_actions = self._build_specific_actions(
            priority,
            approach,
            receptivity,
            student,
            location,
            account_private
        )
        
        # Suivi recommandé
        if priority in [PriorityLevel.CRITICAL, PriorityLevel.HIGH]:
            follow_up = "Suivi hebdomadaire pendant 1 mois"
        elif priority == PriorityLevel.MEDIUM:
            follow_up = "Suivi bi-mensuel pendant 2 mois"
        else:
            follow_up = "Suivi mensuel, observation"
        
        # Commentaire de synthèse
        comment = self._build_recommendation_comment(
            priority,
            profile_type,
            receptivity,
            student,
            location,
            account_private
        )
        
        return ActionRecommendation(
            priority=priority,
            approach=approach,
            timeline=timeline,
            channels=channels,
            message_tone=message_tone,
            specific_actions=specific_actions,
            follow_up=follow_up,
            comment=comment
        )
    
    def _build_specific_actions(
        self,
        priority: PriorityLevel,
        approach: ApproachType,
        receptivity: ReceptivityAssessment,
        student: StudentAssessment,
        location: LocationAssessment,
        account_private: bool
    ) -> List[str]:
        """Construit la liste des actions spécifiques."""
        actions = []
        
        # Actions selon la priorité
        if priority == PriorityLevel.CRITICAL:
            if account_private:
                actions.append("1. Envoyer demande de suivi avec message personnalisé")
            else:
                actions.append("1. DM personnalisé basé sur contenu récent")
            actions.append("2. Proposer café/rencontre dans les 7 jours")
            actions.append("3. Partager témoignage pertinent")
            if student.is_student:
                actions.append("4. Inviter au prochain événement PSU/CMCI")
            else:
                actions.append("4. Inviter au culte dominical avec accueil VIP")
        
        elif priority == PriorityLevel.HIGH:
            if account_private:
                actions.append("1. Demande de suivi avec référence commune")
            else:
                actions.append("1. Interagir avec posts récents")
                actions.append("2. DM après 2-3 interactions")
            if student.is_student:
                actions.append("3. Inviter événement étudiant thématique")
            if location.score >= 0.6:
                actions.append("4. Proposer visite église lors d'événement spécial")
        
        elif priority == PriorityLevel.MEDIUM:
            actions.append("1. Liker et commenter posts pertinents")
            actions.append("2. Partager contenu inspirant en story/post")
            if student.is_student:
                actions.append("3. Inviter aux événements campus ouverts")
            else:
                actions.append("3. Inviter aux événements communautaires ouverts")
        
        else:  # LOW
            actions.append("1. Observation et interactions naturelles")
            actions.append("2. Partager contenu inspirant général")
            actions.append("3. Invitations événements grand public")
        
        return actions
    
    def _build_recommendation_comment(
        self,
        priority: PriorityLevel,
        profile_type: str,
        receptivity: ReceptivityAssessment,
        student: StudentAssessment,
        location: LocationAssessment,
        account_private: bool
    ) -> str:
        """Construit le commentaire de recommandation."""
        
        parts = []
        
        # Intro selon priorité
        if priority == PriorityLevel.CRITICAL:
            parts.append("🎯 CIBLE PRIORITAIRE ABSOLUE.")
        elif priority == PriorityLevel.HIGH:
            parts.append("✅ Cible à haute priorité.")
        elif priority == PriorityLevel.MEDIUM:
            parts.append("→ Cible intéressante pour approche progressive.")
        else:
            parts.append("→ Profil à suivre sur le long terme.")
        
        # Type de profil
        parts.append(f"Profil: {profile_type}.")
        
        # Points forts
        strengths = []
        if receptivity.score >= 0.7:
            strengths.append("excellente réceptivité spirituelle")
        if student.is_student and location.score >= 0.6:
            strengths.append("étudiant local")
        elif student.is_student:
            strengths.append("profil étudiant")
        elif location.score >= 0.7:
            strengths.append("très proche géographiquement")
        
        if strengths:
            parts.append(f"Points forts: {', '.join(strengths)}.")
        
        # Considération compte privé
        if account_private:
            parts.append("⚠️ Compte privé: commencer par demande de suivi.")
        
        # Stratégie recommandée
        if priority in [PriorityLevel.CRITICAL, PriorityLevel.HIGH]:
            parts.append("Stratégie: contact direct et personnalisé privilégié.")
        else:
            parts.append("Stratégie: approche progressive et bienveillante.")
        
        return " ".join(parts)


# ==================== Fonction utilitaire ====================

def generate_evangelization_synthesis(
    user: UserEntityDTO,
    scores: Dict[str, float],
    additional_metrics: Optional[Dict[str, Any]] = None,
    target_city: str = "rouen"
) -> EvangelizationSynthesis:
    """
    Fonction utilitaire pour générer une synthèse.
    
    Args:
        user: DTO de l'utilisateur
        scores: Scores calculés
        additional_metrics: Métriques additionnelles
        target_city: Ville cible
        
    Returns:
        Synthèse complète
        
    Example:
        >>> synthesis = generate_evangelization_synthesis(user, scores)
        >>> print(synthesis.recommendation.comment)
    """
    synthesizer = EvangelizationSynthesizer(target_city)
    return synthesizer.synthesize(user, scores, additional_metrics)