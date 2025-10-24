from datetime import datetime
from typing import Optional, Any, List
from pydantic import BaseModel


class PostEntityDTO(BaseModel):
    id: str
    caption: Optional[str] = None
    hashtags: Optional[List[str]] = None
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None
    shortcode: Optional[str] = None
    mediaType: Optional[str] = None
    mediaUrl: Optional[str] = None
    thumbnailUrl: Optional[str] = None
    likesCount: Optional[int] = None
    commentsCount: Optional[int] = None
    location: Optional[str] = None
    mentions: Optional[List[str]] = None
    isVideo: Optional[bool] = None
    videoDuration: Optional[float] = None
    children: Optional[Any] = None
    hasDetailedInfo: Optional[bool] = None
    postedAt: Optional[datetime] = None
    instagramId: Optional[str] = None
    json: Optional[Any] = None
    userId: Optional[str] = None
    igPostId: Optional[str] = None

    class Config:
        orm_mode = True
