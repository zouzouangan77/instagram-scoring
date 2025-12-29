"""
Service pour la logique métier de l'authentification.
"""

import logging
from typing import Optional, Tuple, List

from db_data.repositories.account_repository import AccountRepository
from db_data.models.account.account_dto import (
    AccountDTO,
    AccountResponseDTO,
    AccountCreateDTO,
    AccountUpdateDTO
)
from api.service.auth_service import get_auth_service


class AccountService:
    """
    Service pour gérer la logique métier de l'authentification.
    """

    def __init__(
        self,
        repository: Optional[AccountRepository] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.repository = repository or AccountRepository()
        self.logger = logger or logging.getLogger(__name__)

    # ==================== ENREGISTREMENT ====================

    def register_user(
        self,
        email: str,
        password: str,
        firstname: Optional[str] = None,
        lastname: Optional[str] = None,
        roles: Optional[List[str]] = None,
    ) -> Tuple[bool, Optional[AccountResponseDTO], str]:
        """
        Enregistre un nouvel utilisateur.

        Returns:
            Tuple (success, user_response_dto, message)
        """
        try:
            auth_service = get_auth_service()

            # Vérifier que l'email n'existe pas
            if self.repository.email_exists(email):
                return False, None, "Un utilisateur avec cet email existe déjà"

            # Valider la force du mot de passe
            is_valid, message = auth_service.validate_password_strength(password)
            if not is_valid:
                return False, None, f"Mot de passe insuffisamment fort: {message}"

            # Créer le DTO de création
            create_dto = AccountCreateDTO(
                email=email,
                password=password,
                firstname=firstname,
                lastname=lastname,
                roles=roles or ["user"]
            )

            # Hasher le mot de passe
            hashed_password = auth_service.hash_password(password)

            # Créer l'utilisateur
            user_response_dto = self.repository.create_user(create_dto, hashed_password)

            if user_response_dto:
                self.logger.info(f"✅ Utilisateur enregistré: {email}")
                return True, user_response_dto, "Utilisateur enregistré avec succès"
            else:
                return False, None, "Erreur lors de la création de l'utilisateur"

        except Exception as e:
            self.logger.error(f"❌ Erreur enregistrement: {str(e)}", exc_info=True)
            return False, None, "Erreur lors de l'enregistrement"

    # ==================== CONNEXION ====================

    def login_user(
        self, 
        email: str, 
        password: str
    ) -> Tuple[bool, Optional[AccountResponseDTO], str]:
        """
        Authentifie un utilisateur.

        Returns:
            Tuple (success, user_response_dto, message)
        """
        try:
            auth_service = get_auth_service()

            # Récupérer l'utilisateur (avec password)
            user_dto = self.repository.get_user_by_email(email)
            if not user_dto:
                self.logger.warning(f"❌ Tentative connexion avec email inexistant: {email}")
                return False, None, "Email ou mot de passe incorrect"

            # Vérifier le mot de passe
            is_valid = auth_service.verify_password(password, user_dto.password)
            
            if not is_valid:
                self.logger.warning(f"❌ Mot de passe incorrect pour: {email}")
                return False, None, "Email ou mot de passe incorrect"

            # Convertir en DTO de réponse (sans password)
            from db_data.models.account.account_dto_mapper import AccountDtoMapper
            user_response_dto = AccountDtoMapper.to_response_dto(
                AccountDtoMapper.to_entity(user_dto)
            )

            self.logger.info(f"✅ Connexion réussie: {email}")
            return True, user_response_dto, "Connexion réussie"

        except Exception as e:
            self.logger.error(f"❌ Erreur connexion: {str(e)}", exc_info=True)
            return False, None, "Erreur lors de la connexion"

    # ==================== MOT DE PASSE ====================

    def change_password(
        self,
        user_id: int,
        current_password: str,
        new_password: str,
    ) -> Tuple[bool, str]:
        """
        Change le mot de passe d'un utilisateur.

        Returns:
            Tuple (success, message)
        """
        try:
            auth_service = get_auth_service()

            # Récupérer l'utilisateur
            user_dto = self.repository.get_user_by_id(user_id)
            if not user_dto:
                return False, "Utilisateur non trouvé"

            # Vérifier le mot de passe actuel
            if not auth_service.verify_password(current_password, user_dto.password):
                self.logger.warning(f"❌ Mot de passe actuel incorrect pour: {user_dto.email}")
                return False, "Mot de passe actuel incorrect"

            # Valider la force du nouveau mot de passe
            is_valid, message = auth_service.validate_password_strength(new_password)
            if not is_valid:
                return False, f"Mot de passe insuffisamment fort: {message}"

            # Mettre à jour le mot de passe
            new_hashed = auth_service.hash_password(new_password)
            success = self.repository.update_password(user_id, new_hashed)

            if success:
                self.logger.info(f"✅ Mot de passe changé pour: {user_dto.email}")
                return True, "Mot de passe changé avec succès"
            else:
                return False, "Erreur lors de la mise à jour du mot de passe"

        except Exception as e:
            self.logger.error(f"❌ Erreur changement mot de passe: {str(e)}")
            return False, "Erreur lors du changement de mot de passe"

    def reset_password(self, email: str, new_password: str) -> Tuple[bool, str]:
        """
        Réinitialise le mot de passe d'un utilisateur (par email).

        Returns:
            Tuple (success, message)
        """
        try:
            auth_service = get_auth_service()

            # Récupérer l'utilisateur
            user_dto = self.repository.get_user_by_email(email)
            if not user_dto:
                # Ne pas révéler si l'email existe (sécurité)
                self.logger.warning(f"⚠️ Réinitialisation pour email inexistant: {email}")
                return True, "Si cet email existe, le mot de passe sera réinitialisé"

            # Valider la force du nouveau mot de passe
            is_valid, message = auth_service.validate_password_strength(new_password)
            if not is_valid:
                return False, f"Mot de passe insuffisamment fort: {message}"

            # Mettre à jour le mot de passe
            new_hashed = auth_service.hash_password(new_password)
            success = self.repository.update_password(user_dto.id, new_hashed)

            if success:
                self.logger.info(f"✅ Mot de passe réinitialisé pour: {email}")
                return True, "Mot de passe réinitialisé avec succès"
            else:
                return False, "Erreur lors de la réinitialisation"

        except Exception as e:
            self.logger.error(f"❌ Erreur réinitialisation mot de passe: {str(e)}")
            return False, "Erreur lors de la réinitialisation"

    # ==================== GESTION UTILISATEURS ====================

    def get_user(self, user_id: int) -> Optional[AccountResponseDTO]:
        """
        Récupère un utilisateur par son ID (sans password).
        """
        try:
            return self.repository.get_user_by_id_response(user_id)
        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateur {user_id}: {e}")
            return None

    def list_users(self, limit: int = 100, offset: int = 0) -> List[AccountResponseDTO]:
        """
        Récupère une liste d'utilisateurs (sans passwords).
        """
        try:
            return self.repository.get_all_users(limit=limit, offset=offset)
        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateurs: {e}")
            return []

    def count_users(self) -> int:
        """
        Compte le nombre total d'utilisateurs.
        """
        try:
            return self.repository.count_users()
        except Exception as e:
            self.logger.error(f"❌ Erreur comptage utilisateurs: {e}")
            return 0

    def update_user(
        self, 
        user_id: int, 
        update_dto: AccountUpdateDTO
    ) -> Tuple[bool, Optional[AccountResponseDTO], str]:
        """
        Met à jour un utilisateur.
        """
        try:
            updated_user = self.repository.update_user(user_id, update_dto)
            if updated_user:
                self.logger.info(f"✅ Utilisateur mis à jour: {user_id}")
                return True, updated_user, "Utilisateur mis à jour"
            else:
                return False, None, "Utilisateur non trouvé"

        except Exception as e:
            self.logger.error(f"❌ Erreur mise à jour utilisateur: {e}")
            return False, None, "Erreur lors de la mise à jour"

    def delete_user(self, user_id: int) -> Tuple[bool, str]:
        """
        Supprime un utilisateur.
        """
        try:
            success = self.repository.delete_user(user_id)
            if success:
                self.logger.info(f"✅ Utilisateur supprimé: {user_id}")
                return True, "Utilisateur supprimé avec succès"
            else:
                return False, "Erreur lors de la suppression"

        except Exception as e:
            self.logger.error(f"❌ Erreur suppression utilisateur: {e}")
            return False, "Erreur lors de la suppression"