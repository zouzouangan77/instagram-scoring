from typing import  Optional, Any
from datetime import datetime
from pydantic import BaseModel


class UserEntityDTO(BaseModel):
    id: str
    name: Optional[str] = None
    biography: Optional[str] = None
    json: Optional[Any] = None
    nbFollowers: Optional[int] = None
    nbFollowings: Optional[int] = None
    nbPublications: Optional[int] = None
    instagramId: Optional[int] = None
    facebookId: Optional[int] = None
    category: Optional[str] = None
    externalUrl: Optional[str] = None
    profileUrl: Optional[str] = None
    hasInfo: Optional[bool] = None
    hasFollowerProcess: Optional[bool] = None
    hasFollowingProcess: Optional[bool] = None
    enable: Optional[bool] = None
    maxIdFollower: Optional[str] = None
    maxIdFollowing: Optional[str] = None
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    class Config:
        orm_mode = True

