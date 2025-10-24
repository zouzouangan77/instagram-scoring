"""
Router pour le monitoring et les métriques de performance.

Endpoints:
- GET /metrics - Métriques de performance
- GET /metrics/{scorer_name} - Métriques d'un scorer
- GET /health - Health check détaillé
- POST /metrics/reset - Réinitialiser les métriques
- GET /pipeline/info - Informations du pipeline
"""

from fastapi import APIRouter, HTTPException
import logging
from datetime import datetime

from ..models.monitoring_model import (
    PipelineMetrics,
    HealthCheckResponse,

)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/metrics", response_model=PipelineMetrics, summary="Métriques de performance")
async def get_performance_metrics():
    """
    Récupère toutes les métriques de performance du système de scoring.

    Les métriques incluent:
    - Temps d'exécution des scorers et du pipeline
    - Statistiques (moyenne, médiane, min, max, p95)
    - Compteurs d'erreurs
    - Configuration actuelle

    Returns:
        Métriques complètes du pipeline
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        metrics = scoring_pipeline.get_performance_metrics()

        logger.info("Métriques de performance récupérées")

        return PipelineMetrics(**metrics)

    except Exception as e:
        logger.error(f"Erreur récupération métriques: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.get("/metrics/{scorer_name}", response_model=dict, summary="Métriques d'un scorer")
async def get_scorer_metrics(scorer_name: str):
    """
    Récupère les métriques de performance d'un scorer spécifique.

    - **scorer_name**: Nom du scorer

    Returns:
        Métriques détaillées du scorer incluant temps d'exécution et erreurs
    """
    try:
        from src.scoring.core.score_registry import scorer_registry
        from src.scoring.core.score_pipeline import scoring_pipeline

        # Vérification de l'existence
        scorer_instance = scorer_registry.get_scorer(scorer_name)
        if not scorer_instance:
            raise HTTPException(
                status_code=404,
                detail=f"Scorer '{scorer_name}' non trouvé"
            )

        # Métriques du scorer
        scorer_metadata = scorer_instance.get_score_metadata()

        # Métriques du pipeline pour ce scorer
        pipeline_metrics = scoring_pipeline.get_performance_metrics()
        execution_key = f'{scorer_name}_execution'

        scorer_execution_metrics = pipeline_metrics['execution_metrics'].get(execution_key)
        scorer_errors = pipeline_metrics['error_metrics'].get(f'{scorer_name}_errors', 0)

        result = {
            'scorer_name': scorer_name,
            'metadata': scorer_metadata,
            'execution_metrics': scorer_execution_metrics,
            'total_errors': scorer_errors,
            'timestamp': datetime.now().isoformat()
        }

        logger.info(f"Métriques récupérées pour scorer: {scorer_name}")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur métriques scorer {scorer_name}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.get("/health", response_model=HealthCheckResponse, summary="Health check détaillé")
async def detailed_health_check():
    """
    Health check complet du système de scoring.

    Vérifie:
    - État du registre des scorers
    - État de la configuration
    - État du cache
    - Performance du pipeline

    Returns:
        Status de santé détaillé avec tous les checks
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        health_status = scoring_pipeline.health_check()

        logger.info(f"Health check: {health_status['status']}")

        return HealthCheckResponse(**health_status, uptime_seconds=0)

    except Exception as e:
        logger.error(f"Erreur health check: {str(e)}", exc_info=True)
        raise HTTPException(status_code=503, detail="Service unavailable")


@router.post("/metrics/reset", response_model=dict, summary="Réinitialiser les métriques")
async def reset_metrics():
    """
    Réinitialise toutes les métriques de performance.

    Cette action:
    - Remet à zéro tous les compteurs d'exécution
    - Efface l'historique des temps d'exécution
    - Réinitialise les compteurs d'erreurs
    - Remet à zéro les métriques de tous les scorers

    Returns:
        Confirmation de la réinitialisation
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.score_registry import scorer_registry

        # Reset des métriques du pipeline
        scoring_pipeline.reset_metrics()

        # Reset des métriques de chaque scorer
        reset_count = 0
        for scorer_name in scorer_registry.get_available_scorers(enabled_only=False):
            scorer = scorer_registry.get_scorer(scorer_name)
            if scorer:
                scorer.reset_metrics()
                reset_count += 1

        logger.info("Métriques réinitialisées")

        return {
            'success': True,
            'message': 'Toutes les métriques ont été réinitialisées',
            'pipeline_reset': True,
            'scorers_reset': reset_count,
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Erreur reset métriques: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la réinitialisation: {str(e)}")


@router.get("/pipeline/info", response_model=dict, summary="Informations du pipeline")
async def get_pipeline_info():
    """
    Récupère toutes les informations du pipeline de scoring.

    Inclut:
    - Configuration du pipeline
    - État du registre des scorers
    - Métriques de performance
    - Status de santé
    - Résumé de la configuration

    Returns:
        Informations complètes du pipeline
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        info = scoring_pipeline.get_pipeline_info()

        logger.info("Informations du pipeline récupérées")

        return info

    except Exception as e:
        logger.error(f"Erreur info pipeline: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.get("/stats/summary", response_model=dict, summary="Résumé des statistiques")
async def get_stats_summary():
    """
    Récupère un résumé des statistiques globales du système.

    Fournit une vue d'ensemble rapide:
    - Nombre total de calculs effectués
    - Taux d'erreur global
    - Temps d'exécution moyens
    - Scorers les plus/moins utilisés
    - Cache hit rate

    Returns:
        Résumé statistique du système
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.score_registry import scorer_registry

        # Métriques du pipeline
        metrics = scoring_pipeline.get_performance_metrics()

        # Calcul des statistiques globales
        total_executions = sum(
            m.get('count', 0)
            for m in metrics['execution_metrics'].values()
        )

        total_errors = sum(metrics['error_metrics'].values())

        error_rate = (total_errors / max(1, total_executions)) * 100

        # Scorer le plus utilisé
        scorer_usage = {}
        for key, stats in metrics['execution_metrics'].items():
            if key.endswith('_execution'):
                scorer_name = key.replace('_execution', '')
                scorer_usage[scorer_name] = stats.get('count', 0)

        most_used = max(scorer_usage.items(), key=lambda x: x[1]) if scorer_usage else ('N/A', 0)
        least_used = min(scorer_usage.items(), key=lambda x: x[1]) if scorer_usage else ('N/A', 0)

        # Temps d'exécution moyen global
        pipeline_stats = metrics['execution_metrics'].get('pipeline_execution', {})
        avg_execution_time = pipeline_stats.get('mean', 0)

        logger.info("Résumé statistique généré")

        return {
            'total_calculations': total_executions,
            'total_errors': total_errors,
            'error_rate_percent': round(error_rate, 2),
            'average_execution_time_seconds': round(avg_execution_time, 3),
            'most_used_scorer': {
                'name': most_used[0],
                'usage_count': most_used[1]
            },
            'least_used_scorer': {
                'name': least_used[0],
                'usage_count': least_used[1]
            },
            'total_scorers': len(scorer_registry.get_available_scorers(enabled_only=False)),
            'enabled_scorers': len(scorer_registry.get_available_scorers(enabled_only=True)),
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Erreur résumé stats: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la génération: {str(e)}")


@router.get("/performance/comparison", response_model=dict,
            summary="Comparaison de performance des scorers")
async def compare_scorer_performance():
    """
    Compare les performances de tous les scorers.

    Fournit un classement des scorers par:
    - Temps d'exécution moyen
    - Taux d'erreur
    - Nombre d'utilisations

    Utile pour identifier les scorers à optimiser.

    Returns:
        Comparaison détaillée des performances
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.core.score_registry import scorer_registry

        metrics = scoring_pipeline.get_performance_metrics()

        scorer_performance = []

        for scorer_name in scorer_registry.get_available_scorers(enabled_only=True):
            exec_key = f'{scorer_name}_execution'
            err_key = f'{scorer_name}_errors'

            exec_stats = metrics['execution_metrics'].get(exec_key, {})
            errors = metrics['error_metrics'].get(err_key, 0)

            if exec_stats:
                usage_count = exec_stats.get('count', 0)
                error_rate = (errors / max(1, usage_count)) * 100

                scorer_performance.append({
                    'scorer_name': scorer_name,
                    'usage_count': usage_count,
                    'avg_execution_time': exec_stats.get('mean', 0),
                    'median_execution_time': exec_stats.get('median', 0),
                    'p95_execution_time': exec_stats.get('p95', 0),
                    'error_count': errors,
                    'error_rate_percent': round(error_rate, 2)
                })

        # Tri par temps d'exécution moyen
        sorted_by_time = sorted(scorer_performance, key=lambda x: x['avg_execution_time'], reverse=True)

        # Tri par taux d'erreur
        sorted_by_errors = sorted(scorer_performance, key=lambda x: x['error_rate_percent'], reverse=True)

        logger.info("Comparaison de performance générée")

        return {
            'total_scorers_analyzed': len(scorer_performance),
            'slowest_scorers': sorted_by_time[:5],
            'fastest_scorers': sorted_by_time[-5:],
            'highest_error_rate': sorted_by_errors[:5],
            'lowest_error_rate': sorted_by_errors[-5:],
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Erreur comparaison performance: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la comparaison: {str(e)}")