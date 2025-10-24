import logging
from typing import List, Optional

from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.repositories.user_repository import UserRepository


class UserService:
    """
    Service pour gérer la logique métier des utilisateurs Instagram.

    Dépend du UserRepository pour accéder aux données.
    """

    def __init__(self, repository: Optional[UserRepository] = None, logger: Optional[logging.Logger] = None):
        self.repository = repository or UserRepository()
        self.logger = logger or logging.getLogger(__name__)


    def list_users(self, limit: int = 1000) -> List[UserEntityDTO]:
        """
        Retourne une liste d'utilisateurs paginée.
        """
        try:
            return self.repository.get_all_users(limit=limit)
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des utilisateurs : {e}")
            return []

    def get_user(self, user_id: str) -> Optional[UserEntityDTO]:
        """
        Retourne un utilisateur par son ID.
        """
        try:
            return self.repository.get_user_by_id(user_id)
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération de l'utilisateur {user_id} : {e}")
            return None


    def get_top_followed_users(self, top_n: int = 10) -> List[UserEntityDTO]:
        """
        Retourne les N utilisateurs avec le plus de followers.
        """
        try:
            all_users = self.repository.get_all_users(limit=10000)  # ou ajuster selon la taille de la base
            sorted_users = sorted(all_users, key=lambda u: u.nbFollowers or 0, reverse=True)
            return sorted_users[:top_n]
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des utilisateurs les plus suivis : {e}")
            return []
        
    def get_followers(self, user_id: str) -> List[UserEntityDTO]:
        """
        Retourne les followers pour un utilisateur donné.
        """
        try:
            return self.repository.get_followers_by_user_id(user_id)  
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des followers pour l'utilisateur {user_id} : {e}")
            return []  
    
    def get_following(self, user_id: str) -> List[UserEntityDTO]:
        """
        Retourne les utilisateurs suivis par un utilisateur donné.
        """
        try:
            return self.repository.get_following_by_user_id(user_id)  
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des utilisateurs suivis pour l'utilisateur {user_id} : {e}")
            return []