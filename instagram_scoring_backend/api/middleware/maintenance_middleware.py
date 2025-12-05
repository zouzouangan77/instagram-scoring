"""
Middleware pour gérer le mode maintenance.
CORRECTION: Ajoute les en-têtes CORS aux réponses 503
"""
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import logging
import os
import json

logger = logging.getLogger(__name__)


class MaintenanceMiddleware(BaseHTTPMiddleware):
    """Middleware qui bloque les requêtes quand le mode maintenance est actif."""
    
    # Routes qui restent accessibles même en maintenance
    ALLOWED_PATHS = [
        "/health",
        "/api/instagram_scoring/admin",           # ✅ Toutes les routes admin
        "/api/instagram_scoring/monitoring",      # ✅ Toutes les routes monitoring
        "/api/instagram_scoring/auth/login",
        "/api/instagram_scoring/auth/register",
        "/api/instagram_scoring/auth/refresh",
        "/api/instagram_scoring/auth/me",
        "/docs",
        "/openapi.json",
        "/redoc"
    ]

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
    
    async def dispatch(self, request: Request, call_next):
        from src.utils.maintenance_manager import maintenance_manager
        
        # ✅ TOUJOURS permettre les requêtes OPTIONS (CORS preflight)
        if request.method == "OPTIONS":
            return await call_next(request)
        
        # 1) Vérifier si la maintenance est active
        if not maintenance_manager.is_enabled():
            return await call_next(request)

        # 2) Vérifier si la route est autorisée (AVANT l'auth)
        if self._is_path_allowed(request.url.path):
            return await call_next(request)

        # 3) Extraire l'utilisateur si authentifié
        user = self._get_authenticated_user(request)

        # 4) Les admins ont un accès complet
        if user and "ADMIN" in user.roles:
            logger.info(f"👑 Admin bypass: {request.method} {request.url.path}")
            return await call_next(request)

        # 5) Bloquer la requête avec CORS
        return self._create_maintenance_response(request, maintenance_manager)

    def _get_authenticated_user(self, request: Request):
        """Extrait l'utilisateur depuis le JWT."""
        try:
            from api.service.auth_service import get_auth_service
            from db_data.repositories.account_repository import AccountRepository

            # Extraire le token Authorization
            authorization: str = request.headers.get("Authorization", "")
            if not authorization:
                return None

            # Vérifier format "Bearer <token>"
            parts = authorization.split()
            if len(parts) != 2 or parts[0].lower() != "bearer":
                return None

            token = parts[1]

            # Vérifier le token JWT
            auth_service = get_auth_service()
            payload = auth_service.verify_token(token, expected_type="access")
            
            if not payload:
                return None

            # Récupérer l'utilisateur depuis la base
            user_id = payload.get("sub")
            repository = AccountRepository()
            user = repository.get_user_by_id(user_id)
            
            if not user or not user.is_active:
                return None

            logger.debug(f"Utilisateur authentifié: {user.email} (role: {user.roles})")
            return user

        except Exception as e:
            logger.debug(f"Extraction utilisateur échouée: {e}")
            return None
        
    def _create_maintenance_response(self, request: Request, maintenance_manager) -> JSONResponse:
        """Crée la réponse 503 avec en-têtes CORS."""
        status = maintenance_manager.get_status()

        # ✅ Ajouter les en-têtes CORS
        cors_headers = self._get_cors_headers(request)
        cors_headers["Retry-After"] = str(status.get("duration_seconds", 3600))

        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": 503,
                    "type": "maintenance_mode",
                    "message": status["message"],
                    "details": {
                        "enabled_at": status["enabled_at"],
                        "enabled_by": status["enabled_by"],
                        "duration_seconds": status["duration_seconds"],
                    },
                }
            },
            headers=cors_headers
        )
    
    def _is_path_allowed(self, path: str) -> bool:
        """Vérifie si le chemin est autorisé."""
        return any(path.startswith(p) for p in self.ALLOWED_PATHS)