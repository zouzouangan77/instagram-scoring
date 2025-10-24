from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Dict, Any, Optional, List


class UserDataInput(BaseModel):
    """
    Données d'entrée pour le calcul de score d'un utilisateur.

    Peut contenir soit des champs simples, soit une structure JSON complète.
    """
    # Champs simples (rétrocompatibilité)
    user_id: Optional[str] = Field(None, description="ID de l'utilisateur")
    username: Optional[str] = Field(None, description="Nom d'utilisateur Instagram")
    followers_count: Optional[int] = Field(None, ge=0, description="Nombre de followers")
    following_count: Optional[int] = Field(None, ge=0, description="Nombre de comptes suivis")
    posts_count: Optional[int] = Field(None, ge=0, description="Nombre de posts")
    bio: Optional[str] = Field(None, description="Biographie de l'utilisateur")

    # Structure JSON complète (format Instagram API)
    # Renommé pour éviter le warning de shadow
    instagram_data: Optional[Dict[str, Any]] = Field(
        None,
        description="Données brutes Instagram API",
        alias="json"  # Accepte 'json' en entrée mais utilise 'instagram_data' en interne
    )

    # Posts de l'utilisateur (IMPORTANT pour scorers de contenu)
    posts: Optional[List[Dict[str, Any]]] = Field(
        None,
        description="Liste des posts de l'utilisateur avec caption, hashtags, etc."
    )

    # Champs additionnels pour scorers spécifiques
    recent_posts: Optional[List[Dict[str, Any]]] = Field(
        None,
        description="Alias pour posts (compatibilité)"
    )

    # Métadonnées
    metadata: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Métadonnées additionnelles"
    )

    # Configuration Pydantic V2
    model_config = ConfigDict(
        populate_by_name=True,  # Permet d'utiliser alias
        json_schema_extra={  # ✅ Remplace schema_extra
            "example": {
                "user_id": "123456789",
                "username": "example_user",
                "followers_count": 15000,
                "following_count": 500,
                "posts_count": 250,
                "bio": "✨ Passionate about life | 🙏 Faith-driven | 📸 Creator",
                "posts": [
                    {
                        "post_id": 1,
                        "caption": "Grateful for this beautiful day! 🙏",
                        "hashtags": ["blessed", "faith", "grateful"],
                        "likes_count": 150,
                        "comments_count": 20,
                        "created_at": "2024-05-06T13:21:38",
                        "media_type": "photo"
                    },
                    {
                        "post_id": 2,
                        "caption": "Le Seigneur vous bénisse! #faith #jesus",
                        "hashtags": ["faith", "jesus"],
                        "likes_count": 200,
                        "comments_count": 35,
                        "created_at": "2024-05-05T10:15:00",
                        "media_type": "photo"
                    }
                ],
                "json": {
                    "data": {
                        "user": {
                            "edge_followed_by": {"count": 15000},
                            "edge_follow": {"count": 500},
                            "edge_owner_to_timeline_media": {"count": 250}
                        }
                    }
                }
            }
        }
    )

    @field_validator('posts', 'recent_posts', mode='before')
    @classmethod
    def validate_posts_list(cls, v):
        """Valide que les posts sont bien une liste."""
        if v is None:
            return None
        if not isinstance(v, list):
            raise ValueError("posts doit être une liste")
        return v


class ScoreCalculationRequest(BaseModel):
    """Requête pour calculer des scores spécifiques."""
    user_data: UserDataInput
    scorer_names: Optional[List[str]] = Field(
        None,
        description="Liste des scorers à exécuter (tous si non spécifié)"
    )
    use_cache: Optional[bool] = Field(True, description="Utiliser le cache")
    include_metadata: bool = Field(False, description="Inclure les métadonnées d'exécution")


class BatchScoreRequest(BaseModel):
    """Requête pour calculer des scores en batch."""
    users_data: List[UserDataInput] = Field(
        ...,
        description="Liste des utilisateurs à scorer"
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

    @field_validator('users_data')
    @classmethod
    def validate_users_data(cls, v):
        if len(v) == 0:
            raise ValueError("La liste des utilisateurs ne peut pas être vide")
        if len(v) > 10000:
            raise ValueError("Maximum 10000 utilisateurs par batch")
        return v
