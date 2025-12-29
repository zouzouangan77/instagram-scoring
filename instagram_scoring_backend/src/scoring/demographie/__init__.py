# src/scoring/social/__init__.py

"""
Module de scoring social pour l'analyse des réseaux Instagram.

Ce module contient les scores basés sur l'analyse du graphe social
et des connexions entre utilisateurs.
"""

from .geographic_scorer import GeographicScorer
from .student_scorer import StudentScorer


__all__ = [
    'GeographicScorer',
    'StudentScorer'

]
