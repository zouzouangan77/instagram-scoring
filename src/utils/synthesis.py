# src/scoring/synthesis/evangelization_synthesis.py

"""
Synthèse du potentiel d'évangélisation - VERSION FINALE.

Cette classe génère un rapport structuré et interprétable pour guider
les actions d'évangélisation, en s'appuyant sur les scores individuels calculés.
"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict
from enum import Enum
import logging
import numpy as np

import pandas as pd
from io import BytesIO, StringIO
from fastapi.responses import StreamingResponse
import numpy as np
from typing import List, Dict, Any
from datetime import datetime

from db_data.models.user.user_entity_dto import UserEntityDTO

logger = logging.getLogger(__name__)


class PriorityLevel(str, Enum):
    """Niveaux de priorité pour l'évangélisation."""
    CRITICAL = "CRITIQUE"
    HIGH = "ÉLEVÉE"
    MEDIUM = "MOYENNE"
    LOW = "FAIBLE"


class ApproachType(str, Enum):
    """Types d'approche recommandés."""
    PERSONAL = "Contact personnel"
    GROUP = "Événement de groupe"
    MASS = "Communication de masse"
    CAMPUS = "Stratégie campus"
    PARTNERSHIP = "Partenariat/Collaboration"


@dataclass
class ReceptivityAssessment:
    """Évaluation de la réceptivité spirituelle."""
    score: float
    level: str  # "Très élevée", "Élevée", "Modérée", "Faible"
    comment: str
    
    @staticmethod
    def from_score(score: float, religious_score: float, sentiment_score: float) -> 'ReceptivityAssessment':
        """Génère l'évaluation depuis les scores."""
        if score >= 0.7:
            level = "Très élevée"
            comment = (
                f"Excellent profil spirituel (score: {score:.0%}). "
                f"Contenu religieux très présent ({religious_score:.0%}) "
                f"avec tonalité spirituelle positive ({sentiment_score:.0%}). "
                f"Personne déjà engagée dans une démarche de foi."
            )
        elif score >= 0.5:
            level = "Élevée"
            comment = (
                f"Bonne réceptivité spirituelle (score: {score:.0%}). "
                f"Présence de contenu religieux ({religious_score:.0%}) "
                f"et sensibilité spirituelle marquée ({sentiment_score:.0%}). "
                f"Ouverture claire aux échanges sur la foi."
            )
        elif score >= 0.3:
            level = "Modérée"
            comment = (
                f"Réceptivité modérée (score: {score:.0%}). "
                f"Quelques indicateurs spirituels présents. "
                f"Approche progressive recommandée avec contenu inspirant."
            )
        else:
            level = "Faible"
            comment = (
                f"Réceptivité limitée (score: {score:.0%}). "
                f"Peu d'indicateurs spirituels dans le profil. "
                f"Nécessite une approche très douce et non-intrusive, "
                f"en privilégiant les témoignages authentiques."
            )
        
        return ReceptivityAssessment(score=score, level=level, comment=comment)
    


@dataclass
class StudentAssessment:
    """Évaluation du profil étudiant."""
    score: float
    is_student: bool
    level: str  # "Confirmé", "Probable", "Peu probable", "Non-étudiant"
    comment: str
    
    @staticmethod
    def from_score(score: float) -> 'StudentAssessment':
        """Génère l'évaluation depuis le score."""
        if score >= 0.7:
            is_student = True
            level = "Confirmé"
            comment = (
                f"Profil étudiant confirmé (score: {score:.0%}). "
                f"Vocabulaire, activités et indicateurs d'âge cohérents. "
                f"Cible prioritaire pour les actions campus et groupes de jeunes."
            )
        elif score >= 0.5:
            is_student = True
            level = "Probable"
            comment = (
                f"Profil probablement étudiant (score: {score:.0%}). "
                f"Plusieurs indicateurs présents. "
                f"À inclure dans les stratégies campus."
            )
        elif score >= 0.3:
            is_student = False
            level = "Peu probable"
            comment = (
                f"Profil peu compatible avec un étudiant (score: {score:.0%}). "
                f"Quelques indicateurs mais pas de confirmation nette."
            )
        else:
            is_student = False
            level = "Non-étudiant"
            comment = (
                f"Profil non-étudiant (score: {score:.0%}). "
                f"Vocabulaire et activités orientés vers adulte actif."
            )
        
        return StudentAssessment(
            score=score,
            is_student=is_student,
            level=level,
            comment=comment
        )


@dataclass
class InfluenceAssessment:
    """Évaluation de l'influence."""
    score: float
    level: str  # "Mega", "Macro", "Micro", "Nano", "Standard"
    followers_count: int
    comment: str
    
    @staticmethod
    def from_score(score: float, followers: int, ratio: float) -> 'InfluenceAssessment':
        """Génère l'évaluation depuis les métriques."""
        if score >= 0.8:
            level = "Mega-influenceur"
            comment = (
                f"Influenceur majeur (score: {score:.0%}). "
                f"{followers:,} followers avec ratio {ratio:.1f}. "
                f"Capacité à toucher une large audience. "
                f"Opportunité de partenariat ou collaboration ministry."
            )
        elif score >= 0.6:
            level = "Macro-influenceur"
            comment = (
                f"Influenceur établi (score: {score:.0%}). "
                f"{followers:,} followers. "
                f"Bonne portée pour amplifier le message. "
                f"Contact personnalisé recommandé."
            )
        elif score >= 0.4:
            level = "Micro-influenceur"
            comment = (
                f"Micro-influenceur (score: {score:.0%}). "
                f"{followers:,} followers avec communauté engagée. "
                f"Potentiel d'impact dans son cercle proche."
            )
        elif score >= 0.2:
            level = "Nano-influenceur"
            comment = (
                f"Audience modeste (score: {score:.0%}). "
                f"{followers:,} followers. "
                f"Impact limité mais relations authentiques possibles."
            )
        else:
            level = "Utilisateur standard"
            comment = (
                f"Profil personnel standard (score: {score:.0%}). "
                f"{followers:,} followers. "
                f"Approche one-to-one privilégiée."
            )
        
        return InfluenceAssessment(
            score=score,
            level=level,
            followers_count=followers,
            comment=comment
        )


@dataclass
class ActivityAssessment:
    """Évaluation de l'activité du compte."""
    score: float
    level: str  # "Très actif", "Actif", "Modéré", "Faible", "Inactif"
    posts_per_week: float
    comment: str
    
    @staticmethod
    def from_score(score: float, posts_per_week: float) -> 'ActivityAssessment':
        """Génère l'évaluation depuis les métriques."""
        if score >= 0.8:
            level = "Très actif"
            comment = (
                f"Compte très actif (score: {score:.0%}). "
                f"~{posts_per_week:.1f} posts/semaine. "
                f"Engagement régulier, bonne réactivité attendue."
            )
        elif score >= 0.6:
            level = "Actif"
            comment = (
                f"Compte actif (score: {score:.0%}). "
                f"~{posts_per_week:.1f} posts/semaine. "
                f"Présence régulière sur la plateforme."
            )
        elif score >= 0.4:
            level = "Modéré"
            comment = (
                f"Activité modérée (score: {score:.0%}). "
                f"~{posts_per_week:.1f} posts/semaine. "
                f"Utilisation standard d'Instagram."
            )
        elif score >= 0.2:
            level = "Faible"
            comment = (
                f"Faible activité (score: {score:.0%}). "
                f"~{posts_per_week:.1f} posts/semaine. "
                f"Réactivité possiblement limitée."
            )
        else:
            level = "Inactif"
            comment = (
                f"Compte quasi-inactif (score: {score:.0%}). "
                f"Très peu de publications récentes. "
                f"Vérifier si le compte est toujours utilisé."
            )
        
        return ActivityAssessment(
            score=score,
            level=level,
            posts_per_week=posts_per_week,
            comment=comment
        )


@dataclass
class LocationAssessment:
    """Évaluation de la localisation géographique."""
    score: float
    target_city: str
    level: str  # "Local confirmé", "Proximité", "Région", "Distant"
    comment: str
    
    @staticmethod
    def from_score(score: float, target_city: str) -> 'LocationAssessment':
        """Génère l'évaluation depuis le score."""
        city_name = target_city.replace('_', ' ').title()
        
        if score >= 0.7:
            level = "Local confirmé"
            comment = (
                f"Profil local {city_name} confirmé (score: {score:.0%}). "
                f"Présence forte d'indicateurs géographiques dans posts et bio. "
                f"Rencontres en personne fortement recommandées. "
                f"Inviter aux événements locaux de l'église."
            )
        elif score >= 0.5:
            level = "Proximité"
            comment = (
                f"Profil proche de {city_name} (score: {score:.0%}). "
                f"Plusieurs indicateurs de la région présents. "
                f"Rencontres possibles lors d'événements régionaux."
            )
        elif score >= 0.3:
            level = "Région"
            comment = (
                f"Profil régional (score: {score:.0%}). "
                f"Quelques liens avec la région de {city_name}. "
                f"Contact principalement via réseaux sociaux."
            )
        else:
            level = "Distant"
            comment = (
                f"Profil distant de {city_name} (score: {score:.0%}). "
                f"Peu d'indicateurs géographiques locaux. "
                f"Interaction limitée aux réseaux sociaux et contenu en ligne."
            )
        
        return LocationAssessment(
            score=score,
            target_city=city_name,
            level=level,
            comment=comment
        )


@dataclass
class AuthorityAssessment:
    """Évaluation de l'autorité/crédibilité du compte."""
    score: float
    is_verified: bool
    is_business: bool
    level: str  # "Haute autorité", "Autorité modérée", "Standard", "Faible"
    comment: str
    
    @staticmethod
    def from_score(
        score: float,
        is_verified: bool,
        is_business: bool,
        has_url: bool
    ) -> 'AuthorityAssessment':
        """Génère l'évaluation depuis les métriques."""
        badges = []
        if is_verified:
            badges.append("✓ Vérifié")
        if is_business:
            badges.append("💼 Business")
        if has_url:
            badges.append("🔗 Site web")
        
        badge_text = " | ".join(badges) if badges else "Profil standard"
        
        if score >= 0.7:
            level = "Haute autorité"
            comment = (
                f"Compte à haute crédibilité (score: {score:.0%}). "
                f"{badge_text}. "
                f"Profil professionnel reconnu et crédible. "
                f"Opportunité de collaboration ou témoignage public."
            )
        elif score >= 0.5:
            level = "Autorité modérée"
            comment = (
                f"Compte établi (score: {score:.0%}). "
                f"{badge_text}. "
                f"Bonne crédibilité, profil complet et professionnel."
            )
        elif score >= 0.3:
            level = "Standard"
            comment = (
                f"Compte personnel standard (score: {score:.0%}). "
                f"{badge_text}. "
                f"Profil basique mais authentique."
            )
        else:
            level = "Faible"
            comment = (
                f"Autorité limitée (score: {score:.0%}). "
                f"{badge_text}. "
                f"Profil peu développé. Vérifier l'authenticité avant contact."
            )
        
        return AuthorityAssessment(
            score=score,
            is_verified=is_verified,
            is_business=is_business,
            level=level,
            comment=comment
        )


@dataclass
class ActionRecommendation:
    """Recommandation d'action concrète."""
    priority: PriorityLevel
    approach: ApproachType
    timeline: str  # "Immédiat (24-48h)", "Court terme (1 semaine)", etc.
    channels: List[str]
    message_tone: str
    specific_actions: List[str]
    follow_up: str
    comment: str


@dataclass
class EvangelizationSynthesis:
    """
    Synthèse complète du potentiel d'évangélisation.
    
    Cette structure contient toutes les évaluations et recommandations
    pour guider la stratégie d'évangélisation.
    """
    # Identifiants
    user_id: str
    username: str
    
    # Statut du compte
    account_private: bool
    
    # Évaluations détaillées
    receptivity: ReceptivityAssessment
    student: StudentAssessment
    influence: InfluenceAssessment
    activity: ActivityAssessment
    location: LocationAssessment
    authority: AuthorityAssessment
    
    # Recommandation finale
    recommendation: ActionRecommendation
    
    # Métadonnées
    overall_score: float
    profile_type: str
    computed_at: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit la synthèse en dictionnaire."""
        return asdict(self)
    
    def to_summary_dict(self) -> Dict[str, Any]:
        """Retourne un résumé concis pour affichage rapide."""
        return {
            'user_id': self.user_id,
            'username': self.username,
            'account_private': self.account_private,
            'overall_score': self.overall_score,
            'profile_type': self.profile_type,
            'priority': self.recommendation.priority.value,
            'approach': self.recommendation.approach.value,
            'timeline': self.recommendation.timeline,
            'receptivity_level': self.receptivity.level,
            'is_student': self.student.is_student,
            'is_local': self.location.score >= 0.7,
            'influence_level': self.influence.level
        }


def convert_numpy_types(obj):
    """Convertit récursivement les types NumPy en types Python natifs."""
    if isinstance(obj, dict):
        return {k: convert_numpy_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_types(item) for item in obj]
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj





def sanitize_for_dataframe(data: Any) -> Any:
    """Convertit les types NumPy en types Python natifs pour DataFrame."""
    if isinstance(data, dict):
        return {k: sanitize_for_dataframe(v) for k, v in data.items()}
    elif isinstance(data, (list, tuple)):
        return [sanitize_for_dataframe(item) for item in data]
    elif isinstance(data, (np.bool_, np.bool)):
        return bool(data)
    elif isinstance(data, np.integer):
        return int(data)
    elif isinstance(data, np.floating):
        return float(data)
    elif isinstance(data, np.ndarray):
        return data.tolist()
    elif pd.isna(data):
        return None
    return data


def create_csv_response(data: List[Dict], filename: str = "export.csv") -> StreamingResponse:
    """
    Crée une réponse FastAPI avec un fichier CSV.
    
    Args:
        data: Liste de dictionnaires à exporter
        filename: Nom du fichier CSV
    
    Returns:
        StreamingResponse avec le CSV
    """
    # Sanitize data
    sanitized_data = [sanitize_for_dataframe(row) for row in data]
    
    # Créer DataFrame
    df = pd.DataFrame(sanitized_data)
    
    # Convertir en CSV
    output = StringIO()
    df.to_csv(output, index=False, encoding='utf-8-sig')  # utf-8-sig pour Excel
    output.seek(0)
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
            "Content-Type": "text/csv; charset=utf-8"
        }
    )


def create_excel_response(
    data: List[Dict], 
    filename: str = "export.xlsx",
    sheet_name: str = "Données"
) -> StreamingResponse:
    """
    Crée une réponse FastAPI avec un fichier Excel.
    
    Args:
        data: Liste de dictionnaires à exporter
        filename: Nom du fichier Excel
        sheet_name: Nom de la feuille Excel
    
    Returns:
        StreamingResponse avec le fichier Excel
    """
    # Sanitize data
    sanitized_data = [sanitize_for_dataframe(row) for row in data]
    
    # Créer DataFrame
    df = pd.DataFrame(sanitized_data)
    
    # Créer buffer Excel
    output = BytesIO()
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name=sheet_name, index=False)
        
        # Optionnel: Auto-ajuster les colonnes
        worksheet = writer.sheets[sheet_name]
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width
    
    output.seek(0)
    
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
        }
    )


def create_multi_sheet_excel(
    sheets_data: Dict[str, List[Dict]], 
    filename: str = "export_multi.xlsx"
) -> StreamingResponse:
    """
    Crée un fichier Excel avec plusieurs feuilles.
    
    Args:
        sheets_data: Dictionnaire {nom_feuille: liste_de_données}
        filename: Nom du fichier Excel
    
    Returns:
        StreamingResponse avec le fichier Excel multi-feuilles
    """
    output = BytesIO()
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        for sheet_name, data in sheets_data.items():
            # Sanitize data
            sanitized_data = [sanitize_for_dataframe(row) for row in data]
            df = pd.DataFrame(sanitized_data)
            
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            
            # Auto-ajuster colonnes
            worksheet = writer.sheets[sheet_name]
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width
    
    output.seek(0)
    
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
        }
    )
