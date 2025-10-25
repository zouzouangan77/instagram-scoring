import logging
from typing import List, Optional

from markdown_it.common.entities import entities

from db_data.models.post.post_entity import PostEntity
from db_data.models.post.post_entity_dto import PostEntityDTO
from db_data.models.post.post_entity_dto_mapper import PostEntityDtoMapper
from db_data.loader.data_loader import InstagramDataLoader

class PostRepository:
    """
       Repository responsable de la gestion des entités post
       (chargement, filtrage, conversion DTO, etc.)
       """

    def __init__(self, data_loader: Optional[InstagramDataLoader] = None, logger: Optional[logging.Logger] = None):
        self.data_loader = data_loader or InstagramDataLoader()
        self.logger = logger or logging.getLogger(__name__)


    def get_all_posts(self, limit: Optional[int] = 10, order_by: str = '"createdAt" DESC') -> List[PostEntityDTO]:
        """
        Récupère une liste de posts sous forme de DTO.
        """
        query = f"""
                SELECT *
                FROM public."post"
                WHERE enable = %s
                ORDER BY {order_by}
                LIMIT %s
                """
        try:
            rows = self.data_loader.load_from_database(query, params=(True, limit))
            entities = [PostEntity(**row) for row in rows]
            return PostEntityDtoMapper.to_dto_list(entities)
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement des posts : {e}")
            return []
    
    def get_posts_by_user_id(self, user_id: Optional[str]) -> List[PostEntityDTO]:
        """
        Récupère les posts d'un utilisateur donné.
        """
        query = f"""
                SELECT *
                FROM public."post"
                WHERE "userId" = %s
                ORDER BY "posted_at" DESC
                """
        try:
            rows = self.data_loader.load_from_database(query, params=(user_id,))
            entities = [PostEntity(**row) for row in rows]
            return PostEntityDtoMapper.to_dto_list(entities)
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement des posts pour l'utilisateur {user_id} : {e}")
            return []