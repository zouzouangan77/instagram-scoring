from typing import List

from .user_entity_dto import UserEntityDTO
from .user_entity import UserEntity

class UserEntityDtoMapper:
    @staticmethod
    def from_entity(user: UserEntity) -> UserEntityDTO:
        return UserEntityDTO(
            id=str(user.id),
            name=user.username,
            biography=user.bio,
            json=user.json_data,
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
    def from_entity_list(users: List[UserEntity]) -> List[UserEntityDTO]:
        return [UserEntityDtoMapper.from_entity(u) for u in users]

