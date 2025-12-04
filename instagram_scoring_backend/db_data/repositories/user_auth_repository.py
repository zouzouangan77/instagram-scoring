"""
Repository pour l'authentification des utilisateurs.
Gère les opérations CRUD sur les utilisateurs dans la base de données.
"""

import logging
from typing import List, Optional
from datetime import datetime

from db_data.models.auth.user_auth_entity import UserAuthEntity
from db_data.models.auth.user_auth_dto import UserAuthDTO
from db_data.models.auth.user_auth_dto_mapper import UserAuthDtoMapper 
from db_data.loader.data_loader import InstagramDataLoader


class UserAuthRepository:
    """
    Repository pour la gestion des utilisateurs authentifiés.
    """

    def __init__(self, data_loader: Optional[InstagramDataLoader] = None, logger: Optional[logging.Logger] = None):
        self.data_loader = data_loader or InstagramDataLoader()
        self.logger = logger or logging.getLogger(__name__)

    # ==================== CRÉATION ====================

    def create_user(
        self,
        id: str,
        email: str,
        username: str,
        hashed_password: str,
        full_name: Optional[str] = None,
        role: str = "user",
    ) -> Optional[UserAuthDTO]:
        """
        Crée un nouvel utilisateur dans la base de données.

        Args:
            id: ID unique de l'utilisateur
            email: Email de l'utilisateur (unique)
            username: Nom d'utilisateur (unique)
            hashed_password: Mot de passe hashé
            full_name: Nom complet (optionnel)
            role: Rôle de l'utilisateur (user, moderator, admin)

        Returns:
            UserAuthDTO si création réussie, None sinon
        """
        query = """
            INSERT INTO public."user_auth" 
            (id, email, username, full_name, hashed_password, role, is_active, is_verified,failed_login_attempts, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s,%s)
            RETURNING *
        """

        try:
            now = datetime.utcnow()
            params = (id, email, username, full_name, hashed_password, role, True, False,0, now, now)
            
            result = self.data_loader.load_from_database(query, params=params)
            
            if result:
                entity = UserAuthEntity(**result[0])
                self.logger.info(f"✅ Utilisateur créé: {email}")
                return UserAuthDtoMapper .to_dto(entity)
            
            return None

        except Exception as e:
            # ✅ Gestion des erreurs UNIQUE CONSTRAINT
            error_msg = str(e).lower()
            if 'unique' in error_msg or 'duplicate' in error_msg:
                if 'email' in error_msg:
                    self.logger.error(f"❌ Email déjà existant: {email}")
                elif 'username' in error_msg:
                    self.logger.error(f"❌ Username déjà existant: {username}")
                else:
                    self.logger.error(f"❌ Contrainte unique violée pour: {email}")
            else:
                self.logger.error(f"❌ Erreur création utilisateur {email}: {e}")
            return None

    # ==================== LECTURE ====================

    def get_user_by_id(self, user_id: str) -> Optional[UserAuthDTO]:
        """
        Récupère un utilisateur par son ID.
        """
        query = 'SELECT * FROM public."user_auth" WHERE id = %s'
        
        try:
            rows = self.data_loader.load_from_database(query, params=(user_id,))
            if rows:
                entity = UserAuthEntity(**rows[0])
                return UserAuthDtoMapper .to_dto(entity)
            return None

        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateur {user_id}: {e}")
            return None

    def get_user_by_email(self, email: str) -> Optional[UserAuthDTO]:
        """
        Récupère un utilisateur par son email.
        """
        query = 'SELECT * FROM public."user_auth" WHERE email = %s'
        
        try:
            rows = self.data_loader.load_from_database(query, params=(email,))
            if rows:
                entity = UserAuthEntity(**rows[0])
                return UserAuthDtoMapper .to_dto(entity)
            return None

        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateur par email {email}: {e}")
            return None

    def get_user_by_username(self, username: str) -> Optional[UserAuthDTO]:
        """
        Récupère un utilisateur par son nom d'utilisateur.
        """
        query = 'SELECT * FROM public."user_auth" WHERE username = %s'
        
        try:
            rows = self.data_loader.load_from_database(query, params=(username,))
            if rows:
                entity = UserAuthEntity(**rows[0])
                return UserAuthDtoMapper .to_dto(entity)
            return None

        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateur par username {username}: {e}")
            return None

    def get_all_users(self, limit: int = 100, offset: int = 0) -> List[UserAuthDTO]:
        """
        Récupère tous les utilisateurs.
        """
        query = """
            SELECT * FROM public."user_auth"
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """
        
        try:
            rows = self.data_loader.load_from_database(query, params=(limit, offset))
            entities = [UserAuthEntity(**row) for row in rows]
            return UserAuthDtoMapper .to_dto_list(entities)

        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateurs: {e}")
            return []

    def count_users(self) -> int:
        """
        Compte le nombre total d'utilisateurs.
        """
        query = 'SELECT COUNT(*) as total FROM public."user_auth"'
        
        try:
            result = self.data_loader.load_from_database(query)
            return result[0]['total'] if result else 0

        except Exception as e:
            self.logger.error(f"❌ Erreur comptage utilisateurs: {e}")
            return 0

    # ==================== MODIFICATION ====================

    def update_user(self, user_id: str, **kwargs) -> Optional[UserAuthDTO]:
        """
        Met à jour un utilisateur.

        Champs modifiables: Champs modifiables: full_name, is_active, is_verified, role, 
           last_login_at, failed_login_attempts, locked_until, hashed_password
        """
        allowed_fields = [
            'full_name', 'is_active', 'is_verified', 'role', 
            'last_login_at', 'failed_login_attempts', 'locked_until',
            'hashed_password'
        ]
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields}
        
        if not updates:
            return self.get_user_by_id(user_id)

        # Construire la requête UPDATE
        set_clause = ", ".join([f'{k} = %s' for k in updates.keys()])
        updates['updated_at'] = datetime.utcnow()
        set_clause += ", updated_at = %s"

        query = f'UPDATE public."user_auth" SET {set_clause} WHERE id = %s RETURNING *'
        
        try:
            params = list(updates.values()) + [user_id]
            result = self.data_loader.load_from_database(query, params=params)
            
            if result:
                entity = UserAuthEntity(**result[0])
                self.logger.info(f"✅ Utilisateur mis à jour: {user_id}")
                return UserAuthDtoMapper .to_dto(entity)
            
            return None

        except Exception as e:
            self.logger.error(f"❌ Erreur mise à jour utilisateur {user_id}: {e}")
            return None

    def update_last_login(self, user_id: str) -> Optional[UserAuthDTO]:
        """
        Met à jour la dernière connexion d'un utilisateur.
        """
        return self.update_user(user_id, last_login_at=datetime.utcnow())

    def reset_failed_login_attempts(self, user_id: str) -> Optional[UserAuthDTO]:
        """
        Réinitialise les tentatives de connexion échouées.
        """
        return self.update_user(user_id, failed_login_attempts=0, locked_until=None)

    def increment_failed_login_attempts(self, user_id: str, max_attempts: int = 5) -> Optional[UserAuthDTO]:
        """
        Incrémente les tentatives de connexion échouées.
        """
        user = self.get_user_by_id(user_id)
        if not user:
            return None

        new_attempts = user.failed_login_attempts + 1
        
        # Si max_attempts atteint, verrouiller le compte
        locked_until = None
        if new_attempts >= max_attempts:
            from datetime import timedelta
            locked_until = datetime.utcnow() + timedelta(minutes=15)

        return self.update_user(user_id, failed_login_attempts=new_attempts, locked_until=locked_until)

    def update_password(self, user_id: str, new_hashed_password: str) -> Optional[UserAuthDTO]:
        """
        Met à jour le mot de passe d'un utilisateur.
        """
        return self.update_user(
            user_id,
            hashed_password=new_hashed_password,
            failed_login_attempts=0,
            locked_until=None
        )

    # ==================== SUPPRESSION ====================

    def delete_user(self, user_id: str) -> bool:
        """
        Supprime un utilisateur (soft delete avec is_active=False).
        """
        return self.update_user(user_id, is_active=False) is not None

    def hard_delete_user(self, user_id: str) -> bool:
        """
        Supprime définitivement un utilisateur de la base de données.
        """
        query = 'DELETE FROM public."user_auth" WHERE id = %s'
        
        try:
            self.data_loader.load_from_database(query, params=(user_id,))
            self.logger.info(f"✅ Utilisateur supprimé définitivement: {user_id}")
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

    def username_exists(self, username: str) -> bool:
        """
        Vérifie si un nom d'utilisateur existe déjà.
        """
        user = self.get_user_by_username(username)
        return user is not None

    def is_user_locked(self, user_id: str) -> bool:
        """
        Vérifie si un utilisateur est verrouillé (trop de tentatives de connexion).
        """
        user = self.get_user_by_id(user_id)
        if not user or not user.locked_until:
            return False
        
        return datetime.utcnow() < user.locked_until
