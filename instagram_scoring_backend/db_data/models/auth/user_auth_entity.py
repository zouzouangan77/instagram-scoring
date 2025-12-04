"""
Entité de base pour les utilisateurs authentifiés.
"""


class UserAuthEntity:
    """
    Entité représentant un utilisateur authentifié en base de données.
    """

    def __init__(self, **kwargs):
        self.id = kwargs.get('id') or kwargs.get('user_id')
        self.email = kwargs.get('email')
        self.username = kwargs.get('username')
        self.full_name = kwargs.get('full_name')
        self.hashed_password = kwargs.get('hashed_password')
        
        # Statuts
        self.is_active = kwargs.get('is_active', True)
        self.is_verified = kwargs.get('is_verified', False)
        
        # Rôle
        self.role = kwargs.get('role', 'user')
        
        # Timestamps
        self.created_at = kwargs.get('created_at')
        self.updated_at = kwargs.get('updated_at')
        self.last_login_at = kwargs.get('last_login_at')
        
        # Sécurité
        self.failed_login_attempts = kwargs.get('failed_login_attempts', 0)
        self.locked_until = kwargs.get('locked_until')

    def __repr__(self):
        return f"<UserAuthEntity(id={self.id}, email={self.email}, username={self.username}, role={self.role})>"

    def to_dict(self):
        """Convertit l'entité en dictionnaire."""
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "full_name": self.full_name,
            "is_active": self.is_active,
            "is_verified": self.is_verified,
            "role": self.role,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_login_at": self.last_login_at,
            "failed_login_attempts": self.failed_login_attempts,
            "locked_until": self.locked_until,
        }
