"""
Router pour la gestion des scorers.

Endpoints:
- GET /list - Liste de tous les scorers
- GET /{scorer_name} - Informations sur un scorer
- GET /{scorer_name}/metadata - Métadonnées d'un scorer
- GET /categories/{category} - Scorers par catégorie
- POST /{scorer_name}/reload - Recharger un scorer
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
import logging
from ..models.enums_model import ScorerCategory
from ..models.scorers_info_model import (
    ScorerInfo,
    ScorerListResponse,
    ScorerMetadata,
)

logger = logging.getLogger(__name__)

router = APIRouter()


def get_scorer_performance(scorer_instance) -> Optional[dict]:
    """
    Récupère les métriques de performance d'un scorer.
    
    Args:
        scorer_instance: Instance du scorer
        
    Returns:
        Dict des métriques ou None si non disponible
    """
    if hasattr(scorer_instance, 'get_performance_metrics'):
        return scorer_instance.get_performance_metrics()
    
    # Fallback: retourner des métriques basiques si disponibles
    metrics = {}
    if hasattr(scorer_instance, '_last_execution_time'):
        metrics['last_execution_time'] = scorer_instance._last_execution_time
    if hasattr(scorer_instance, '_total_executions'):
        metrics['total_executions'] = scorer_instance._total_executions
    
    return metrics if metrics else None


@router.get("/list", response_model=ScorerListResponse, summary="Liste des scorers disponibles")
async def list_scorers(
        category: Optional[ScorerCategory] = Query(None, description="Filtrer par catégorie"),
        enabled_only: bool = Query(True, description="Seulement les scorers activés")
):
    """
    Récupère la liste de tous les scorers disponibles dans le système.

    - **category**: Filtrer par catégorie (profile, content, demographie)
    - **enabled_only**: Inclure seulement les scorers activés

    Returns:
        Liste complète des scorers avec leurs informations
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        # Récupération des scorers
        scorer_names = scorer_registry.get_available_scorers(
            category=category.value if category else None,
            enabled_only=enabled_only
        )

        # Construction de la liste détaillée
        scorers_info = []
        for scorer_name in scorer_names:
            scorer_instance = scorer_registry.get_scorer(scorer_name)
            metadata = scorer_registry.get_scorer_metadata(scorer_name)

            if scorer_instance:
                scorer_info = ScorerInfo(
                    name=scorer_name,
                    enabled=scorer_instance.enabled,
                    version=scorer_instance.version,
                    metadata=ScorerMetadata(**metadata) if metadata else None,
                    performance=get_scorer_performance(scorer_instance)
                )
                scorers_info.append(scorer_info)

        # Comptage par catégorie
        category_counts = {}
        for cat in ScorerCategory:
            cat_scorers = scorer_registry.get_available_scorers(
                category=cat.value,
                enabled_only=enabled_only
            )
            category_counts[cat.value] = len(cat_scorers)

        logger.info(f"Liste des scorers récupérée: {len(scorers_info)} scorers")

        return ScorerListResponse(
            total_scorers=len(scorers_info),
            scorers=scorers_info,
            categories=category_counts
        )

    except Exception as e:
        logger.error(f"Erreur récupération liste scorers: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.get("/{scorer_name}", response_model=ScorerInfo, summary="Informations sur un scorer")
async def get_scorer_info(scorer_name: str):
    """
    Récupère les informations détaillées d'un scorer spécifique.

    - **scorer_name**: Nom du scorer (ex: 'influence', 'engagement')

    Returns:
        Informations complètes du scorer incluant métadonnées et performance
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        # Vérification de l'existence
        scorer_instance = scorer_registry.get_scorer(scorer_name)
        if not scorer_instance:
            raise HTTPException(
                status_code=404,
                detail=f"Scorer '{scorer_name}' non trouvé"
            )

        # Récupération des métadonnées
        metadata = scorer_registry.get_scorer_metadata(scorer_name)

        scorer_info = ScorerInfo(
            name=scorer_name,
            enabled=scorer_instance.enabled,
            version=scorer_instance.version,
            metadata=ScorerMetadata(**metadata) if metadata else None,
            performance=get_scorer_performance(scorer_instance)
        )

        logger.info(f"Informations récupérées pour scorer: {scorer_name}")

        return scorer_info

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur récupération scorer {scorer_name}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.get("/{scorer_name}/metadata", response_model=ScorerMetadata,
            summary="Métadonnées d'un scorer")
async def get_scorer_metadata(scorer_name: str):
    """
    Récupère uniquement les métadonnées d'un scorer.

    Les métadonnées incluent:
    - Nom de classe et module
    - Catégorie
    - Description
    - Champs requis
    - Range de sortie
    - Dépendances

    Returns:
        Métadonnées du scorer
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        metadata = scorer_registry.get_scorer_metadata(scorer_name)

        if not metadata:
            raise HTTPException(
                status_code=404,
                detail=f"Métadonnées non trouvées pour '{scorer_name}'"
            )

        return ScorerMetadata(**metadata)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur métadonnées {scorer_name}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.get("/categories/{category}", response_model=ScorerListResponse,
            summary="Scorers par catégorie")
async def get_scorers_by_category(
        category: ScorerCategory,
        enabled_only: bool = Query(True, description="Seulement les scorers activés")
):
    """
    Récupère tous les scorers d'une catégorie spécifique.

    Catégories disponibles:
    - **profile**: Scorers basés sur le profil (influence, etc.)
    - **content**: Scorers basés sur le contenu (engagement, qualité)
    - **demographie**: Scorers démographiques

    Returns:
        Liste des scorers de la catégorie
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        scorer_names = scorer_registry.get_available_scorers(
            category=category.value,
            enabled_only=enabled_only
        )

        scorers_info = []
        for scorer_name in scorer_names:
            scorer_instance = scorer_registry.get_scorer(scorer_name)
            metadata = scorer_registry.get_scorer_metadata(scorer_name)

            if scorer_instance:
                scorer_info = ScorerInfo(
                    name=scorer_name,
                    enabled=scorer_instance.enabled,
                    version=scorer_instance.version,
                    metadata=ScorerMetadata(**metadata) if metadata else None,
                    performance=get_scorer_performance(scorer_instance)
                )
                scorers_info.append(scorer_info)

        logger.info(f"Scorers catégorie {category.value}: {len(scorers_info)} scorers")

        return ScorerListResponse(
            total_scorers=len(scorers_info),
            scorers=scorers_info,
            categories={category.value: len(scorers_info)}
        )

    except Exception as e:
        logger.error(f"Erreur catégorie {category.value}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")


@router.post("/{scorer_name}/reload", response_model=dict, summary="Recharger un scorer")
async def reload_scorer(scorer_name: str):
    """
    Recharge un scorer avec sa configuration mise à jour.

    Utile après modification de la configuration d'un scorer
    pour appliquer les changements sans redémarrer l'API.

    - **scorer_name**: Nom du scorer à recharger

    Returns:
        Confirmation du rechargement avec les nouvelles informations
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        # Vérification de l'existence
        if scorer_name not in scorer_registry._scorers:
            raise HTTPException(
                status_code=404,
                detail=f"Scorer '{scorer_name}' non trouvé"
            )

        # Rechargement
        scorer_registry.reload_scorer(scorer_name)

        # Récupération des nouvelles infos
        scorer_instance = scorer_registry.get_scorer(scorer_name)

        logger.info(f"Scorer rechargé: {scorer_name}")

        return {
            'success': True,
            'scorer_name': scorer_name,
            'version': scorer_instance.version if scorer_instance else 'unknown',
            'enabled': scorer_instance.enabled if scorer_instance else False,
            'message': f"Scorer '{scorer_name}' rechargé avec succès"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur rechargement {scorer_name}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du rechargement: {str(e)}")


@router.get("/execution-order", response_model=dict, summary="Ordre d'exécution des scorers")
async def get_execution_order(
        scorer_names: Optional[List[str]] = Query(None, description="Scorers à ordonner")
):
    """
    Récupère l'ordre d'exécution optimal des scorers en fonction de leurs dépendances.

    Utilise un tri topologique pour déterminer l'ordre correct d'exécution
    en respectant les dépendances entre scorers.

    - **scorer_names**: Liste de scorers à ordonner (tous si non spécifié)

    Returns:
        Ordre d'exécution optimal avec détails des dépendances
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        # Détermination de l'ordre
        execution_order = scorer_registry.get_execution_order(scorer_names)

        # Récupération des dépendances pour chaque scorer
        dependencies_map = {}
        for scorer_name in execution_order:
            dependencies_map[scorer_name] = list(
                scorer_registry._dependencies.get(scorer_name, set())
            )

        logger.info(f"Ordre d'exécution calculé pour {len(execution_order)} scorers")

        return {
            'execution_order': execution_order,
            'total_scorers': len(execution_order),
            'dependencies': dependencies_map,
            'has_dependencies': any(len(deps) > 0 for deps in dependencies_map.values())
        }

    except ValueError as e:
        # Dépendances circulaires
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Erreur calcul ordre d'exécution: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du calcul: {str(e)}")


@router.get("/dependencies/validate", response_model=dict,
            summary="Valider les dépendances")
async def validate_dependencies():
    """
    Valide que toutes les dépendances entre scorers sont satisfaites.

    Vérifie:
    - Que tous les scorers requis sont enregistrés
    - Que tous les scorers requis sont activés
    - Qu'il n'y a pas de dépendances circulaires

    Returns:
        Rapport de validation avec erreurs éventuelles
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        # Validation des dépendances
        errors = scorer_registry.validate_dependencies()

        is_valid = len(errors) == 0

        logger.info(f"Validation dépendances: {'✓ OK' if is_valid else '✗ ERREURS'}")

        return {
            'valid': is_valid,
            'total_errors': len(errors),
            'errors': errors,
            'message': 'Toutes les dépendances sont satisfaites' if is_valid else 'Erreurs de dépendances détectées'
        }

    except Exception as e:
        logger.error(f"Erreur validation dépendances: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la validation: {str(e)}")


@router.get("/registry/summary", response_model=dict, summary="Résumé du registre")
async def get_registry_summary():
    """
    Récupère un résumé complet de l'état du registre des scorers.

    Inclut:
    - Nombre total de scorers
    - Scorers activés/désactivés
    - Répartition par catégorie
    - Erreurs de dépendances
    - Scorers instanciés

    Returns:
        Résumé détaillé du registre
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        summary = scorer_registry.get_registry_summary()

        logger.info("Résumé du registre récupéré")

        return summary

    except Exception as e:
        logger.error(f"Erreur résumé registre: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération: {str(e)}")