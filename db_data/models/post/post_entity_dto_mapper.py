# db_data/models/post/post_entity_dto_mapper.py

from typing import List
from .post_entity import PostEntity
from .post_entity_dto import PostEntityDTO


class PostEntityDtoMapper:
    """Mapper entre PostEntity et PostEntityDTO."""
    
    @staticmethod
    def to_dto(entity: PostEntity) -> PostEntityDTO:
        """
        Convertit une entité en DTO.
        
        Args:
            entity: Entité PostEntity
            
        Returns:
            DTO PostEntityDTO
        """
        return PostEntityDTO(
            id=entity.id,
            caption=entity.caption,
            hashtags=entity.hashtags,
            createdAt=entity.createdAt,
            updatedAt=entity.updatedAt,
            shortcode=entity.shortcode,
            mediaType=entity.mediaType,
            mediaUrl=entity.mediaUrl,
            thumbnailUrl=entity.thumbnailUrl,
            likesCount=entity.likesCount,
            commentsCount=entity.commentsCount,
            location=entity.location,
            mentions=entity.mentions,
            isVideo=entity.isVideo,
            videoDuration=entity.videoDuration,
            children=entity.children,
            hasDetailedInfo=entity.hasDetailedInfo,
            posted_at=entity.postedAt, 
            instagramId=entity.instagramId,
            json_data=entity.json_data,  
            userId=entity.userId,
            postId=entity.igPostId  
        )
    
    @staticmethod
    def to_dto_list(entities: List[PostEntity]) -> List[PostEntityDTO]:
        """
        Convertit une liste d'entités en liste de DTOs.
        
        Args:
            entities: Liste d'entités PostEntity
            
        Returns:
            Liste de DTOs PostEntityDTO
        """
        return [PostEntityDtoMapper.to_dto(entity) for entity in entities]
    
    @staticmethod
    def from_dto_to_entity(dto: PostEntityDTO) -> PostEntity:
        """
        Convertit un DTO en entité (pour insertion).
        
        Args:
            dto: DTO PostEntityDTO
            
        Returns:
            Entité PostEntity
        """
        entity = PostEntity()
        entity.id = dto.id
        entity.caption = dto.caption
        entity.hashtags = dto.hashtags
        entity.createdAt = dto.createdAt
        entity.updatedAt = dto.updatedAt
        entity.shortcode = dto.shortcode
        entity.mediaType = dto.mediaType
        entity.mediaUrl = dto.mediaUrl
        entity.thumbnailUrl = dto.thumbnailUrl
        entity.likesCount = dto.likesCount
        entity.commentsCount = dto.commentsCount
        entity.location = dto.location
        entity.mentions = dto.mentions
        entity.isVideo = dto.isVideo
        entity.videoDuration = dto.videoDuration
        entity.children = dto.children
        entity.hasDetailedInfo = dto.hasDetailedInfo
        entity.postedAt = dto.posted_at
        entity.instagramId = dto.instagramId
        entity.json_data = dto.json_data
        entity.userId = dto.userId
        entity.igPostId = dto.igPostId
        
        return entity