from typing import List

from .user_entity_dto import UserEntityDTO
from .user_entity import UserEntity

class UserEntityDtoMapper:
    @staticmethod
    def to_dto(user: UserEntity) -> UserEntityDTO:
        """
        Convertit une entité en DTO.
        
        Args:
            entity: Entité UserEntity
            
        Returns:
            DTO UserEntityDTO
        """
        return UserEntityDTO(
            id=str(user.id),
            name=user.username,
            biography=user.bio,
            json_data=user.json_data,
            nbFollowers=user.nbFollowers,
            nbFollowings=user.nbFollowings,
            nbPublications=user.nbPublications,
            instagramId=user.instagramId,
            facebookId=user.facebookId,
            category=user.category,
            externalUrl=user.externalUrl,
            profileUrl=user.profileUrl,
            hasInfo=user.hasInfo,
            hasFollowerProcess=user.hasFollowerProcess,
            hasFollowingProcess=user.hasFollowingProcess,
            enable=user.enable,
            maxIdFollower=user.maxIdFollower,
            maxIdFollowing=user.maxIdFollowing,
            createdAt=user.createdAt,
            updatedAt=user.updatedAt,
        )

    @staticmethod
    def to_dto_list(users: List[UserEntity]) -> List[UserEntityDTO]:
        """
        Convertit une liste d'entités en liste de DTOs.
        
        Args:
            entities: Liste d'entités PostEUserEntityntity
            
        Returns:
            Liste de DTOs UserEntityDTO
        """
        return [UserEntityDtoMapper.to_dto(u) for u in users]
    
    @staticmethod
    def from_dto_to_entity(dto: UserEntityDTO) -> UserEntity:
        """
        Convertit un DTO en entité (pour insertion).
        
        Args:
            dto: DTO UserEntityDTO
            
        Returns:
            Entité UserEntity
        """
        entity = UserEntity(
            id=dto.id,
            username=dto.name,
            bio=dto.biography,
            json_data=dto.json_data,
            nbFollowers=dto.nbFollowers,
            nbFollowings=dto.nbFollowings,
            nbPublications=dto.nbPublications,
            instagramId=dto.instagramId,
            facebookId=dto.facebookId,
            category=dto.category,
            externalUrl=dto.externalUrl,
            profileUrl=dto.profileUrl,
            hasInfo=dto.hasInfo,
            hasFollowerProcess=dto.hasFollowerProcess,
            hasFollowingProcess=dto.hasFollowingProcess,
            enable=dto.enable,
            maxIdFollower=dto.maxIdFollower,
            maxIdFollowing=dto.maxIdFollowing,
            createdAt=dto.createdAt,
            updatedAt=dto.updatedAt,
        )
        return entity

