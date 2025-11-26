"""
Point d'entrée pour toutes les tâches Celery.
"""
from .celery_scoring_manager import celery_scoring_manager

# Importer les tâches pour l'auto-découverte
from .scoring import *
from .batch import *
from .synthesis import *
from .cache import *
from .maintenance import *

__all__ = ['celery_scoring_manager']