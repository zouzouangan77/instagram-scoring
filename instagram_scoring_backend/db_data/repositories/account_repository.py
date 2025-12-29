"""
Repository pour l'authentification des utilisateurs.
Gère les opérations CRUD sur les utilisateurs dans la base de données.
"""

import logging
from typing import List, Optional
from datetime import datetime

from db_data.models.account.account_entity import AccountEntity
from db_data.models.account.account_dto import (
    AccountDTO,
    AccountResponseDTO,
    AccountCreateDTO,
    AccountUpdateDTO
)
from db_data.models.account.account_dto_mapper import AccountDtoMapper
from db_data.loader.data_loader import InstagramDataLoader


class AccountRepository:
    """
    Repository pour la gestion des utilisateurs authentifiés.
    """

    def __init__(
        self, 
        data_loader: Optional[InstagramDataLoader] = None, 
        logger: Optional[logging.Logger] = None
    ):
        self.data_loader = data_loader or InstagramDataLoader()
        self.logger = logger or logging.getLogger(__name__)

    # ==================== CRÉATION ====================

    def create_user(
        self,
        create_dto: AccountCreateDTO,
        hashed_password: str,
    ) -> Optional[AccountResponseDTO]:
        """
        Crée un nouvel utilisateur dans la base de données.

        Args:
            create_dto: DTO de création
            hashed_password: Mot de passe hashé

        Returns:
            AccountResponseDTO si création réussie, None sinon
        """
        query = """
            INSERT INTO public."account" 
            (email, password, firstname, lastname, roles, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING *
        """

        try:
            now = datetime.utcnow()
            params = (
                create_dto.email,
                hashed_password,
                create_dto.firstname,
                create_dto.lastname,
                create_dto.roles,
                now,
                now
            )
            
            result = self.data_loader.load_from_database(query, params=params)
            
            if result:
                entity = AccountEntity(**result[0])
                self.logger.info(f"✅ Utilisateur créé: {create_dto.email}")
                return AccountDtoMapper.to_response_dto(entity)
            
            return None

        except Exception as e:
            error_msg = str(e).lower()
            if 'unique' in error_msg or 'duplicate' in error_msg:
                if 'email' in error_msg:
                    self.logger.error(f"❌ Email déjà existant: {create_dto.email}")
                else:
                    self.logger.error(f"❌ Contrainte unique violée pour: {create_dto.email}")
            else:
                self.logger.error(f"❌ Erreur création utilisateur {create_dto.email}: {e}")
            return None

    # ==================== LECTURE ====================

    def get_user_by_id(self, user_id: int) -> Optional[AccountDTO]:
        """
        Récupère un utilisateur par son ID (avec password).
        """
        query = 'SELECT * FROM public."account" WHERE id = %s'
        
        try:
            rows = self.data_loader.load_from_database(query, params=(user_id,))
            if rows:
                entity = AccountEntity(**rows[0])
                return AccountDtoMapper.to_dto(entity)
            return None

        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateur {user_id}: {e}")
            return None

    def get_user_by_id_response(self, user_id: int) -> Optional[AccountResponseDTO]:
        """
        Récupère un utilisateur par son ID (sans password).
        """
        query = 'SELECT * FROM public."account" WHERE id = %s'
        
        try:
            rows = self.data_loader.load_from_database(query, params=(user_id,))
            if rows:
                entity = AccountEntity(**rows[0])
                return AccountDtoMapper.to_response_dto(entity)
            return None

        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateur {user_id}: {e}")
            return None

    def get_user_by_email(self, email: str) -> Optional[AccountDTO]:
        """
        Récupère un utilisateur par son email (avec password pour authentification).
        """
        query = 'SELECT * FROM public."account" WHERE email = %s'
        
        try:
            rows = self.data_loader.load_from_database(query, params=(email,))
            if rows:
                entity = AccountEntity(**rows[0])
                return AccountDtoMapper.to_dto(entity)
            return None

        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateur par email {email}: {e}")
            return None

    def get_all_users(
        self, 
        limit: int = 100, 
        offset: int = 0
    ) -> List[AccountResponseDTO]:
        """
        Récupère tous les utilisateurs (sans passwords).
        """
        query = """
            SELECT * FROM public."account"
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """
        
        try:
            rows = self.data_loader.load_from_database(query, params=(limit, offset))
            entities = [AccountEntity(**row) for row in rows]
            return AccountDtoMapper.to_response_dto_list(entities)

        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateurs: {e}")
            return []

    def count_users(self) -> int:
        """
        Compte le nombre total d'utilisateurs.
        """
        query = 'SELECT COUNT(*) as total FROM public."account"'
        
        try:
            result = self.data_loader.load_from_database(query)
            return result[0]['total'] if result else 0

        except Exception as e:
            self.logger.error(f"❌ Erreur comptage utilisateurs: {e}")
            return 0

    # ==================== MODIFICATION ====================

    def update_user(
        self, 
        user_id: int, 
        update_dto: AccountUpdateDTO
    ) -> Optional[AccountResponseDTO]:
        """
        Met à jour un utilisateur.

        Args:
            user_id: ID de l'utilisateur
            update_dto: DTO de mise à jour

        Returns:
            AccountResponseDTO si mise à jour réussie, None sinon
        """
        # Récupérer l'utilisateur existant
        user = self.get_user_by_id(user_id)
        if not user:
            return None

        # Convertir en entity et mettre à jour
        entity = AccountDtoMapper.to_entity(user)
        updated_entity = AccountDtoMapper.update_entity_from_dto(entity, update_dto)

        # Construire la requête UPDATE
        updates = {}
        if update_dto.firstname is not None:
            updates['firstname'] = updated_entity.firstname
        if update_dto.lastname is not None:
            updates['lastname'] = updated_entity.lastname
        if update_dto.roles is not None:
            updates['roles'] = updated_entity.roles

        if not updates:
            return AccountDtoMapper.to_response_dto(entity)

        updates['updated_at'] = datetime.utcnow()
        set_clause = ", ".join([f'{k} = %s' for k in updates.keys()])
        query = f'UPDATE public."account" SET {set_clause} WHERE id = %s RETURNING *'
        
        try:
            params = list(updates.values()) + [user_id]
            result = self.data_loader.load_from_database(query, params=params)
            
            if result:
                entity = AccountEntity(**result[0])
                self.logger.info(f"✅ Utilisateur mis à jour: {user_id}")
                return AccountDtoMapper.to_response_dto(entity)
            
            return None

        except Exception as e:
            self.logger.error(f"❌ Erreur mise à jour utilisateur {user_id}: {e}")
            return None

    def update_password(self, user_id: int, new_hashed_password: str) -> bool:
        """
        Met à jour le mot de passe d'un utilisateur.
        """
        query = """
            UPDATE public."account" 
            SET password = %s, updated_at = %s
            WHERE id = %s
        """
        
        try:
            now = datetime.utcnow()
            self.data_loader.load_from_database(query, params=(new_hashed_password, now, user_id))
            self.logger.info(f"✅ Mot de passe mis à jour pour l'utilisateur {user_id}")
            return True

        except Exception as e:
            self.logger.error(f"❌ Erreur mise à jour mot de passe {user_id}: {e}")
            return False

    # ==================== SUPPRESSION ====================

    def delete_user(self, user_id: int) -> bool:
        """
        Supprime définitivement un utilisateur de la base de données.
        """
        query = 'DELETE FROM public."account" WHERE id = %s'
        
        try:
            self.data_loader.load_from_database(query, params=(user_id,))
            self.logger.info(f"✅ Utilisateur supprimé: {user_id}")
            return True

        except Exception as e:
            self.logger.error(f"❌ Erreur suppression utilisateur {user_id}: {e}")
            return False

    # ==================== VÉRIFICATIONS ====================

    def email_exists(self, email: str) -> bool:
        """
        Vérifie si un email existe déjà.
        """
        user = self.get_user_by_email(email)
        return user is not None