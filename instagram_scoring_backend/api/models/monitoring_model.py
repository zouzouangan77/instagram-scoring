from pydantic import BaseModel, Field
from typing import Dict, Any, Optional


from api.models.enums_model import HealthStatus


class HealthCheckDetail(BaseModel):
    """Détail d'un check de santé."""
    status: str = Field(..., description="Statut du check")
    details: Optional[Dict[str, Any]] = Field(None, description="Détails additionnels")


class HealthCheckResponse(BaseModel):
    """Réponse du health check."""
    status: HealthStatus = Field(..., description="Statut global")
    timestamp: str = Field(..., description="Timestamp du check")
    checks: Dict[str, HealthCheckDetail] = Field(..., description="Détail des checks")
    uptime_seconds: float = Field(..., description="Uptime en secondes")


class MetricStats(BaseModel):
    """Statistiques d'une métrique."""
    count: int = Field(..., description="Nombre de mesures")
    mean: float = Field(..., description="Moyenne")
    median: float = Field(..., description="Médiane")
    min: float = Field(..., description="Minimum")
    max: float = Field(..., description="Maximum")
    p95: float = Field(..., description="95ème percentile")


class PipelineMetrics(BaseModel):
    """Métriques de performance du pipeline."""
    execution_metrics: Dict[str, MetricStats] = Field(..., description="Métriques d'exécution")
    error_metrics: Dict[str, int] = Field(..., description="Compteurs d'erreurs")
    configuration: Dict[str, Any] = Field(..., description="Configuration actuelle")