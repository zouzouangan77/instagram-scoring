# src/mappers/post_dto_mapper.py
from typing import List
from .post_entity import PostEntity
from .post_entity_dto import PostEntityDTO


class PostEntityDtoMapper:
    @staticmethod
    def to_dto(entity: PostEntity) -> PostEntityDTO:
        return PostEntityDTO(
            id=str(entity.id),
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
            postedAt=entity.postedAt,
            instagramId=entity.instagramId,
            json=entity.json_data,
            userId=entity.userId,
            igPostId=entity.igPostId,
        )

    @staticmethod
    def to_dto_list(entities: List[PostEntity]) -> List[PostEntityDTO]:
        return [PostEntityDtoMapper.to_dto(e) for e in entities]
