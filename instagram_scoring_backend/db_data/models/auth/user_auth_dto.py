"""
DTO pour les utilisateurs authentifiés.
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserAuthDTO(BaseModel):
    """DTO pour les utilisateurs authentifiés."""
    
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
    
    id: str
    email: EmailStr
    username: str
    hashed_password: str 
    full_name: Optional[str] = None
    is_active: bool = True
    is_verified: bool = False
    role: str = "user"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    failed_login_attempts: int = 0
    locked_until: Optional[datetime] = None


class UserAuthCreateDTO(BaseModel):
    """DTO pour créer un utilisateur."""
    
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None
    role: str = Field(default="user", pattern="^(user|moderator|admin)$")


class UserAuthUpdateDTO(BaseModel):
    """DTO pour mettre à jour un utilisateur."""
    
    full_name: Optional[str] = None
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None
    role: Optional[str] = Field(None, pattern="^(user|moderator|admin)$")
