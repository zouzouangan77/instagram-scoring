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


    def list_users(self, limit: Optional[int] = 10, offset: Optional[int] = 0,) -> List[UserEntityDTO]:
        """
        Retourne une liste d'utilisateurs paginée.
        """
        try:
            return self.repository.get_all_users(limit=limit, offset=offset)
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des utilisateurs : {e}")
            return []
    
      # ✅ AJOUT: Méthode de comptage
    def get_user_count(self) -> int:
        """
        Retourne le nombre total d'utilisateurs.
        
        Returns:
            Nombre d'utilisateurs
        """
        try:
            return self.repository.count_users()
        except Exception as e:
            self.logger.error(f"Erreur comptage : {e}")
            return 0

    # ✅ AJOUT: Pagination avancée
    def get_paginated_users(
        self, 
        page: int = 1, 
        page_size: int = 100,
        order_by: str = '"nbFollowers" DESC'
    ) -> dict:
        """
        Retourne les utilisateurs avec métadonnées de pagination.
        
        Args:
            page: Numéro de page (commence à 1)
            page_size: Taille de la page
            order_by: Critère de tri
        
        Returns:
            dict avec 'users', 'page', 'page_size', 'total', 'total_pages', 
            'has_next', 'has_previous'
        
        Example:
            result = user_service.get_paginated_users(page=2, page_size=50)
            print(f"Page {result['page']}/{result['total_pages']}")
            for user in result['users']:
                print(user.name)
        """
        try:
            # Calculer l'offset
            offset = (page - 1) * page_size
            
            # Récupérer les utilisateurs
            users = self.repository.get_all_users(
                limit=page_size,
                offset=offset,
                order_by=order_by
            )
            
            # Compter le total
            total = self.repository.count_users()
            total_pages = (total + page_size - 1) // page_size  # Arrondi supérieur
            
            return {
                'users': users,
                'page': page,
                'page_size': page_size,
                'total': total,
                'total_pages': total_pages,
                'has_next': page < total_pages,
                'has_previous': page > 1
            }
            
        except Exception as e:
            self.logger.error(f"Erreur pagination : {e}")
            return {
                'users': [],
                'page': page,
                'page_size': page_size,
                'total': 0,
                'total_pages': 0,
                'has_next': False,
                'has_previous': False
            }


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
            return self.repository.get_user_followers(user_id)
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des followers pour l'utilisateur {user_id} : {e}")
            return []  
    
    def get_following(self, user_id: str) -> List[UserEntityDTO]:
        """
        Retourne les utilisateurs suivis par un utilisateur donné.
        """
        try:
            return self.repository.get_user_followings(user_id)
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des utilisateurs suivis pour l'utilisateur {user_id} : {e}")
            return []
    

    def get_users_with_id_hobby(self, hobby_id: Optional[int]) -> List[int]:
        """
        Retourne une liste des IDs des comptes utilisateurs associés à un hobby spécifique.

        Args:
            hobby_id: ID du hobby (int) 2 pour etudiant et 1 pour chretien

        Returns:
            Liste des IDs des comptes utilisateurs
        """
        try:
            return self.repository.get_all_accounts_with_id_hobby(hobby_id)
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des comptes avec hobby ID {hobby_id} : {e}")
            return []