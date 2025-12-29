"""
Modèles de requête pour l'API de scoring.
"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Dict, Any, Optional, List

from db_data.models.post.post_entity_dto import PostEntityDTO
from db_data.models.user.user_entity_dto import UserEntityDTO

class UserDataInput(BaseModel):
    """
    Données d'entrée pour le calcul de score d'un utilisateur.
    
    IMPORTANT: Utilise maintenant UserEntityDTO et PostEntityDTO
    """
    # ✅ CHANGEMENT: Au lieu de champs plats, on accepte la structure DTO
    
    # Option 1: Passer directement un user_id pour lookup en base
    user_id: Optional[str] = Field(None, description="ID de l'utilisateur à scorer (lookup en base)")
    
    # Option 2: Passer les données complètes du DTO
    user_data: Optional[UserEntityDTO] = Field(
        None, 
        description="Données complètes UserEntityDTO (id, username, biography, nbFollowers, etc.)"
    )
    
    # Posts associés (optionnel si on lookup en base)
    posts: Optional[List[PostEntityDTO]] = Field(
        None,
        description="Liste des posts (PostEntityDTO) avec caption, hashtags, etc."
    )
    
    # Métadonnées
    fetch_posts: bool = Field(
        True,
        description="Si True et user_id fourni, récupère automatiquement les posts en base"
    )
    
    metadata: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Métadonnées additionnelles"
    )

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "user_id": "gavi_pierre_junior",
                "fetch_posts": True,
                # OU
                "user_data": {
                    "id": "gavi_pierre_junior",
                    "username": "Gavi Pierre Junior",
                    "biography": "✨ Étudiant en informatique | 🙏 Christ follower",
                    "nbFollowers": 15000,
                    "nbFollowing": 500,
                    "nbPosts": 250
                },
                "posts": [
                    {
                        "postId": "post123",
                        "caption": "Grateful for this beautiful day! 🙏",
                        "hashtags": ["blessed", "faith", "grateful"],
                        "nbLikes": 150,
                        "nbComments": 20
                    }
                ]
            }
        }
    )

    @field_validator('user_data', 'user_id', mode='before')
    @classmethod
    def validate_user_input(cls, v, info):
        """Valide qu'au moins user_id OU user_data est fourni."""
        # Cette validation sera complétée dans __init__
        return v


class ScoreCalculationRequest(BaseModel):
    """Requête pour calculer des scores spécifiques."""
    user_input: UserDataInput = Field(..., description="Données utilisateur ou ID")
    scorer_names: Optional[List[str]] = Field(
        None,
        description="Liste des scorers à exécuter (tous si non spécifié)"
    )
    use_cache: Optional[bool] = Field(True, description="Utiliser le cache")
    include_metadata: bool = Field(False, description="Inclure les métadonnées d'exécution")


class BatchScoreRequest(BaseModel):
    """Requête pour calculer des scores en batch."""
    users_input: List[UserDataInput] = Field(
        ...,
        description="Liste des utilisateurs à scorer (IDs ou données complètes)"
    )
    scorer_names: Optional[List[str]] = Field(
        None,
        description="Scorers à exécuter"
    )
    batch_size: Optional[int] = Field(
        100,
        ge=1,
        le=1000,
        description="Taille des sous-batches"
    )

    @field_validator('users_input')
    @classmethod
    def validate_users_input(cls, v):
        if len(v) == 0:
            raise ValueError("La liste des utilisateurs ne peut pas être vide")
        if len(v) > 10000:
            raise ValueError("Maximum 10000 utilisateurs par batch")
        return v
    

class BatchScoreFromDBRequest(BaseModel):
    """Requête pour calculer des scores en batch depuis la base de données."""
    limit: int = Field(
        100,
        ge=1,
        le=10000,
        description="Nombre maximum d'utilisateurs à récupérer et scorer"
    )
    offset: int = Field(
        0,
        ge=0,
        description="Offset pour la pagination"
    )
    scorer_names: Optional[List[str]] = Field(
        None,
        description="Scorers à exécuter (tous si None)"
    )
    batch_size: Optional[int] = Field(
        100,
        ge=1,
        le=1000,
        description="Taille des sous-batches pour le traitement"
    )
    fetch_posts: bool = Field(
        True,
        description="Récupérer les posts pour chaque utilisateur"
    )
    filter_criteria: Optional[Dict[str, Any]] = Field(
        None,
        description="Critères de filtrage optionnels (ex: {'min_followers': 1000})"
    )


class BatchSynthesisRequest(BaseModel):
    """
    Requête pour batch de synthèses avec user_ids fournis.
    """
    users_input: List[UserDataInput]
    target_city: str = "rouen"
    
    class Config:
        json_schema_extra = {
            "example": {
                "users_input": [
                    {"user_id": "john_doe", "fetch_posts": True},
                    {"user_id": "jane_smith", "fetch_posts": True}
                ],
                "target_city": "rouen"
            }
        }