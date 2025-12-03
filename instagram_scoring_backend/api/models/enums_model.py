from enum import Enum

class InfluenceTier(str, Enum):
    """Niveaux d'influence Instagram."""
    MEGA_INFLUENCER = "mega_influencer"
    MACRO_INFLUENCER = "macro_influencer"
    MICRO_INFLUENCER = "micro_influencer"
    EMERGING_INFLUENCER = "emerging_influencer"
    REGULAR_USER = "regular_user"


class HealthStatus(str, Enum):
    """Statuts de santé du système."""
    HEALTHY = "healthy"
    WARNING = "warning"
    ERROR = "error"


class ScorerCategory(str, Enum):
    """Catégories de scorers."""
    PROFILE = "profile"
    CONTENT = "content"
    DEMOGRAPHIE = "demographie"
    COMPOSITE = "composite"
