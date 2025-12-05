"""
Entité de base pour les utilisateurs authentifiés.
"""


class AccountEntity:
    """
    Entité représentant un utilisateur authentifié en base de données.
    """

    def __init__(self, **kwargs):
        self.id = kwargs.get('id') or kwargs.get('user_id')
        self.email = kwargs.get('email')
        self.password = kwargs.get('password')
        self.firstname= kwargs.get('firstname')
        self.lastname= kwargs.get('lastname')
        self.roles = kwargs.get('roles', []) 
        self.createdAt = kwargs.get('created_at') or kwargs.get('createdAt')
        self.updatedAt = kwargs.get('updated_at') or kwargs.get('updatedAt')

    def __repr__(self):
        return f" AccountEntity(id={self.id}, email={self.email}, firstname={self.firstname}, lastname={self.lastname}, role={self.role})>"

    def to_dict(self):
        """Convertit l'entité en dictionnaire."""
        return {
            "id": self.id,
            "email": self.email,
            "password": self.password,
            "firstname": self.firstname,
            "lastname": self.lastname,
            "roles": self.roles,
            "created_at": self.createdAt,
            "updated_at": self.updatedAt,
        }
