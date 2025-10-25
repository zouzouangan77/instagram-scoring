from typing import  Optional, Any
from datetime import datetime
from pydantic import BaseModel,ConfigDict, Field


class UserEntityDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True,populate_by_name=True)
    id: str
    name: Optional[str] = None
    biography: Optional[str] = None
    json_data: Optional[Any] = Field(default=None, alias='json')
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

    

