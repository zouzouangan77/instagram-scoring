"""
Middleware d'authentification pour protéger les endpoints FastAPI.
"""

from fastapi import HTTPException, status
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from datetime import datetime
import logging

from api.service.auth_service import get_auth_service

logger = logging.getLogger(__name__)

# Routes publiques qui ne nécessitent pas d'authentification
PUBLIC_ROUTES = {
    "/api/instagram_scoring/auth/register",
    "/api/instagram_scoring/auth/login",
    "/api/instagram_scoring/auth/refresh",
    "/api/instagram_scoring/auth/password-reset",
    "/api/instagram_scoring/auth/password-reset-confirm",
    "/health",
    "/",
    "/docs",
    "/redoc",
    "/openapi.json",
}


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware pour gérer l'authentification JWT sur les routes protégées.
    """

    async def dispatch(self, request: Request, call_next):
        """
        Traite chaque requête.
        
        Args:
            request: Requête HTTP
            call_next: Prochaine fonction middleware
            
        Returns:
            Réponse HTTP
        """
        # Vérifier si la route est publique
        if request.url.path in PUBLIC_ROUTES or request.url.path.startswith("/api/docs"):
            return await call_next(request)

        # Vérifier le header Authorization
        auth_header = request.headers.get("Authorization")
        
        # Les routes protégées nécessitent un token
        if request.url.path.startswith("/api/") and request.method != "OPTIONS":
            if not auth_header:
                logger.warning(f"❌ Accès sans token à {request.url.path}")
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={
                        "error": {
                            "code": 401,
                            "message": "Authentification requise",
                            "timestamp": datetime.now().isoformat()
                        }
                    },
                    headers={"WWW-Authenticate": "Bearer"},
                )

            # Vérifier le format du header
            try:
                scheme, token = auth_header.split()
                if scheme.lower() != "bearer":
                    raise ValueError("Invalid scheme")
            except ValueError:
                logger.warning(f"❌ Format Authorization invalide")
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={
                        "error": {
                            "code": 401,
                            "message": "Format d'authentification invalide",
                            "timestamp": datetime.now().isoformat()
                        }
                    },
                    headers={"WWW-Authenticate": "Bearer"},
                )

            # Vérifier le token
            try:
                auth_service = get_auth_service()
                payload = auth_service.verify_token(token, expected_type="access")
                
                if not payload:
                    logger.warning(f"❌ Token invalide/expiré pour {request.url.path}")
                    return JSONResponse(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        content={
                            "error": {
                                "code": 401,
                                "message": "Token invalide ou expiré",
                                "timestamp": datetime.now().isoformat()
                            }
                        },
                        headers={"WWW-Authenticate": "Bearer"},
                    )

                # Ajouter les infos utilisateur à la requête
                request.state.user_id = payload.get("sub")
                request.state.email = payload.get("email")
                request.state.username = payload.get("username")
                request.state.role = payload.get("role", "user")

                logger.debug(f"✅ Token valide pour {request.state.username}")

            except Exception as e:
                logger.error(f"❌ Erreur vérification token: {str(e)}")
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={
                        "error": {
                            "code": 401,
                            "message": "Erreur d'authentification",
                            "timestamp": datetime.now().isoformat()
                        }
                    },
                    headers={"WWW-Authenticate": "Bearer"},
                )

        return await call_next(request)


def require_auth(required_roles: list = None):
    """
    Décorateur pour protéger un endpoint.
    
    Utilisation:
    ```python
    @app.get("/protected")
    @require_auth(required_roles=["admin"])
    async def protected_endpoint(request: Request):
        return {"user": request.state.user_id}
    ```
    
    Args:
        required_roles: Liste des rôles autorisés (optionnel)
        
    Returns:
        Décorateur
    """
    def decorator(func):
        async def wrapper(request: Request, *args, **kwargs):
            # Vérifier que l'utilisateur est authentifié
            if not hasattr(request.state, "user_id"):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentification requise",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            # Vérifier les rôles si nécessaire
            if required_roles:
                user_role = getattr(request.state, "role", "user")
                if user_role not in required_roles:
                    logger.warning(
                        f"❌ Accès refusé - rôle insuffisant: {user_role} "
                        f"pour {request.url.path}"
                    )
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Permissions insuffisantes",
                    )

            return await func(request, *args, **kwargs)

        return wrapper

    return decorator


async def get_current_user_from_request(request: Request) -> dict:
    """
    Extrait les infos utilisateur de la requête.
    
    À utiliser dans les dépendances FastAPI.
    
    Args:
        request: Requête HTTP
        
    Returns:
        Dictionnaire avec les infos utilisateur
        
    Raises:
        HTTPException: Si pas authentifié
    """
    if not hasattr(request.state, "user_id"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise",
        )

    return {
        "id": request.state.user_id,
        "email": request.state.email,
        "username": request.state.username,
        "role": request.state.role,
    }


async def require_role(required_role: str):
    """
    Dépendance pour vérifier un rôle spécifique.
    
    Utilisation dans un endpoint:
    ```python
    @app.delete("/admin/users/{id}")
    async def delete_user(
        id: str,
        current_user = Depends(require_role("admin"))
    ):
        return {"deleted": True}
    ```
    
    Args:
        required_role: Rôle requis (ex: "admin")
        
    Returns:
        Dépendance FastAPI
    """
    async def check_role(request: Request):
        user = await get_current_user_from_request(request)
        
        if user["role"] != required_role:
            logger.warning(f"❌ Rôle insuffisant: {user['role']} != {required_role}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Rôle '{required_role}' requis",
            )
        
        return user

    return check_role