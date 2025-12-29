"""
Middleware d'authentification pour protéger les endpoints FastAPI.
CORRECTION: Ajoute les en-têtes CORS aux réponses d'erreur
"""

from fastapi import HTTPException, status
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from datetime import datetime
import logging
import os
import json

from api.service.auth_service import get_auth_service

logger = logging.getLogger(__name__)

# Routes publiques qui ne nécessitent pas d'authentification
PUBLIC_ROUTES = {
    "/api/instagram_scoring/scheduled-tasks/outputs",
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

    def __init__(self, app):
        super().__init__(app)
        # Charger la config CORS depuis .env
        cors_origins_str = os.getenv("CORS_ORIGINS", '["*"]')
        try:
            self.cors_origins = json.loads(cors_origins_str)
        except json.JSONDecodeError:
            self.cors_origins = ["*"]

    def _get_cors_headers(self, request: Request) -> dict:
        """
        Génère les en-têtes CORS pour une réponse.
        
        Args:
            request: Requête HTTP
            
        Returns:
            Dictionnaire des en-têtes CORS
        """
        origin = request.headers.get("origin", "*")
        
        # Si CORS_ORIGINS = ["*"], accepter toutes les origines
        if "*" in self.cors_origins:
            allowed_origin = "*"
        # Sinon, vérifier si l'origine est autorisée
        elif origin in self.cors_origins:
            allowed_origin = origin
        else:
            allowed_origin = self.cors_origins[0] if self.cors_origins else "*"

        return {
            "Access-Control-Allow-Origin": allowed_origin,
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS, PATCH",
            "Access-Control-Allow-Headers": "Content-Type, Authorization, Accept, Origin, X-Requested-With",
            "Access-Control-Max-Age": "3600",
        }

    def _create_cors_error_response(
        self, 
        request: Request, 
        status_code: int, 
        message: str,
        extra_headers: dict = None
    ) -> JSONResponse:
        """
        Crée une réponse d'erreur avec les en-têtes CORS.
        
        Args:
            request: Requête HTTP
            status_code: Code HTTP
            message: Message d'erreur
            extra_headers: En-têtes supplémentaires
            
        Returns:
            JSONResponse avec CORS
        """
        headers = self._get_cors_headers(request)
        
        if extra_headers:
            headers.update(extra_headers)

        return JSONResponse(
            status_code=status_code,
            content={
                "error": {
                    "code": status_code,
                    "message": message,
                    "timestamp": datetime.now().isoformat()
                }
            },
            headers=headers,
        )

    async def dispatch(self, request: Request, call_next):
        """
        Traite chaque requête.
        
        Args:
            request: Requête HTTP
            call_next: Prochaine fonction middleware
            
        Returns:
            Réponse HTTP
        """
        # ✅ TOUJOURS permettre les requêtes OPTIONS (CORS preflight)
        if request.method == "OPTIONS":
            return await call_next(request)
        
         # ✅ NOUVEAU : Bypass pour /stream (auth gérée dans l'endpoint)
        if request.url.path.endswith("/stream"):
            return await call_next(request)
        
        # Vérifier si la route est publique
        if request.url.path in PUBLIC_ROUTES or request.url.path.startswith("/api/docs"):
            return await call_next(request)

        # Vérifier le header Authorization
        auth_header = request.headers.get("Authorization")
        
        # Les routes protégées nécessitent un token
        if request.url.path.startswith("/api/"):
            if not auth_header:
                logger.warning(f"❌ Accès sans token à {request.url.path}")
                return self._create_cors_error_response(
                    request,
                    status.HTTP_401_UNAUTHORIZED,
                    "Authentification requise",
                    extra_headers={"WWW-Authenticate": "Bearer"}
                )

            # Vérifier le format du header
            try:
                scheme, token = auth_header.split()
                if scheme.lower() != "bearer":
                    raise ValueError("Invalid scheme")
            except ValueError:
                logger.warning(f"❌ Format Authorization invalide")
                return self._create_cors_error_response(
                    request,
                    status.HTTP_401_UNAUTHORIZED,
                    "Format d'authentification invalide",
                    extra_headers={"WWW-Authenticate": "Bearer"}
                )

            # Vérifier le token
            try:
                auth_service = get_auth_service()
                payload = auth_service.verify_token(token, expected_type="access")
                
                if not payload:
                    logger.warning(f"❌ Token invalide/expiré pour {request.url.path}")
                    return self._create_cors_error_response(
                        request,
                        status.HTTP_401_UNAUTHORIZED,
                        "Token invalide ou expiré",
                        extra_headers={"WWW-Authenticate": "Bearer"}
                    )

                # Ajouter les infos utilisateur à la requête
                request.state.id = payload.get("sub")
                request.state.email = payload.get("email")
                request.state.firstname = payload.get("firstname")
                request.state.lastname = payload.get("lastname")
                request.state.roles = payload.get("roles")

                logger.debug(f"✅ Token valide pour {request.state.email}")

            except Exception as e:
                logger.error(f"❌ Erreur vérification token: {str(e)}")
                return self._create_cors_error_response(
                    request,
                    status.HTTP_401_UNAUTHORIZED,
                    "Erreur d'authentification",
                    extra_headers={"WWW-Authenticate": "Bearer"}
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
        "id": request.state.id,
        "email": request.state.email,
        "firstname": request.state.firstname,
        "lastname": request.state.lastname,
        "roles": request.state.roles,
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
        
        if required_role not in user.roles:
            logger.warning(f"❌ Rôle insuffisant: {user.roles} ne contient pas {required_role}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Rôle '{required_role}' requis",
            )
        
        return user

    return check_role