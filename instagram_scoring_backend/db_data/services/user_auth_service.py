"""
Service pour la logique métier de l'authentification.
"""

import logging
from typing import Optional, Tuple


from db_data.repositories.user_auth_repository import UserAuthRepository
from db_data.models.auth.user_auth_dto import UserAuthDTO
from api.service.auth_service import get_auth_service


class UserAuthService:
    """
    Service pour gérer la logique métier de l'authentification.
    """

    def __init__(
        self,
        repository: Optional[UserAuthRepository] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.repository = repository or UserAuthRepository()
        self.logger = logger or logging.getLogger(__name__)

    # ==================== ENREGISTREMENT ====================

    def register_user(
        self,
        email: str,
        username: str,
        password: str,
        full_name: Optional[str] = None,
    ) -> Tuple[bool, Optional[UserAuthDTO], str]:
        """
        Enregistre un nouvel utilisateur.

        Returns:
            Tuple (success, user_dto, message)
        """
        try:
            auth_service = get_auth_service()

            # Vérifier que l'email n'existe pas
            if self.repository.email_exists(email):
                return False, None, "Un utilisateur avec cet email existe déjà"

            # Vérifier que le username n'existe pas
            if self.repository.username_exists(username):
                return False, None, "Ce nom d'utilisateur est déjà pris"

            # Valider la force du mot de passe
            is_valid, message = auth_service.validate_password_strength(password)
            if not is_valid:
                return False, None, f"Mot de passe insuffisamment fort: {message}"

            # Créer l'utilisateur
            user_id = auth_service.generate_random_token(16)
            hashed_password = auth_service.hash_password(password)

            user_dto = self.repository.create_user(
                id=user_id,
                email=email,
                username=username,
                hashed_password=hashed_password,
                full_name=full_name,
                role="user",
            )

            if user_dto:
                self.logger.info(f"✅ Utilisateur enregistré: {email}")
                return True, user_dto, "Utilisateur enregistré avec succès"
            else:
                return False, None, "Erreur lors de la création de l'utilisateur"

        except Exception as e:
            self.logger.error(f"❌ Erreur enregistrement: {str(e)}")
            return False, None, "Erreur lors de l'enregistrement"

    # ==================== CONNEXION ====================

    def login_user(self, email: str, password: str) -> Tuple[bool, Optional[UserAuthDTO], str]:
        """
        Authentifie un utilisateur.

        Returns:
            Tuple (success, user_dto, message)
        """
        try:
            auth_service = get_auth_service()

            # Récupérer l'utilisateur
            user_dto = self.repository.get_user_by_email(email)
            if not user_dto:
                self.logger.warning(f"❌ Tentative connexion avec email inexistant: {email}")
                return False, None, "Email ou mot de passe incorrect"

            # ✅ LOGS DÉTAILLÉS
            self.logger.info(f"🔍 Utilisateur trouvé: {email}")
            self.logger.info(f"🔍 Hash en base: {user_dto.hashed_password[:60]}...")
            self.logger.info(f"🔍 Password reçu length: {len(password)}")

            # Vérifier que l'utilisateur est actif
            if not user_dto.is_active:
                self.logger.warning(f"⚠️ Tentative connexion avec compte désactivé: {email}")
                return False, None, "Ce compte a été désactivé"

            # Vérifier si le compte est verrouillé
            if self.repository.is_user_locked(user_dto.id):
                self.logger.warning(f"⚠️ Tentative connexion avec compte verrouillé: {email}")
                return False, None, "Compte verrouillé (trop de tentatives échouées)"

            # Vérifier le mot de passe
            is_valid = auth_service.verify_password(password, user_dto.hashed_password)
            
            # ✅ LOG CRITIQUE
            self.logger.info(f"🔍 Vérification password: {is_valid}")
            self.logger.info(f"🔍 Password à vérifier: '{password}'")  # ← Temporaire pour debug
            
            if not is_valid:
                self.logger.warning(f"❌ Mot de passe incorrect pour: {email}")
                # Incrémenter les tentatives échouées
                self.repository.increment_failed_login_attempts(user_dto.id)
                return False, None, "Email ou mot de passe incorrect"

            # Réinitialiser les tentatives échouées
            self.repository.reset_failed_login_attempts(user_dto.id)

            # Mettre à jour la dernière connexion
            self.repository.update_last_login(user_dto.id)

            self.logger.info(f"✅ Connexion réussie: {email}")
            return True, user_dto, "Connexion réussie"

        except Exception as e:
            self.logger.error(f"❌ Erreur connexion: {str(e)}", exc_info=True)
            return False, None, "Erreur lors de la connexion"

    # ==================== MOT DE PASSE ====================

    def change_password(
        self,
        user_id: str,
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
            if not auth_service.verify_password(current_password, user_dto.hashed_password):
                self.logger.warning(f"❌ Mot de passe actuel incorrect pour: {user_dto.email}")
                return False, "Mot de passe actuel incorrect"

            # Valider la force du nouveau mot de passe
            is_valid, message = auth_service.validate_password_strength(new_password)
            if not is_valid:
                return False, f"Mot de passe insuffisamment fort: {message}"

            # Mettre à jour le mot de passe
            new_hashed = auth_service.hash_password(new_password)
            updated_user = self.repository.update_password(user_id, new_hashed)

            if updated_user:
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
            updated_user = self.repository.update_password(user_dto.id, new_hashed)

            if updated_user:
                self.logger.info(f"✅ Mot de passe réinitialisé pour: {email}")
                return True, "Mot de passe réinitialisé avec succès"
            else:
                return False, "Erreur lors de la réinitialisation"

        except Exception as e:
            self.logger.error(f"❌ Erreur réinitialisation mot de passe: {str(e)}")
            return False, "Erreur lors de la réinitialisation"

    # ==================== GESTION UTILISATEURS ====================

    def get_user(self, user_id: str) -> Optional[UserAuthDTO]:
        """
        Récupère un utilisateur par son ID.
        """
        try:
            return self.repository.get_user_by_id(user_id)
        except Exception as e:
            self.logger.error(f"❌ Erreur récupération utilisateur {user_id}: {e}")
            return None

    def list_users(self, limit: int = 100, offset: int = 0) -> list:
        """
        Récupère une liste d'utilisateurs.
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

    def update_user(self, user_id: str, **kwargs) -> Tuple[bool, Optional[UserAuthDTO], str]:
        """
        Met à jour un utilisateur.
        """
        try:
            updated_user = self.repository.update_user(user_id, **kwargs)
            if updated_user:
                self.logger.info(f"✅ Utilisateur mis à jour: {user_id}")
                return True, updated_user, "Utilisateur mis à jour"
            else:
                return False, None, "Utilisateur non trouvé"

        except Exception as e:
            self.logger.error(f"❌ Erreur mise à jour utilisateur: {e}")
            return False, None, "Erreur lors de la mise à jour"

    def delete_user(self, user_id: str) -> Tuple[bool, str]:
        """
        Désactive un utilisateur (soft delete).
        """
        try:
            success = self.repository.delete_user(user_id)
            if success:
                self.logger.info(f"✅ Utilisateur désactivé: {user_id}")
                return True, "Utilisateur supprimé avec succès"
            else:
                return False, "Erreur lors de la suppression"

        except Exception as e:
            self.logger.error(f"❌ Erreur suppression utilisateur: {e}")
            return False, "Erreur lors de la suppression"
