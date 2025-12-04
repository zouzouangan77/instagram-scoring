"""
Router d'authentification avec endpoints pour login, register, refresh tokens, etc.
"""

from fastapi import APIRouter, HTTPException, Depends, status, Header
from datetime import datetime
import logging

from api.models.auth_model import (
    UserRegister,
    UserLogin,
    TokenResponse,
    TokenRefresh,
    AuthResponse,
    ChangePassword,
    PasswordReset,
    PasswordResetConfirm,
)
from api.service.auth_service import get_auth_service, AuthService
from db_data.services.user_auth_service import UserAuthService
from db_data.repositories.user_auth_repository import UserAuthRepository

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Authentication"])

# Initialiser le service d'authentification
user_auth_service = UserAuthService(repository=UserAuthRepository())


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Enregistrer un nouvel utilisateur",
    description="Crée un nouveau compte utilisateur",
)
async def register(user_data: UserRegister) -> AuthResponse:
    """
    Enregistre un nouvel utilisateur.
    
    - **email**: Adresse email unique
    - **username**: Nom d'utilisateur unique (3-50 caractères)
    - **password**: Mot de passe (min 8 caractères)
    - **full_name**: Nom complet (optionnel)
    """
    auth_service = get_auth_service()

    # Enregistrer l'utilisateur via le service
    success, user_dto, message = user_auth_service.register_user(
        email=user_data.email,
        username=user_data.username,
        password=user_data.password,
        full_name=user_data.full_name,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    try:
        # Créer les tokens
        access_token = auth_service.create_access_token(
            user_id=user_dto.id,
            email=user_dto.email,
            username=user_dto.username,
            role=user_dto.role,
        )

        refresh_token = auth_service.create_refresh_token(
            user_id=user_dto.id,
            email=user_dto.email,
            username=user_dto.username,
        )

        return AuthResponse(
            success=True,
            message="Utilisateur enregistré avec succès",
            data={
                "user": {
                    "id": user_dto.id,
                    "email": user_dto.email,
                    "username": user_dto.username,
                    "full_name": user_dto.full_name,
                },
                "tokens": {
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "token_type": "bearer",
                    "expires_in": int(auth_service.access_token_expire.total_seconds()),
                },
            },
        )

    except Exception as e:
        logger.error(f"❌ Erreur lors de l'enregistrement: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors de l'enregistrement",
        )


@router.post(
    "/login",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Connexion utilisateur",
    description="Authentifie un utilisateur et retourne les tokens",
)
async def login(credentials: UserLogin) -> AuthResponse:
    """
    Connecte un utilisateur.
    
    - **email**: Adresse email
    - **password**: Mot de passe
    """
    logger.info(f"🔍 Tentative de login pour: {credentials.email}")
    logger.info(f"🔍 Password length: {len(credentials.password)}")

    auth_service = get_auth_service()

    # Authentifier via le service
    success, user_dto, message = user_auth_service.login_user(
        email=credentials.email,
        password=credentials.password,
    )
    logger.info(f"🔍 Résultat login - Success: {success}, Message: {message}")
    if not success:
        logger.error(f"❌ Échec login pour {credentials.email}: {message}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=message,
        )
    
    logger.info(f"✅ Login réussi pour: {credentials.email}")

    # Créer les tokens
    access_token = auth_service.create_access_token(
        user_id=user_dto.id,
        email=user_dto.email,
        username=user_dto.username,
        role=user_dto.role,
    )

    refresh_token = auth_service.create_refresh_token(
        user_id=user_dto.id,
        email=user_dto.email,
        username=user_dto.username,
    )

    return AuthResponse(
        success=True,
        message="Connexion réussie",
        data={
            "user": {
                "id": user_dto.id,
                "email": user_dto.email,
                "username": user_dto.username,
                "full_name": user_dto.full_name,
                "role": user_dto.role,
            },
            "tokens": {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "token_type": "bearer",
                "expires_in": int(auth_service.access_token_expire.total_seconds()),
            },
        },
    )


@router.post(
    "/refresh",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Rafraîchir le token d'accès",
    description="Utilise un refresh token pour obtenir un nouveau access token",
)
async def refresh(refresh_data: TokenRefresh) -> AuthResponse:
    """
    Rafraîchit le token d'accès avec un refresh token.
    
    - **refresh_token**: Token de rafraîchissement valide
    """
    auth_service = get_auth_service()

    # Vérifier le refresh token
    payload = auth_service.verify_token(refresh_data.refresh_token, expected_type="refresh")
    if not payload:
        logger.warning("❌ Refresh token invalide ou expiré")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token invalide ou expiré",
        )

    # Récupérer les infos utilisateur depuis le token
    user_id = payload.get("sub")
    email = payload.get("email")
    username = payload.get("username")

    # Chercher l'utilisateur en BD pour vérifier qu'il existe et est actif
    user_dto = user_auth_service.get_user(user_id)
    if not user_dto or not user_dto.is_active:
        logger.warning(f"⚠️ Utilisateur inexistant ou inactif: {email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur invalide",
        )

    # Créer un nouveau access token
    new_access_token = auth_service.create_access_token(
        user_id=user_id,
        email=email,
        username=username,
        role=user_dto.role,
    )

    logger.info(f"✅ Token rafraîchi pour: {email}")

    return AuthResponse(
        success=True,
        message="Token rafraîchi avec succès",
        data={
            "tokens": {
                "access_token": new_access_token,
                "refresh_token": refresh_data.refresh_token,
                "token_type": "bearer",
                "expires_in": int(auth_service.access_token_expire.total_seconds()),
            }
        },
    )


@router.post(
    "/change-password",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Changer le mot de passe",
    description="Change le mot de passe de l'utilisateur connecté",
)
async def change_password(
    password_data: ChangePassword,
    authorization: str = Header(None),
) -> AuthResponse:
    """
    Change le mot de passe de l'utilisateur.
    
    Nécessite d'être authentifié.
    """
    # Extraire et vérifier le token
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise",
        )

    try:
        scheme, token = authorization.split()
        if scheme.lower() != "bearer":
            raise ValueError("Invalid scheme")
    except (ValueError, IndexError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Format d'authentification invalide",
        )

    auth_service = get_auth_service()
    payload = auth_service.verify_token(token, expected_type="access")
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré",
        )

    user_id = payload.get("sub")

    # Vérifier que les mots de passe correspondent
    if password_data.new_password != password_data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Les mots de passe ne correspondent pas",
        )

    # Changer le mot de passe via le service
    success, message = user_auth_service.change_password(
        user_id=user_id,
        current_password=password_data.current_password,
        new_password=password_data.new_password,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED if "incorrect" in message.lower() else status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    return AuthResponse(
        success=True,
        message="Mot de passe changé avec succès",
    )


@router.post(
    "/password-reset",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Demander une réinitialisation",
    description="Envoie un email de réinitialisation du mot de passe",
)
async def password_reset_request(reset_data: PasswordReset) -> AuthResponse:
    """
    Demande une réinitialisation du mot de passe.
    
    Un email sera envoyé avec un lien de réinitialisation.
    """
    auth_service = get_auth_service()

    # Chercher l'utilisateur (ne pas révéler si existe)
    user_dto = user_auth_service.repository.get_user_by_email(reset_data.email)

    if user_dto:
        # Créer un token de reset
        reset_token = auth_service.create_password_reset_token(
            user_id=user_dto.id,
            email=user_dto.email,
        )

        # TODO: Envoyer l'email avec le token
        logger.info(f"✅ Email de reset demandé pour: {reset_data.email}")

    # Toujours retourner un message positif (sécurité)
    return AuthResponse(
        success=True,
        message="Si cet email existe, un lien de réinitialisation sera envoyé",
    )


@router.post(
    "/password-reset-confirm",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Confirmer la réinitialisation",
    description="Complète la réinitialisation du mot de passe",
)
async def password_reset_confirm(reset_confirm: PasswordResetConfirm) -> AuthResponse:
    """
    Confirme la réinitialisation du mot de passe.
    
    - **token**: Token reçu par email
    - **new_password**: Nouveau mot de passe
    """
    auth_service = get_auth_service()

    # Vérifier que les mots de passe correspondent
    if reset_confirm.new_password != reset_confirm.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Les mots de passe ne correspondent pas",
        )

    # Vérifier le token
    payload = auth_service.verify_special_token(
        reset_confirm.token,
        expected_type="password_reset",
    )
    if not payload:
        logger.warning("❌ Token de reset invalide ou expiré")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Lien de réinitialisation invalide ou expiré",
        )

    # Récupérer l'utilisateur
    email = payload.get("email")
    
    # Réinitialiser le mot de passe via le service
    success, message = user_auth_service.reset_password(email, reset_confirm.new_password)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    return AuthResponse(
        success=True,
        message="Mot de passe réinitialisé avec succès",
    )


@router.get(
    "/me",
    response_model=AuthResponse,
    summary="Profil utilisateur",
    description="Retourne les informations de l'utilisateur connecté",
)
async def get_current_user_info(authorization: str = Header(None)) -> AuthResponse:
    """
    Retourne les informations de l'utilisateur connecté.
    
    Nécessite d'être authentifié.
    """
    # Extraire et vérifier le token
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise",
        )

    try:
        scheme, token = authorization.split()
        if scheme.lower() != "bearer":
            raise ValueError("Invalid scheme")
    except (ValueError, IndexError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Format d'authentification invalide",
        )

    auth_service = get_auth_service()
    payload = auth_service.verify_token(token, expected_type="access")
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré",
        )

    user_id = payload.get("sub")
    user_dto = user_auth_service.get_user(user_id)

    if not user_dto:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur non trouvé",
        )

    return AuthResponse(
        success=True,
        message="Profil récupéré",
        data={
            "user": {
                "id": user_dto.id,
                "email": user_dto.email,
                "username": user_dto.username,
                "full_name": user_dto.full_name,
                "role": user_dto.role,
                "is_active": user_dto.is_active,
                "is_verified": user_dto.is_verified,
                "created_at": user_dto.created_at.isoformat() if user_dto.created_at else None,
                "updated_at": user_dto.updated_at.isoformat() if user_dto.updated_at else None,
                "last_login_at": user_dto.last_login_at.isoformat() if user_dto.last_login_at else None,
            }
        },
    )


# ==================== DÉPENDANCES ====================


async def get_current_user(authorization: str = Header(None)) -> dict:
    """
    Dépendance pour extraire et vérifier l'utilisateur courant à partir du header Authorization.
    
    Utilisez cette dépendance dans vos endpoints pour les protéger.
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Extraire le token du header "Bearer <token>"
    try:
        scheme, token = authorization.split()
        if scheme.lower() != "bearer":
            raise ValueError("Invalid authentication scheme")
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Format d'authentification invalide",
            headers={"WWW-Authenticate": "Bearer"},
        )

    auth_service = get_auth_service()

    # Vérifier le token
    payload = auth_service.verify_token(token, expected_type="access")
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Récupérer l'utilisateur
    user_id = payload.get("sub")
    user_dto = user_auth_service.get_user(user_id)
    if not user_dto:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur non trouvé",
        )

    return {
        "id": user_dto.id,
        "email": user_dto.email,
        "username": user_dto.username,
        "full_name": user_dto.full_name,
        "role": user_dto.role,
        "is_active": user_dto.is_active,
        "is_verified": user_dto.is_verified,
        "created_at": user_dto.created_at,
        "updated_at": user_dto.updated_at,
    }
