from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List


from api.models.enums_model import ScorerCategory


class ScorerMetadata(BaseModel):
    """Métadonnées d'un scorer."""
    class_name: str = Field(..., description="Nom de la classe")
    module: str = Field(..., description="Module Python")
    category: ScorerCategory = Field(..., description="Catégorie du scorer")
    description: str = Field(..., description="Description")
    required_fields: List[str] = Field(..., description="Champs requis")
    output_range: tuple = Field(..., description="Range de sortie du score")
    dependencies: List[str] = Field(..., description="Dépendances")


class ScorerInfo(BaseModel):
    """Informations sur un scorer."""
    name: str = Field(..., description="Nom du scorer")
    enabled: bool = Field(..., description="Scorer activé")
    version: str = Field(..., description="Version")
    metadata: Optional[ScorerMetadata] = Field(None, description="Métadonnées")
    performance: Optional[Dict[str, Any]] = Field(None, description="Métriques de performance")


class ScorerListResponse(BaseModel):
    """Liste des scorers disponibles."""
    total_scorers: int = Field(..., description="Nombre total de scorers")
    scorers: List[ScorerInfo] = Field(..., description="Liste des scorers")
    categories: Dict[str, int] = Field(..., description="Nombre de scorers par catégorie")
