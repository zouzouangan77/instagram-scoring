"""
Package routers pour l'API Instagram Scoring.

Contient tous les routers FastAPI organisés par fonctionnalité:
- scoring_router: Calcul de scores
- scorers_router: Gestion des scorers
- monitoring_router: Métriques et monitoring
- admin_router: Administration du système
"""

from . import scoring_router
from . import scorers_router
from . import monitoring_router
from . import admin_router
from . import data_router
from . import scheduler_router

__all__ = ['scoring_router', 'scorers_router', 'monitoring_router', 'admin_router', 'data_router', 'scheduler_router']