"""
Modèles pour l'authentification et la gestion des utilisateurs.
"""

from ast import List
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class UserRegister(BaseModel):
    """Modèle pour l'enregistrement d'un nouvel utilisateur."""
    email: EmailStr = Field(..., description="Email de l'utilisateur")
    password: str = Field(..., min_length=8, description="Mot de passe (min 8 caractères)")
    firstname: Optional[str] = Field(None, min_length=2, max_length=50)
    lastname: Optional[str] = Field(None, min_length=2, max_length=50)
    
    class Config:
        example = {
            "email": "user@example.com",
            "password": "SecurePassword123",
            "firstname": "John!",
            "lastname": " Doe"
        }


class UserLogin(BaseModel):
    """Modèle pour la connexion d'un utilisateur."""
    email: EmailStr = Field(..., description="Email de l'utilisateur")
    password: str = Field(..., description="Mot de passe")

    class Config:
        example = {
            "email": "user@example.com",
            "password": "SecurePassword123!"
        }


class UserResponse(BaseModel):
    """Modèle de réponse utilisateur (sans mot de passe)."""
    id: int
    email: str
    firstname: Optional[str]
    lastname: Optional[str]
    roles: list[str] = Field(default_factory=lambda: ["USER"])
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        schema_extra = {
            "example": {
                "id": 1,
                "email": "user@example.com",
                "firstname": "John",
                "lastname": "Doe",
                "roles": ["USER"],
                "created_at": "2024-12-04T10:30:00",
                "updated_at": "2024-12-04T10:30:00"
            }
        }



class TokenResponse(BaseModel):
    """Modèle de réponse pour les tokens."""
    access_token: str = Field(..., description="Token d'accès JWT")
    refresh_token: str = Field(..., description="Token de rafraîchissement")
    token_type: str = Field(default="bearer", description="Type de token")
    expires_in: int = Field(..., description="Durée de vie du token en secondes")

    class Config:
        example = {
            "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
            "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
            "token_type": "bearer",
            "expires_in": 3600
        }


class TokenRefresh(BaseModel):
    """Modèle pour le rafraîchissement du token."""
    refresh_token: str = Field(..., description="Token de rafraîchissement")

    class Config:
        example = {
            "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
        }


class TokenPayload(BaseModel):
    """Modèle du contenu du JWT."""
    sub: str  # user_id
    email: str
    username: str
    role: str
    exp: int
    iat: int
    type: str  # "access" ou "refresh"


class AuthResponse(BaseModel):
    """Modèle de réponse générique pour l'authentification."""
    success: bool
    message: str
    data: Optional[dict] = None
    timestamp: datetime = Field(default_factory=datetime.now)

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Connexion réussie",
                "data": {
                    "user": {
                        "id": 1,
                        "email": "user@example.com",
                        "firstname": "John",
                        "lastname": "Doe",
                        "roles": ["user"],
                        "created_at": "2024-12-04T10:30:00",
                        "updated_at": "2024-12-04T10:30:00"
                    },
                    "tokens": {
                        "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                        "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                        "token_type": "bearer",
                        "expires_in": 3600
                    }
                },
                "timestamp": "2024-12-04T10:30:00"
            }
        }


class ChangePassword(BaseModel):
    """Modèle pour le changement de mot de passe."""
    current_password: str = Field(..., description="Mot de passe actuel")
    new_password: str = Field(..., min_length=8, description="Nouveau mot de passe")
    confirm_password: str = Field(..., description="Confirmation du nouveau mot de passe")

    class Config:
        example = {
            "current_password": "OldPassword123!",
            "new_password": "NewPassword456!",
            "confirm_password": "NewPassword456!"
        }


class PasswordReset(BaseModel):
    """Modèle pour la réinitialisation du mot de passe."""
    email: EmailStr = Field(..., description="Email de l'utilisateur")

    class Config:
        example = {
            "email": "user@example.com"
        }


class PasswordResetConfirm(BaseModel):
    """Modèle pour confirmer la réinitialisation du mot de passe."""
    token: str = Field(..., description="Token de réinitialisation")
    new_password: str = Field(..., min_length=8, description="Nouveau mot de passe")
    confirm_password: str = Field(..., description="Confirmation du nouveau mot de passe")

    class Config:
        example = {
            "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
            "new_password": "NewPassword456!",
            "confirm_password": "NewPassword456!"
        }
