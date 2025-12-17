"""
Point d'entrée pour toutes les tâches Celery.
"""
import logging
logger = logging.getLogger(__name__)

logger.info("🔧 Initialisation des scorers pour Celery...")

# ✅ ÉTAPE 1: Importer le registre
from src.scoring.core.score_registry import scorer_registry

# ✅ ÉTAPE 2: Importer toutes les classes de scorers
from src.scoring.content.religious_scorer import ReligiousScorer
from src.scoring.content.sentiment_scorer import SentimentScorer
from src.scoring.profile.influence_scorer import InfluenceScorer
from src.scoring.profile.activity_scorer import ActivityScorer
from src.scoring.profile.authority_scorer import AuthorityScorer
from src.scoring.profile.engagement_scorer import EngagementScorer
from src.scoring.demographie.student_scorer import StudentScorer
from src.scoring.demographie.geographic_scorer import GeographicScorer
from src.scoring.composite.gospelreceptivity_scorer import GospelReceptivityScorer

# ✅ ÉTAPE 3: Enregistrement MANUEL et EXPLICITE
scorer_registry.register_scorer(ReligiousScorer, category='content')
scorer_registry.register_scorer(SentimentScorer, category='content')
scorer_registry.register_scorer(InfluenceScorer, category='profile')
scorer_registry.register_scorer(ActivityScorer, category='profile')
scorer_registry.register_scorer(AuthorityScorer, category='profile')
scorer_registry.register_scorer(EngagementScorer, category='profile')
scorer_registry.register_scorer(StudentScorer, category='demographie')
scorer_registry.register_scorer(GeographicScorer, category='demographie')
scorer_registry.register_scorer(GospelReceptivityScorer, category='composite', dependencies=['religious', 'sentiment'])

# ✅ ÉTAPE 4: Vérifier l'enregistrement
registered_scorers = scorer_registry.list_scorers()
logger.info(f"✅ {len(registered_scorers)} scorers enregistrés: {registered_scorers}")

if len(registered_scorers) == 0:
    logger.error("❌❌❌ AUCUN SCORER ENREGISTRÉ - LE SYSTÈME NE FONCTIONNERA PAS!")
else:
    logger.info(f"✓ Scorers prêts: {', '.join(registered_scorers)}")

# ✅ ÉTAPE 5: Maintenant importer Celery
from .celery_scoring_manager import celery_scoring_manager

# Importer les tâches pour l'auto-découverte
from .scoring import *
from .batch import *
from .synthesis import *
from .cache import *
from .maintenance import *
from .synthesis_scheduled import *
from tasks.scheduler import *

__all__ = ['celery_scoring_manager']