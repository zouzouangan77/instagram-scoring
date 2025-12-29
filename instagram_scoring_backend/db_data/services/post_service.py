# db_data/services/post_service.py

import logging
from typing import List, Optional

from db_data.models.post.post_entity_dto import PostEntityDTO
from db_data.repositories.post_repository import PostRepository


class PostService:
    """
    Service pour gérer la logique métier des posts Instagram.
    """

    def __init__(self, 
                 repository: Optional[PostRepository] = None, 
                 logger: Optional[logging.Logger] = None):
        self.repository = repository or PostRepository()
        self.logger = logger or logging.getLogger(__name__)

    def get_user_posts(self, user_id: str) -> List[PostEntityDTO]:
        """
        Retourne les posts d'un utilisateur.
        
        Args:
            user_id: ID de l'utilisateur
            limit: Nombre maximum de posts à retourner
            
        Returns:
            Liste des posts
        """
        try:
            return self.repository.get_posts_by_user_id(user_id)
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération des posts pour {user_id}: {e}")
            return []

    