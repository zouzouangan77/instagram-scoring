from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List


from api.models.enums_model import InfluenceTier


class ScoreComponent(BaseModel):
    """Détail d'un composant de score."""
    raw_value: Optional[float] = Field(None, description="Valeur brute")
    normalized_score: float = Field(..., ge=0, le=1, description="Score normalisé")
    weight: float = Field(..., description="Poids du composant")
    weighted_contribution: float = Field(..., description="Contribution pondérée au score final")


class ScoreBreakdown(BaseModel):
    """Décomposition détaillée d'un score."""
    final_score: float = Field(..., ge=0, le=1, description="Score final")
    components: Dict[str, ScoreComponent] = Field(..., description="Détail des composants")


class ScoreResponse(BaseModel):
    """Réponse contenant les scores calculés."""
    user_id: Optional[str] = Field(None, description="ID de l'utilisateur")
    scores: Dict[str, float] = Field(..., description="Dictionnaire des scores calculés")
    timestamp: str = Field(..., description="Timestamp du calcul")
    version: str = Field(..., description="Version du système de scoring")
    execution_time_seconds: float = Field(..., description="Temps d'exécution en secondes")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Métadonnées d'exécution")
    error: Optional[str] = Field(None, description="Message d'erreur si applicable")


class InfluenceAnalysisResponse(BaseModel):
    """Réponse d'analyse d'influence détaillée."""
    influence_score: float = Field(..., ge=0, le=1, description="Score d'influence")
    tier: InfluenceTier = Field(..., description="Niveau d'influence")
    tier_description: str = Field(..., description="Description du niveau")
    follower_count: int = Field(..., ge=0, description="Nombre de followers")
    score_breakdown: ScoreBreakdown = Field(..., description="Décomposition du score")
    strengths: List[str] = Field(..., description="Points forts")
    weaknesses: List[str] = Field(..., description="Points faibles")
    recommendations: List[str] = Field(..., description="Recommandations d'amélioration")
    percentile_estimate: int = Field(..., ge=0, le=100, description="Percentile estimé")


class BatchScoreResponse(BaseModel):
    """Réponse pour un calcul en batch."""
    total_users: int = Field(..., description="Nombre total d'utilisateurs")
    successful: int = Field(..., description="Nombre de calculs réussis")
    failed: int = Field(..., description="Nombre d'échecs")
    results: List[ScoreResponse] = Field(..., description="Liste des résultats")
    total_execution_time_seconds: float = Field(..., description="Temps total d'exécution")
