"""
Gestionnaire du mode maintenance.
"""
from datetime import datetime
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class MaintenanceManager:
    """Gestionnaire singleton pour le mode maintenance."""
    
    _instance: Optional['MaintenanceManager'] = None
    _maintenance_enabled: bool = False
    _maintenance_message: str = "Le système est en maintenance. Veuillez réessayer plus tard."
    _enabled_at: Optional[datetime] = None
    _enabled_by: Optional[str] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def enable(self, message: Optional[str] = None, enabled_by: str = "admin"):
        """Active le mode maintenance."""
        self._maintenance_enabled = True
        if message:
            self._maintenance_message = message
        self._enabled_at = datetime.now()
        self._enabled_by = enabled_by
        logger.warning(f"🚧 Mode maintenance ACTIVÉ par {enabled_by}")
    
    def disable(self):
        """Désactive le mode maintenance."""
        self._maintenance_enabled = False
        self._enabled_at = None
        self._enabled_by = None
        logger.info("✅ Mode maintenance DÉSACTIVÉ")
    
    def is_enabled(self) -> bool:
        """Vérifie si le mode maintenance est actif."""
        return self._maintenance_enabled
    
    def get_status(self) -> dict:
        """Retourne le statut actuel du mode maintenance."""
        return {
            'enabled': self._maintenance_enabled,
            'message': self._maintenance_message if self._maintenance_enabled else None,
            'enabled_at': self._enabled_at.isoformat() if self._enabled_at else None,
            'enabled_by': self._enabled_by,
            'duration_seconds': (datetime.now() - self._enabled_at).total_seconds() if self._enabled_at else None
        }


# Instance globale
maintenance_manager = MaintenanceManager()