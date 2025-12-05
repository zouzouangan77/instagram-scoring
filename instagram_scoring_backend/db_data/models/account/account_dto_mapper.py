"""
Mapper pour convertir AccountEntity en AccountDTO et vice-versa.
"""

from typing import List, Optional
from db_data.models.account.account_entity import AccountEntity
from db_data.models.account.account_dto import (
    AccountDTO, 
    AccountResponseDTO,
    AccountCreateDTO,
    AccountUpdateDTO
)


class AccountDtoMapper:
    """Mapper pour les utilisateurs authentifiés."""

    @staticmethod
    def to_dto(entity: AccountEntity) -> AccountDTO:
        """Convertit une entité en DTO."""
        if not entity:
            return None
        
        return AccountDTO(
            id=entity.id,
            email=entity.email,
            password=entity.password,
            firstname=entity.firstname,
            lastname=entity.lastname,
            roles=entity.roles if entity.roles else [],
            created_at=entity.createdAt,
            updated_at=entity.updatedAt,
        )

    @staticmethod
    def to_response_dto(entity: AccountEntity) -> AccountResponseDTO:
        """Convertit une entité en DTO de réponse (sans password)."""
        if not entity:
            return None
        
        return AccountResponseDTO(
            id=entity.id,
            email=entity.email,
            firstname=entity.firstname,
            lastname=entity.lastname,
            roles=entity.roles if entity.roles else [],
            created_at=entity.createdAt,
            updated_at=entity.updatedAt,
        )

    @staticmethod
    def to_dto_list(entities: List[AccountEntity]) -> List[AccountDTO]:
        """Convertit une liste d'entités en DTOs."""
        if not entities:
            return []
        return [AccountDtoMapper.to_dto(entity) for entity in entities if entity]

    @staticmethod
    def to_response_dto_list(entities: List[AccountEntity]) -> List[AccountResponseDTO]:
        """Convertit une liste d'entités en DTOs de réponse."""
        if not entities:
            return []
        return [AccountDtoMapper.to_response_dto(entity) for entity in entities if entity]

    @staticmethod
    def to_entity(dto: AccountDTO) -> AccountEntity:
        """Convertit un DTO en entité."""
        if not dto:
            return None
        
        return AccountEntity(
            id=dto.id,
            email=dto.email,
            password=dto.password,
            firstname=dto.firstname,
            lastname=dto.lastname,
            roles=dto.roles if dto.roles else [],
            created_at=dto.created_at,
            updated_at=dto.updated_at,
        )

    @staticmethod
    def create_dto_to_entity(dto: AccountCreateDTO, hashed_password: str) -> AccountEntity:
        """Convertit un DTO de création en entité (avec mot de passe hashé)."""
        if not dto:
            return None
        
        return AccountEntity(
            email=dto.email,
            password=hashed_password,
            firstname=dto.firstname,
            lastname=dto.lastname,
            roles=dto.roles if dto.roles else ["user"],
        )

    @staticmethod
    def update_entity_from_dto(entity: AccountEntity, dto: AccountUpdateDTO) -> AccountEntity:
        """Met à jour une entité à partir d'un DTO de mise à jour."""
        if not entity or not dto:
            return entity
        
        if dto.firstname is not None:
            entity.firstname = dto.firstname
        if dto.lastname is not None:
            entity.lastname = dto.lastname
        if dto.roles is not None:
            entity.roles = dto.roles
        
        return entity