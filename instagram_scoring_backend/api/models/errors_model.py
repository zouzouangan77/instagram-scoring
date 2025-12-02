from pydantic import BaseModel, Field
from typing import Dict, Any, Optional


class ErrorDetail(BaseModel):
    """Détail d'une erreur."""
    code: int = Field(..., description="Code d'erreur HTTP")
    message: str = Field(..., description="Message d'erreur")
    timestamp: str = Field(..., description="Timestamp de l'erreur")
    details: Optional[Dict[str, Any]] = Field(None, description="Détails additionnels")


class ErrorResponse(BaseModel):
    """Réponse d'erreur standardisée."""
    error: ErrorDetail = Field(..., description="Détail de l'erreur")
