"""
Mapper pour convertir UserAuthEntity en UserAuthDTO et vice-versa.
"""

from typing import List
from db_data.models.auth.user_auth_entity import UserAuthEntity
from db_data.models.auth.user_auth_dto import UserAuthDTO


class UserAuthDtoMapper:
    """Mapper pour les utilisateurs authentifiés."""

    @staticmethod
    def to_dto(entity: UserAuthEntity) -> UserAuthDTO:
        """Convertit une entité en DTO."""
        if not entity:
            return None
        
        return UserAuthDTO(
            id=entity.id,
            email=entity.email,
            username=entity.username,
            hashed_password=entity.hashed_password,
            full_name=entity.full_name,
            is_active=entity.is_active,
            is_verified=entity.is_verified,
            role=entity.role,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            last_login_at=entity.last_login_at,
            failed_login_attempts=entity.failed_login_attempts,
            locked_until=entity.locked_until,
        )

    @staticmethod
    def to_dto_list(entities: List[UserAuthEntity]) -> List[UserAuthDTO]:
        """Convertit une liste d'entités en DTOs."""
        return [UserAuthDtoMapper.to_dto(entity) for entity in entities]

    @staticmethod
    def to_entity(dto: UserAuthDTO) -> UserAuthEntity:
        """Convertit un DTO en entité."""
        if not dto:
            return None
        
        return UserAuthEntity(
            id=dto.id,
            email=dto.email,
            username=dto.username,
            hashed_password=dto.hashed_password,
            full_name=dto.full_name,
            is_active=dto.is_active,
            is_verified=dto.is_verified,
            role=dto.role,
            created_at=dto.created_at,
            updated_at=dto.updated_at,
            last_login_at=dto.last_login_at,
            failed_login_attempts=dto.failed_login_attempts,
            locked_until=dto.locked_until,
        )
