"""
DTO pour les utilisateurs authentifiés.
"""

from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class AccountDTO(BaseModel):
    """DTO pour les utilisateurs authentifiés."""
    
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
    
    id: Optional[int] = None
    email: EmailStr
    password: Optional[str] = None 
    firstname: Optional[str] = None
    lastname: Optional[str] = None
    roles: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = Field(None, alias='createdAt')
    updated_at: Optional[datetime] = Field(None, alias='updatedAt')


class AccountCreateDTO(BaseModel):
    """DTO pour créer un utilisateur."""
    
    email: EmailStr
    password: str = Field(..., min_length=8)
    firstname: Optional[str] = Field(None, min_length=2, max_length=50)
    lastname: Optional[str] = Field(None, min_length=2, max_length=50)
    roles: List[str] = Field(default_factory=lambda: ["user"])


class AccountUpdateDTO(BaseModel):
    """DTO pour mettre à jour un utilisateur."""
    
    firstname: Optional[str] = Field(None, min_length=2, max_length=50)
    lastname: Optional[str] = Field(None, min_length=2, max_length=50)
    roles: Optional[List[str]] = None


class AccountResponseDTO(BaseModel):
    """DTO pour les réponses API (sans password)."""
    
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
    
    id: int
    email: EmailStr
    firstname: Optional[str] = None
    lastname: Optional[str] = None
    roles: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = Field(None, alias='createdAt')
    updated_at: Optional[datetime] = Field(None, alias='updatedAt')