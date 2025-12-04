"""
Service d'authentification avec JWT, gestion des tokens et validation des mots de passe.
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Tuple
import jwt
from passlib.context import CryptContext
import secrets
import logging
from functools import lru_cache

logger = logging.getLogger(__name__)

# Configuration du hachage des mots de passe
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


class AuthService:
    """Service d'authentification centralisant JWT, tokens et validation."""

    def __init__(
        self,
        secret_key: str,
        algorithm: str = "HS256",
        access_token_expire_minutes: int = 30,
        refresh_token_expire_days: int = 7,
    ):
        """
        Initialisation du service d'authentification.
        
        Args:
            secret_key: Clé secrète pour signer les JWT
            algorithm: Algorithme de signature (HS256, RS256, etc.)
            access_token_expire_minutes: Durée de vie du token d'accès
            refresh_token_expire_days: Durée de vie du token de rafraîchissement
        """
        if not secret_key or len(secret_key) < 32:
            raise ValueError("Secret key must be at least 32 characters long")

        self.secret_key = secret_key
        self.algorithm = algorithm
        self.access_token_expire = timedelta(minutes=access_token_expire_minutes)
        self.refresh_token_expire = timedelta(days=refresh_token_expire_days)

        logger.info(
            f"✅ AuthService initialisé - "
            f"Access token: {access_token_expire_minutes}min, "
            f"Refresh token: {refresh_token_expire_days}j"
        )

    # ==================== GESTION DES MOTS DE PASSE ====================

    @staticmethod
    def hash_password(password: str) -> str:
        """
        Hache un mot de passe avec bcrypt.
        
        Args:
            password: Mot de passe en clair
            
        Returns:
            Hash bcrypt du mot de passe
        """
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        Vérifie un mot de passe contre son hash.
        
        Args:
            plain_password: Mot de passe en clair
            hashed_password: Hash bcrypt
            
        Returns:
            True si le mot de passe est correct
        """
        return pwd_context.verify(plain_password, hashed_password)

    @staticmethod
    def validate_password_strength(password: str) -> Tuple[bool, str]:
        """
        Valide la force d'un mot de passe.
        
        Critères:
        - Minimum 8 caractères
        - Au moins une majuscule
        - Au moins une minuscule
        - Au moins un chiffre
        - Au moins un caractère spécial
        
        Args:
            password: Mot de passe à valider
            
        Returns:
            Tuple (is_valid, message)
        """
        errors = []

        if len(password) < 8:
            errors.append("Minimum 8 caractères requis")
        if not any(c.isupper() for c in password):
            errors.append("Au moins une majuscule requise")
        if not any(c.islower() for c in password):
            errors.append("Au moins une minuscule requise")
        if not any(c.isdigit() for c in password):
            errors.append("Au moins un chiffre requis")
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password):
            errors.append("Au moins un caractère spécial requis")

        if errors:
            return False, " | ".join(errors)
        return True, "Mot de passe valide"

    # ==================== GESTION DES JWT ====================

    def create_access_token(
        self,
        user_id: str,
        email: str,
        username: str,
        role: str = "user",
        expires_delta: Optional[timedelta] = None,
    ) -> str:
        """
        Crée un token d'accès JWT.
        
        Args:
            user_id: ID de l'utilisateur
            email: Email de l'utilisateur
            username: Nom d'utilisateur
            role: Rôle de l'utilisateur
            expires_delta: Durée de vie personnalisée
            
        Returns:
            Token JWT signé
        """
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + self.access_token_expire

        payload = {
            "sub": user_id,
            "email": email,
            "username": username,
            "role": role,
            "type": "access",
            "iat": datetime.utcnow().timestamp(),
            "exp": expire.timestamp(),
        }

        encoded_jwt = jwt.encode(
            payload,
            self.secret_key,
            algorithm=self.algorithm,
        )

        logger.debug(f"✅ Token d'accès créé pour {username}")
        return encoded_jwt

    def create_refresh_token(
        self,
        user_id: str,
        email: str,
        username: str,
        expires_delta: Optional[timedelta] = None,
    ) -> str:
        """
        Crée un token de rafraîchissement JWT.
        
        Args:
            user_id: ID de l'utilisateur
            email: Email de l'utilisateur
            username: Nom d'utilisateur
            expires_delta: Durée de vie personnalisée
            
        Returns:
            Token JWT de rafraîchissement signé
        """
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + self.refresh_token_expire

        payload = {
            "sub": user_id,
            "email": email,
            "username": username,
            "type": "refresh",
            "iat": datetime.utcnow().timestamp(),
            "exp": expire.timestamp(),
        }

        encoded_jwt = jwt.encode(
            payload,
            self.secret_key,
            algorithm=self.algorithm,
        )

        logger.debug(f"✅ Token de rafraîchissement créé pour {username}")
        return encoded_jwt

    def verify_token(self, token: str, expected_type: str = "access") -> Optional[Dict]:
        """
        Vérifie et décode un token JWT.
        
        Args:
            token: Token JWT à vérifier
            expected_type: Type attendu ("access" ou "refresh")
            
        Returns:
            Payload décrypté ou None si invalide
        """
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
            )

            # Vérifier le type de token
            if payload.get("type") != expected_type:
                logger.warning(f"❌ Type de token inattendu: {payload.get('type')}")
                return None

            return payload

        except jwt.ExpiredSignatureError:
            logger.warning("❌ Token expiré")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning(f"❌ Token invalide: {str(e)}")
            return None

    def decode_token_unsafe(self, token: str) -> Optional[Dict]:
        """
        Décode un token sans vérifier la signature (pour debugging).
        
        WARNING: À utiliser uniquement en développement!
        
        Args:
            token: Token JWT
            
        Returns:
            Payload ou None
        """
        try:
            payload = jwt.decode(
                token,
                options={"verify_signature": False},
            )
            return payload
        except Exception as e:
            logger.warning(f"❌ Erreur décodage: {str(e)}")
            return None

    # ==================== GESTION DES TOKENS DE SPÉCIALITÉ ====================

    def create_password_reset_token(self, user_id: str, email: str, expires_minutes: int = 15) -> str:
        """
        Crée un token de réinitialisation de mot de passe.
        
        Args:
            user_id: ID de l'utilisateur
            email: Email de l'utilisateur
            expires_minutes: Durée de validité du token
            
        Returns:
            Token JWT de réinitialisation
        """
        expire = datetime.utcnow() + timedelta(minutes=expires_minutes)

        payload = {
            "sub": user_id,
            "email": email,
            "type": "password_reset",
            "iat": datetime.utcnow().timestamp(),
            "exp": expire.timestamp(),
        }

        token = jwt.encode(
            payload,
            self.secret_key,
            algorithm=self.algorithm,
        )

        logger.info(f"✅ Token de reset créé pour {email}")
        return token

    def create_email_verification_token(self, user_id: str, email: str, expires_hours: int = 24) -> str:
        """
        Crée un token de vérification d'email.
        
        Args:
            user_id: ID de l'utilisateur
            email: Email à vérifier
            expires_hours: Durée de validité
            
        Returns:
            Token JWT de vérification
        """
        expire = datetime.utcnow() + timedelta(hours=expires_hours)

        payload = {
            "sub": user_id,
            "email": email,
            "type": "email_verification",
            "iat": datetime.utcnow().timestamp(),
            "exp": expire.timestamp(),
        }

        token = jwt.encode(
            payload,
            self.secret_key,
            algorithm=self.algorithm,
        )

        logger.info(f"✅ Token de vérification créé pour {email}")
        return token

    def verify_special_token(self, token: str, expected_type: str) -> Optional[Dict]:
        """
        Vérifie un token spécialisé (reset, verification, etc.).
        
        Args:
            token: Token à vérifier
            expected_type: Type attendu
            
        Returns:
            Payload ou None
        """
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
            )

            if payload.get("type") != expected_type:
                logger.warning(f"❌ Type de token inattendu")
                return None

            return payload

        except jwt.ExpiredSignatureError:
            logger.warning(f"❌ Token {expected_type} expiré")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning(f"❌ Token {expected_type} invalide: {str(e)}")
            return None

    # ==================== UTILITAIRES ====================

    @staticmethod
    def generate_random_token(length: int = 32) -> str:
        """
        Génère un token aléatoire sécurisé.
        
        Args:
            length: Longueur du token
            
        Returns:
            Token hexadécimal aléatoire
        """
        return secrets.token_hex(length)

    def get_token_remaining_time(self, token: str) -> Optional[timedelta]:
        """
        Retourne le temps restant avant expiration d'un token.
        
        Args:
            token: Token JWT
            
        Returns:
            Timedelta ou None si expiré/invalide
        """
        payload = self.verify_token(token)
        if not payload:
            return None

        exp_timestamp = payload.get("exp")
        if not exp_timestamp:
            return None

        remaining = datetime.utcfromtimestamp(exp_timestamp) - datetime.utcnow()
        return remaining if remaining.total_seconds() > 0 else None


# Instance globale du service (à configurer dans main.py)
_auth_service: Optional[AuthService] = None


def initialize_auth_service(
    secret_key: str,
    algorithm: str = "HS256",
    access_token_expire_minutes: int = 30,
    refresh_token_expire_days: int = 7,
) -> AuthService:
    """
    Initialise le service d'authentification global.
    
    Args:
        secret_key: Clé secrète pour JWT
        algorithm: Algorithme de signature
        access_token_expire_minutes: Durée de vie du token d'accès
        refresh_token_expire_days: Durée de vie du token de rafraîchissement
        
    Returns:
        Instance d'AuthService
    """
    global _auth_service
    _auth_service = AuthService(
        secret_key=secret_key,
        algorithm=algorithm,
        access_token_expire_minutes=access_token_expire_minutes,
        refresh_token_expire_days=refresh_token_expire_days,
    )
    return _auth_service


def get_auth_service() -> AuthService:
    """
    Retourne l'instance du service d'authentification.
    
    Raises:
        RuntimeError: Si le service n'a pas été initialisé
        
    Returns:
        Instance d'AuthService
    """
    if _auth_service is None:
        raise RuntimeError(
            "AuthService not initialized. Call initialize_auth_service() first."
        )
    return _auth_service
