import logging
from typing import List, Optional

from markdown_it.common.entities import entities

from db_data.models.user.user_entity import UserEntity
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.user.user_entity_dto_mapper import UserEntityDtoMapper
from db_data.loader.data_loader import InstagramDataLoader


class UserRepository:
    """
       Repository responsable de la gestion des entités utilisateur
       (chargement, filtrage, conversion DTO, etc.)
       """

    def __init__(self, data_loader: Optional[InstagramDataLoader] = None, logger: Optional[logging.Logger] = None):
        self.data_loader = data_loader or InstagramDataLoader()
        self.logger = logger or logging.getLogger(__name__)


    def get_all_users(self, limit: Optional[int] = 10, order_by: str = '"nbFollowers" DESC', offset: Optional[int] = 0) -> List[UserEntityDTO]:
        """
        Récupère une liste d'utilisateurs sous forme de DTO.
        """
        query = f"""
                SELECT *
                FROM public."user"
                WHERE "hasInfo" = %s AND enable = %s
                ORDER BY {order_by}
                OFFSET %s
                LIMIT %s
                """
        try:
            rows = self.data_loader.load_from_database(query, params=(True,True, offset, limit))
            entities = [UserEntity(**row) for row in rows]
            return UserEntityDtoMapper.to_dto_list(entities)
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement des utilisateurs : {e}")
            return []
        
    def count_users(self, has_info: bool = True, enabled: bool = True) -> int:
        """
        Compte le nombre total d'utilisateurs correspondant aux critères.
        
        Args:
            has_info: Filtre sur hasInfo
            enabled: Filtre sur enable
        
        Returns:
            Nombre total d'utilisateurs
        """
        query = """
            SELECT COUNT(*) as total
            FROM public."user"
            WHERE "hasInfo" = %s AND enable = %s
        """
        
        try:
            result = self.data_loader.load_from_database(
                query, 
                params=(has_info, enabled)
            )
            return result[0]['total'] if result else 0
            
        except Exception as e:
            self.logger.error(f"Erreur comptage utilisateurs : {e}")
            return 0

    def get_user_by_id(self, user_id: Optional[str]) -> Optional[UserEntityDTO]:
        """
        Récupère un utilisateur par son ID unique.
        """


        query = f"""
                SELECT *
                FROM public."user"
                    WHERE id = %s \
                      AND enable = %s \
                """
        try:
            cache_key = f"user_data:{user_id}"
            if self.data_loader.cache_manager:
                cached_user = self.data_loader.cache_manager.get(cache_key)
                if cached_user:
                    if isinstance(cached_user, UserEntity):
                        return UserEntityDtoMapper.to_dto(cached_user)
                    return cached_user

            rows = self.data_loader.load_from_database(query, params=(user_id,True))
            if not rows:
                return None
            entity = UserEntity(**rows[0])
            if entity and self.data_loader.cache_manager:
                self.data_loader.cache_manager.set(cache_key, entity, ttl=self.data_loader.config.cache_ttl_seconds)

            return UserEntityDtoMapper.to_dto(entity)
        except Exception as e:
            self.logger.error(f"Erreur lors de la récupération de l'utilisateur {user_id}: {e}")
            return None


    def get_user_followers(self, user_id: Optional[str]) -> List[UserEntityDTO]:
        """
        Charge la liste des followers d'un utilisateur spécifique.

        Args:
            user_id: ID de l'utilisateur (str ou int)

        Returns:
            Liste des followers de l'utilisateur
        """
        query = f"""
                SELECT *
                FROM public."user_followers" uf
                     JOIN public."user" f ON uf.follower_id = f.id
                WHERE uf.user_id = %s \
                  AND f.enable = %s
                ORDER BY f."createdAt" DESC \
                """

        try:
            rows = self.data_loader.load_from_database(query, params=(user_id, True))
            entities = [UserEntity(**row) for row in rows]
            return UserEntityDtoMapper.to_dto_list(entities)
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement des utilisateurs : {e}")
            return []


    def get_user_followings(self, user_id: Optional[str]) -> List[UserEntityDTO]:
        """
               Charge la liste des followings d'un utilisateur spécifique.

               Args:
                   user_id: ID de l'utilisateur (str ou int)

               Returns:
                   Liste des followings de l'utilisateur
        """
        query = f"""
                       SELECT *
                       FROM public."user_followings" uf
                             JOIN public."user" f ON uf.following_id = f.id
                       WHERE uf.user_id = %s \
                         AND f.enable = %s
                       ORDER BY f."createdAt" DESC \
                       """

        try:
            rows = self.data_loader.load_from_database(query, params=(user_id, True))
            entities = [UserEntity(**row) for row in rows]
            return UserEntityDtoMapper.to_dto_list(entities)
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement des utilisateurs : {e}")
            return []
        
    def get_all_accounts_with_id_hobby(self, hobby_id: Optional[int]) -> List[int]:
        """
        Récupère la liste des user_id associés à un hobby spécifique.
        """
        query = """
            SELECT uh.user_id
            FROM public.user_hobby uh
            WHERE uh.hobby_id = %s
        """
        try:
            rows = self.data_loader.load_from_database(query, params=(hobby_id,))
            user_ids = [row['user_id'] for row in rows]
            return user_ids
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement des utilisateurs avec hobby {hobby_id} : {e}")
            return []

