"""
Router pour les endpoints de calcul de scores.

Endpoints:
- POST /calculate - Calcul de score pour un utilisateur
- POST /calculate/batch - Calcul de scores en batch
- POST /calculate/influence - Analyse d'influence détaillée
- GET /calculate/single/{scorer_name} - Calcul d'un score spécifique
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from typing import List, Optional
import logging
from datetime import datetime
from ..models.requests_model import (
ScoreCalculationRequest,
BatchScoreRequest,
UserDataInput
)
from ..models.responses_model import (
    ScoreResponse,
    BatchScoreResponse,
    InfluenceAnalysisResponse
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/calculate", response_model=ScoreResponse, summary="Calculer les scores d'un utilisateur")
async def calculate_scores(request: ScoreCalculationRequest):
    """
    Calcule tous les scores (ou une sélection) pour un utilisateur Instagram.

    - **user_data**: Données de l'utilisateur (followers, following, posts, bio, etc.)
    - **scorer_names**: Liste optionnelle des scorers à exécuter (tous par défaut)
    - **use_cache**: Utiliser le cache pour améliorer les performances
    - **include_metadata**: Inclure les métadonnées d'exécution (temps, ordre, etc.)

    **IMPORTANT**: Pour les scorers de contenu (ReligiousScorer, QualityScorer, etc.),
    incluez le champ `posts` avec la liste des posts de l'utilisateur.

    Returns:
        ScoreResponse avec tous les scores calculés
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        # Conversion du modèle Pydantic en dict
        user_data_dict = request.user_data.dict(exclude_none=True)

        # Extraction des posts si présents
        # On vérifie plusieurs champs possibles pour compatibilité
        user_posts = None
        if 'posts' in user_data_dict and user_data_dict['posts']:
            user_posts = user_data_dict['posts']
        elif 'recent_posts' in user_data_dict and user_data_dict['recent_posts']:
            user_posts = user_data_dict['recent_posts']

        # Si des posts sont présents, on les ajoute aussi dans 'recent_posts' 
        # pour compatibilité avec certains scorers
        if user_posts:
            user_data_dict['recent_posts'] = user_posts
            user_data_dict['posts'] = user_posts

        # Log pour debug
        logger.info(f"Calcul pour user_id={user_data_dict.get('user_id')}, "
                    f"avec {len(user_posts) if user_posts else 0} posts")

        # Calcul des scores
        result = scoring_pipeline.calculate_scores(
            user_data=user_data_dict,
            scorer_names=request.scorer_names,
            use_cache=request.use_cache,
            include_metadata=request.include_metadata
        )

        logger.info(f"Scores calculés pour user_id={result.get('user_id')}: {len(result.get('scores', {}))} scores")

        return ScoreResponse(**result)

    except Exception as e:
        logger.error(f"Erreur calcul scores: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du calcul des scores: {str(e)}")


@router.post("/calculate/batch", response_model=BatchScoreResponse, summary="Calculer les scores en batch")
async def calculate_batch_scores(
        request: BatchScoreRequest,
        background_tasks: BackgroundTasks
):
    """
    Calcule les scores pour plusieurs utilisateurs en une seule requête.

    Optimisé pour le traitement de grandes quantités d'utilisateurs avec:
    - Traitement parallèle
    - Gestion automatique des erreurs
    - Sous-batching pour les grandes listes

    - **users_data**: Liste des données utilisateurs (max 10000)
    - **scorer_names**: Scorers à exécuter (optionnel)
    - **batch_size**: Taille des sous-batches (défaut: 100)

    Returns:
        BatchScoreResponse avec résumé et résultats détaillés
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        start_time = datetime.now()

        # Conversion des données
        users_data_list = [user.dict(exclude_none=True) for user in request.users_data]

        # Calcul en batch
        results = scoring_pipeline.batch_calculate_scores(
            users_data=users_data_list,
            scorer_names=request.scorer_names,
            batch_size=request.batch_size
        )

        # Calcul des statistiques
        successful = sum(1 for r in results if not r.get('error'))
        failed = len(results) - successful

        execution_time = (datetime.now() - start_time).total_seconds()

        logger.info(
            f"Batch calculé: {len(results)} utilisateurs "
            f"({successful} réussis, {failed} échecs) en {execution_time:.2f}s"
        )

        return BatchScoreResponse(
            total_users=len(request.users_data),
            successful=successful,
            failed=failed,
            results=[ScoreResponse(**r) for r in results],
            total_execution_time_seconds=execution_time
        )

    except Exception as e:
        logger.error(f"Erreur batch scoring: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du batch scoring: {str(e)}")


@router.post("/calculate/influence", response_model=InfluenceAnalysisResponse,
             summary="Analyse d'influence détaillée")
async def analyze_influence(user_data: UserDataInput):
    """
    Analyse détaillée du niveau d'influence d'un compte Instagram.

    Fournit:
    - Score d'influence global
    - Catégorisation (mega/macro/micro-influenceur)
    - Décomposition détaillée du score
    - Points forts et faiblesses
    - Recommandations d'amélioration
    - Percentile estimé

    Returns:
        InfluenceAnalysisResponse avec analyse complète
    """
    try:
        from src.scoring.core.score_registry import scorer_registry

        # Récupération du InfluenceScorer
        influence_scorer = scorer_registry.get_scorer('influence')

        if not influence_scorer:
            raise HTTPException(
                status_code=404,
                detail="InfluenceScorer non disponible"
            )

        # Conversion des données
        user_data_dict = user_data.dict(exclude_none=True)

        # Analyse d'influence
        analysis = influence_scorer.analyze_influence_tier(user_data_dict)

        if 'error' in analysis:
            raise HTTPException(status_code=500, detail=analysis['error'])

        logger.info(
            f"Analyse d'influence: {analysis.get('tier')} "
            f"(score={analysis.get('influence_score'):.3f})"
        )

        return InfluenceAnalysisResponse(**analysis)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur analyse influence: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'analyse: {str(e)}")


@router.get("/calculate/single/{scorer_name}", response_model=dict,
            summary="Calculer un score spécifique")
async def calculate_single_score(
        scorer_name: str,
        user_id: Optional[str] = Query(None, description="ID de l'utilisateur"),
        username: Optional[str] = Query(None, description="Nom d'utilisateur"),
        followers_count: Optional[int] = Query(None, ge=0, description="Nombre de followers"),
        following_count: Optional[int] = Query(None, ge=0, description="Nombre suivis"),
        posts_count: Optional[int] = Query(None, ge=0, description="Nombre de posts"),
        use_cache: bool = Query(True, description="Utiliser le cache")
):
    """
    Calcule uniquement le score d'un scorer spécifique pour un utilisateur.

    Endpoint optimisé pour calculer un seul score rapidement.

    - **scorer_name**: Nom du scorer à exécuter
    - **user_id**: ID de l'utilisateur
    - **followers_count, following_count, posts_count**: Métriques de base
    - **use_cache**: Utiliser le cache

    Returns:
        Dictionnaire avec le score calculé et les métadonnées
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        # Construction des données utilisateur
        user_data = {
            'user_id': user_id,
            'username': username,
            'followers_count': followers_count,
            'following_count': following_count,
            'posts_count': posts_count
        }

        # Suppression des valeurs None
        user_data = {k: v for k, v in user_data.items() if v is not None}

        if not user_data:
            raise HTTPException(
                status_code=400,
                detail="Au moins un paramètre utilisateur est requis"
            )

        # Calcul du score
        start_time = datetime.now()
        score = scoring_pipeline.calculate_single_score(
            user_data=user_data,
            scorer_name=scorer_name,
            use_cache=use_cache
        )

        execution_time = (datetime.now() - start_time).total_seconds()

        if score is None:
            raise HTTPException(
                status_code=404,
                detail=f"Impossible de calculer le score '{scorer_name}'"
            )

        logger.info(f"Score {scorer_name} calculé: {score:.4f} en {execution_time:.3f}s")

        return {
            'scorer_name': scorer_name,
            'score': score,
            'user_id': user_id,
            'execution_time_seconds': execution_time,
            'timestamp': datetime.now().isoformat(),
            'cache_used': use_cache
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur calcul score {scorer_name}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du calcul: {str(e)}")


@router.post("/calculate/custom", response_model=dict,
             summary="Calcul avec pondérations personnalisées")
async def calculate_custom_score(
        user_data: UserDataInput,
        scorer_weights: dict = None
):
    """
    Calcule un score composite avec des pondérations personnalisées.

    Permet de définir des poids personnalisés pour chaque scorer
    afin de créer des scores composites adaptés à des besoins spécifiques.

    - **user_data**: Données de l'utilisateur
    - **scorer_weights**: Dictionnaire {scorer_name: weight}

    Example:
        {
            "influence": 0.5,
            "engagement": 0.3,
            "activity": 0.2
        }

    Returns:
        Score composite personnalisé avec détails de calcul
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline

        if not scorer_weights:
            raise HTTPException(
                status_code=400,
                detail="scorer_weights est requis pour le calcul personnalisé"
            )

        # Normalisation des poids
        total_weight = sum(scorer_weights.values())
        if total_weight == 0:
            raise HTTPException(
                status_code=400,
                detail="La somme des poids doit être > 0"
            )

        normalized_weights = {k: v / total_weight for k, v in scorer_weights.items()}

        # Conversion des données
        user_data_dict = user_data.dict(exclude_none=True)

        # Calcul des scores de base
        scorer_names = list(scorer_weights.keys())
        result = scoring_pipeline.calculate_scores(
            user_data=user_data_dict,
            scorer_names=scorer_names,
            use_cache=True,
            include_metadata=False
        )

        # Calcul du score composite personnalisé
        base_scores = result.get('scores', {})
        custom_score = 0.0
        components = {}

        for scorer_name, weight in normalized_weights.items():
            if scorer_name in base_scores:
                contribution = base_scores[scorer_name] * weight
                custom_score += contribution
                components[scorer_name] = {
                    'score': base_scores[scorer_name],
                    'weight': weight,
                    'contribution': contribution
                }

        logger.info(f"Score personnalisé calculé: {custom_score:.4f}")

        return {
            'custom_score': custom_score,
            'components': components,
            'user_id': result.get('user_id'),
            'timestamp': datetime.now().isoformat(),
            'weights_used': normalized_weights
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur calcul personnalisé: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du calcul: {str(e)}")