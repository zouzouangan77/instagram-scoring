from datetime import datetime, time
from typing import Optional, Any, List, Dict
from pydantic import BaseModel, ConfigDict, Field


class PostEntityDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True) 

    id: int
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
    location: Optional[Dict[str, Any]] = None
    mentions: Optional[List[str]] = None
    isVideo: Optional[bool] = None
    videoDuration: Optional[time] = None
    children: Optional[Any] = None
    hasDetailedInfo: Optional[bool] = None
    posted_at: Optional[datetime] = Field(default=None, alias='posted_at')
    instagramId: Optional[int] = None
    json_data: Optional[Dict[str, Any]] = Field(default=None, alias='json')
    userId: Optional[str] = None
    igPostId: Optional[str] = None

    # Alias pour compatibilité
    @property
    def postedAt(self) -> datetime:
        """Alias pour posted_at (compatibilité)."""
        return self.posted_at
    
    @property
    def igPostId(self) -> str:
        """Alias pour postId (compatibilité)."""
        return self.postId

