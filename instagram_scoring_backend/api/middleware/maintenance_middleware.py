"""
Middleware pour gérer le mode maintenance.
"""
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import logging

logger = logging.getLogger(__name__)


class MaintenanceMiddleware(BaseHTTPMiddleware):
    """Middleware qui bloque les requêtes quand le mode maintenance est actif."""
    
    # Routes qui restent accessibles même en maintenance
    ALLOWED_PATHS = [
        "/health",
        "/api/instagram_scoring/admin/maintenance/mode",
        "/api/instagram_scoring/admin/maintenance/status",
        "/docs",
        "/openapi.json",
        "/redoc"
    ]
    
    async def dispatch(self, request: Request, call_next):
        from src.utils.maintenance_manager import maintenance_manager
        
        # Vérifier si le mode maintenance est actif
        if maintenance_manager.is_enabled():
            # Autoriser certaines routes même en maintenance
            if not any(request.url.path.startswith(path) for path in self.ALLOWED_PATHS):
                status = maintenance_manager.get_status()
                logger.warning(f"🚧 Requête bloquée (maintenance): {request.method} {request.url.path}")
                
                return JSONResponse(
                    status_code=503,
                    content={
                        "error": {
                            "code": 503,
                            "type": "maintenance_mode",
                            "message": status['message'],
                            "details": {
                                "enabled_at": status['enabled_at'],
                                "enabled_by": status['enabled_by'],
                                "duration_seconds": status['duration_seconds']
                            }
                        }
                    }
                )
        
        # Continuer normalement
        response = await call_next(request)
        return response