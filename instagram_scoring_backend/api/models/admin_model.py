from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List


class CacheOperation(BaseModel):
    """Opération sur le cache."""
    operation: str = Field(..., description="Type d'opération (clear, invalidate)")
    target: Optional[str] = Field(None, description="Cible spécifique (user_id, scorer_name)")


class CacheOperationResponse(BaseModel):
    """Réponse d'une opération sur le cache."""
    success: bool = Field(..., description="Succès de l'opération")
    operation: str = Field(..., description="Opération effectuée")
    message: str = Field(..., description="Message de résultat")
    items_affected: Optional[int] = Field(None, description="Nombre d'éléments affectés")


class ConfigUpdateRequest(BaseModel):
    """Requête de mise à jour de configuration."""
    config_name: str = Field(..., description="Nom de la configuration")
    config_data: Dict[str, Any] = Field(..., description="Nouvelles données de configuration")
    reload_scorers: bool = Field(True, description="Recharger les scorers après mise à jour")


class ConfigUpdateResponse(BaseModel):
    """Réponse de mise à jour de configuration."""
    success: bool = Field(..., description="Succès de la mise à jour")
    config_name: str = Field(..., description="Configuration mise à jour")
    message: str = Field(..., description="Message de résultat")
    reloaded_scorers: Optional[List[str]] = Field(None, description="Scorers rechargés")
