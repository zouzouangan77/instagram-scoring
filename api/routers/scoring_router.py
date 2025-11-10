"""
Router pour les endpoints de calcul de scores - ADAPTÉ AUX DTOs.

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

from src.utils.monitoring import format_execution_time

from ..models.requests_model import (
    BatchScoreFromDBRequest,
    ScoreCalculationRequest,
    BatchScoreRequest,
    UserDataInput
)
from ..models.responses_model import (
    ScoreResponse,
    BatchScoreResponse,
    InfluenceAnalysisResponse
)

# NOUVEAU: Import des services et DTOs
from db_data.services.user_service import UserService
from db_data.services.post_service import PostService
from db_data.repositories.user_repository import UserRepository
from db_data.repositories.post_repository import PostRepository
from db_data.loader.data_loader import InstagramDataLoader, LoaderConfig, DatabaseConfig
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO
from src.utils.cache_manager import cache_manager

logger = logging.getLogger(__name__)

router = APIRouter()

# INITIALISATION DES SERVICES
def get_services():
    """Factory pour créer les services (à adapter selon votre setup)."""
    import os
    
    db_config = DatabaseConfig(
        type=os.getenv('DB_TYPE', 'postgresql'),
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', '5432')),
        database=os.getenv('DB_NAME', 'instagram_analyzer'),
        username=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', 'Sam7Zou2')
    )
    
    loader_config = LoaderConfig(
        cache_enabled=True,
        cache_ttl_seconds=1800,
        database=db_config
    )
    
    data_loader = InstagramDataLoader(loader_config, cache_manager)
    
    user_service = UserService(
        repository=UserRepository(data_loader=data_loader)
    )
    post_service = PostService(
        repository=PostRepository(data_loader=data_loader)
    )
    
    return user_service, post_service


def resolve_user_and_posts(user_input: UserDataInput) -> tuple:
    """
    Résout l'utilisateur et ses posts à partir de l'input.
    
    Args:
        user_input: Input utilisateur (ID ou données complètes)
        
    Returns:
        Tuple (UserEntityDTO, List[PostEntityDTO])
    """
    user_service, post_service = get_services()
    
    # Cas 1: user_id fourni -> lookup en base
    if user_input.user_id:
        user = user_service.get_user(user_input.user_id)
        
        if not user:
            raise HTTPException(
                status_code=404,
                detail=f"Utilisateur '{user_input.user_id}' non trouvé en base"
            )
        
        # Récupérer les posts si demandé
        posts = []
        if user_input.fetch_posts:
            posts = post_service.get_user_posts(user.id)
            logger.info(f"✅ {len(posts)} posts récupérés pour {user.id}")
        
        return user, posts
    
    # Cas 2: user_data fourni -> construire le DTO
    elif user_input.user_data:
        try:
            user = UserEntityDTO(**user_input.user_data)
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Données user_data invalides: {str(e)}"
            )
        
        # Construire les posts si fournis
        posts = []
        if user_input.posts:
            try:
                posts = [PostEntityDTO(**post_data) for post_data in user_input.posts]
            except Exception as e:
                raise HTTPException(
                    status_code=400,
                    detail=f"Données posts invalides: {str(e)}"
                )
        
        return user, posts
    
    else:
        raise HTTPException(
            status_code=400,
            detail="user_id OU user_data doit être fourni"
        )


@router.post("/calculate", response_model=ScoreResponse, summary="Calculer les scores d'un utilisateur")
async def calculate_scores(request: ScoreCalculationRequest):
    """
    Calcule tous les scores (ou une sélection) pour un utilisateur Instagram.
    
    **DEUX OPTIONS D'UTILISATION:**
    
    1. **Lookup en base** (recommandé):
       - Fournir `user_id` uniquement
       - Les données et posts sont automatiquement récupérés
    
    2. **Données complètes**:
       - Fournir `user_data` (UserEntityDTO) et optionnellement `posts` (PostEntityDTO[])
       - Utile pour tester sans base de données
    
    **scorer_names:**
    - `None` ou `[]` = tous les scorers activés seront exécutés
    - `["scorer1", "scorer2"]` = uniquement ces scorers seront exécutés
    
    Args:
        request: Requête avec user_input, scorer_names, etc.
    
    Returns:
        ScoreResponse avec tous les scores calculés
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        
        # ✅ RÉSOLUTION: Récupérer UserEntityDTO et PostEntityDTO
        user, posts = resolve_user_and_posts(request.user_input)
        
        # ✅ FIX: Normaliser scorer_names ([] -> None pour "tous les scorers")
        scorer_names = request.scorer_names
        if scorer_names is not None and len(scorer_names) == 0:
            logger.info("scorer_names est une liste vide, calcul de tous les scorers")
            scorer_names = None
        
        logger.info(
            f"🔍 Calcul pour user_id={user.id}, "
            f"username={user.name}, "
            f"{len(posts)} posts, "
            f"scorers={scorer_names if scorer_names else 'TOUS'}"
        )
        
        # ✅ APPEL DU PIPELINE avec les DTOs
        result = scoring_pipeline.calculate_scores(
            user=user,
            posts=posts,
            scorer_names=scorer_names,
            use_cache=request.use_cache,
            include_metadata=request.include_metadata
        )
        
        logger.info(
            f"✅ Scores calculés pour {user.id}: "
            f"{len(result.get('scores', {}))} scores"
        )
        
        return ScoreResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur calcul scores: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors du calcul des scores: {str(e)}"
        )



@router.post("/calculate/batch", response_model=BatchScoreResponse, summary="Calculer les scores en batch")
async def calculate_batch_scores(
    request: BatchScoreRequest,
    background_tasks: BackgroundTasks
):
    """
    Calcule les scores pour plusieurs utilisateurs en une seule requête.
    
    Optimisé pour le traitement de grandes quantités avec:
    - Traitement parallèle
    - Gestion automatique des erreurs
    - Lookup automatique en base si user_id fourni
    
    Args:
        request: Liste d'utilisateurs (IDs ou données complètes)
    
    Returns:
        BatchScoreResponse avec résumé et résultats détaillés
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        
        start_time = datetime.now()

        # ✅ FIX: Normaliser scorer_names
        scorer_names = request.scorer_names
        if scorer_names is not None and len(scorer_names) == 0:
            scorer_names = None
        
        logger.info(
            f"📊 Batch de {len(request.users_input)} utilisateurs, "
            f"scorers={scorer_names if scorer_names else 'TOUS'}"
        )
        
        # ✅ RÉSOLUTION: Convertir tous les inputs en DTOs
        users_list = []
        posts_by_user = {}
        
        for user_input in request.users_input:
            try:
                user, posts = resolve_user_and_posts(user_input)
                users_list.append(user)
                posts_by_user[user.id] = posts
            except HTTPException as e:
                logger.warning(f"⚠️ Utilisateur ignoré: {e.detail}")
                continue
        
        if not users_list:
            raise HTTPException(
                status_code=400,
                detail="Aucun utilisateur valide dans le batch"
            )
        
        logger.info(f"📊 Batch de {len(users_list)} utilisateurs à scorer")
        
        # ✅ APPEL DU PIPELINE avec les DTOs
        results = scoring_pipeline.batch_calculate_scores(
            users=users_list,
            posts_by_user=posts_by_user,
            scorer_names=request.scorer_names,
            batch_size=request.batch_size
        )
        
        # Calcul des statistiques
        successful = sum(1 for r in results if not r.get('error'))
        failed = len(results) - successful
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        logger.info(
            f"✅ Batch calculé: {len(results)} utilisateurs "
            f"({successful} réussis, {failed} échecs) en {execution_time:.2f}s"
        )
        
        return BatchScoreResponse(
            total_users=len(request.users_input),
            successful=successful,
            failed=failed,
            results=[ScoreResponse(**r) for r in results],
            total_execution_time_seconds=execution_time
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur batch scoring: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors du batch scoring: {str(e)}"
        )


@router.post("/calculate/batch/from-db", response_model=BatchScoreResponse, 
             summary="Calculer les scores en batch depuis la base de données")
async def calculate_batch_scores_from_db(
    request: BatchScoreFromDBRequest,
    background_tasks: BackgroundTasks
):
    """
    Calcule les scores pour plusieurs utilisateurs récupérés depuis la base de données.
    
    **Avantages:**
    - Pas besoin de fournir manuellement les données utilisateur
    - Pagination intégrée (limit/offset)
    - Filtrage optionnel des utilisateurs
    - Récupération automatique des posts
    
    **Exemple d'utilisation:**
    ```json
    {
        "limit": 500,
        "offset": 0,
        "scorer_names": ["influence", "engagement"],
        "batch_size": 100,
        "fetch_posts": true,
        "filter_criteria": {
            "min_followers": 1000
        }
    }
    ```
    
    **Filtres disponibles:**
    - `min_followers`: Nombre minimum de followers
    - `max_followers`: Nombre maximum de followers
    - `verified`: Compte vérifié (true/false)
    - `has_bio`: A une biographie (true/false)
    - `min_posts`: Nombre minimum de posts
    
    Args:
        request: Configuration du batch avec limit, offset et filtres
    
    Returns:
        BatchScoreResponse avec résumé et résultats détaillés
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        
        start_time = datetime.now()
        
        
        # Normaliser scorer_names
        scorer_names = request.scorer_names
        if scorer_names is not None and len(scorer_names) == 0:
            scorer_names = None
        
        # ✅ Ajuster automatiquement le batch_size si trop élevé
        effective_batch_size = min(request.batch_size, 50)  # Max 50 en parallèle
        if effective_batch_size != request.batch_size:
            logger.info(
                f"⚠️ batch_size réduit de {request.batch_size} à {effective_batch_size} "
                "pour éviter les timeouts"
            )
        
        logger.info(
            f"📊 Batch depuis DB: limit={request.limit}, "
            f"scorers={scorer_names if scorer_names else 'TOUS'}, "
            f"batch_size={effective_batch_size}"
        )
        
        # Récupération des services
        user_service, post_service = get_services()
        
        # Récupération des utilisateurs
        users_from_db = user_service.list_users(limit=request.limit)
        
        if not users_from_db:
            raise HTTPException(
                status_code=404,
                detail="Aucun utilisateur trouvé"
            )
        
        logger.info(f"✅ {len(users_from_db)} utilisateurs récupérés de la DB")
        
        # Préparation des données
        users_list = []
        posts_by_user = {}
        
        for user_dto in users_from_db:
            try:
                users_list.append(user_dto)
                
                if request.fetch_posts:
                    posts = post_service.get_user_posts(user_dto.id)
                    posts_by_user[user_dto.id] = posts
                else:
                    posts_by_user[user_dto.id] = []
                    
            except Exception as e:
                logger.warning(f"⚠️ Erreur pour {user_dto.id}: {str(e)}")
                continue
        
        if not users_list:
            raise HTTPException(
                status_code=400,
                detail="Aucun utilisateur valide"
            )
        
        logger.info(f"🔄 Calcul des scores pour {len(users_list)} utilisateurs...")
        
        # ✅ CALCUL PAR MINI-BATCHES avec logging progressif
        all_results = []
        total_batches = (len(users_list) + effective_batch_size - 1) // effective_batch_size
        
        for batch_idx in range(0, len(users_list), effective_batch_size):
            batch_num = batch_idx // effective_batch_size + 1
            batch_users = users_list[batch_idx:batch_idx + effective_batch_size]
            batch_posts = {
                uid: posts_by_user.get(uid, []) 
                for user in batch_users 
                for uid in [user.id]
            }
            
            logger.info(
                f"📦 Batch {batch_num}/{total_batches}: "
                f"Traitement de {len(batch_users)} utilisateurs..."
            )
            
            try:
                batch_results = scoring_pipeline.batch_calculate_scores(
                    users=batch_users,
                    posts_by_user=batch_posts,
                    scorer_names=scorer_names,
                    batch_size=len(batch_users)  # Traiter tout le mini-batch ensemble
                )
                
                all_results.extend(batch_results)
                
                successful_in_batch = sum(1 for r in batch_results if not r.get('error'))
                logger.info(
                    f"✅ Batch {batch_num}/{total_batches} terminé: "
                    f"{successful_in_batch}/{len(batch_results)} succès"
                )
                
            except TimeoutError as e:
                logger.error(
                    f"⏱️ Timeout sur batch {batch_num}/{total_batches}: {str(e)}"
                )
                # Ajouter des erreurs pour les utilisateurs non traités
                for user in batch_users:
                    all_results.append({
                        'user_id': user.id,
                        'username': user.name,
                        'scores': {},
                        'error': f'Timeout batch {batch_num}',
                        'timestamp': datetime.now().isoformat()
                    })
            
            except Exception as e:
                logger.error(
                    f"❌ Erreur sur batch {batch_num}/{total_batches}: {str(e)}"
                )
                # Continuer avec le batch suivant
                for user in batch_users:
                    all_results.append({
                        'user_id': user.id,
                        'username': user.name,
                        'scores': {},
                        'error': str(e),
                        'timestamp': datetime.now().isoformat()
                    })
        
        # Calcul des statistiques finales
        successful = sum(1 for r in all_results if not r.get('error'))
        failed = len(all_results) - successful
        execution_time = (datetime.now() - start_time).total_seconds()
        
        logger.info(
            f"🎉 Batch DB terminé: {len(all_results)} utilisateurs "
            f"({successful} réussis, {failed} échecs) "
            f"en {format_execution_time(execution_time)}"
        )
     
        avg_time_per_user = execution_time / len(all_results) if all_results else 0
        logger.info(
            f"📊 Statistiques: "
            f"Temps moyen/utilisateur: {avg_time_per_user:.2f}s, "
            f"Taux de réussite: {successful/len(all_results)*100:.1f}%"
        )
        
        return BatchScoreResponse(
            total_users=len(users_list),
            successful=successful,
            failed=failed,
            results=[ScoreResponse(**r) for r in all_results],
            total_execution_time_seconds=execution_time
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur batch scoring depuis DB: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors du batch scoring: {str(e)}"
        )

@router.post("/calculate/influence", response_model=InfluenceAnalysisResponse,
             summary="Analyse d'influence détaillée")
async def analyze_influence(user_input: UserDataInput):
    """
    Analyse détaillée du niveau d'influence d'un compte Instagram.
    
    Fournit:
    - Score d'influence global
    - Catégorisation (mega/macro/micro-influenceur)
    - Décomposition détaillée du score
    - Points forts et faiblesses
    - Recommandations
    
    Args:
        user_input: ID ou données complètes de l'utilisateur
    
    Returns:
        InfluenceAnalysisResponse avec analyse complète
    """
    try:
        from src.scoring.core.score_registry import scorer_registry
        
        # ✅ RÉSOLUTION
        user, posts = resolve_user_and_posts(user_input)
        
        # Récupération du InfluenceScorer
        influence_scorer = scorer_registry.get_scorer('influence')
        
        if not influence_scorer:
            raise HTTPException(
                status_code=404,
                detail="InfluenceScorer non disponible"
            )
        
        # ✅ ANALYSE avec le DTO
        # Note: Adapter si analyze_influence_tier existe
        # Sinon utiliser calculate + get_influence_breakdown
        if hasattr(influence_scorer, 'get_influence_breakdown'):
            analysis = influence_scorer.get_influence_breakdown(user, posts)
        else:
            score = influence_scorer.calculate_safe(user, posts)
            analysis = {
                'influence_score': score,
                'tier': 'unknown',
                'tier_description': 'Analyse non disponible'
            }
        
        logger.info(
            f"✅ Analyse d'influence: {analysis.get('tier')} "
            f"(score={analysis.get('influence_score', 0):.3f})"
        )
        
        return InfluenceAnalysisResponse(**analysis)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur analyse influence: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors de l'analyse: {str(e)}"
        )


@router.get("/calculate/single/{scorer_name}", response_model=dict,
            summary="Calculer un score spécifique")
async def calculate_single_score(
    scorer_name: str,
    user_id: str = Query(..., description="ID de l'utilisateur"),
    fetch_posts: bool = Query(True, description="Récupérer les posts"),
    use_cache: bool = Query(True, description="Utiliser le cache")
):
    """
    Calcule uniquement le score d'un scorer spécifique pour un utilisateur.
    
    Endpoint optimisé pour calculer un seul score rapidement via lookup en base.
    
    Args:
        scorer_name: Nom du scorer à exécuter
        user_id: ID de l'utilisateur en base
        fetch_posts: Récupérer les posts (requis pour certains scorers)
        use_cache: Utiliser le cache
    
    Returns:
        Dictionnaire avec le score calculé et les métadonnées
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        
        # ✅ RÉSOLUTION
        user_input = UserDataInput(user_id=user_id, fetch_posts=fetch_posts)
        user, posts = resolve_user_and_posts(user_input)
        
        # Calcul du score
        start_time = datetime.now()
        score = scoring_pipeline.calculate_single_score(
            user=user,
            posts=posts,
            scorer_name=scorer_name,
            use_cache=use_cache
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        if score is None:
            raise HTTPException(
                status_code=404,
                detail=f"Impossible de calculer le score '{scorer_name}'"
            )
        
        logger.info(
            f"✅ Score {scorer_name} calculé: {score:.4f} "
            f"en {execution_time:.3f}s"
        )
        
        return {
            'scorer_name': scorer_name,
            'score': score,
            'user_id': user.id,
            'username': user.name,
            'execution_time_seconds': execution_time,
            'timestamp': datetime.now().isoformat(),
            'cache_used': use_cache
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"❌ Erreur calcul score {scorer_name}: {str(e)}", 
            exc_info=True
        )
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors du calcul: {str(e)}"
        )


@router.post("/calculate/custom", response_model=dict,
             summary="Calcul avec pondérations personnalisées")
async def calculate_custom_score(
    user_input: UserDataInput,
    scorer_weights: dict = None
):
    """
    Calcule un score composite avec des pondérations personnalisées.
    
    Args:
        user_input: ID ou données complètes de l'utilisateur
        scorer_weights: Dictionnaire {scorer_name: weight}
    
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
        
        # ✅ RÉSOLUTION
        user, posts = resolve_user_and_posts(user_input)
        
        # Calcul des scores de base
        scorer_names = list(scorer_weights.keys())
        result = scoring_pipeline.calculate_scores(
            user=user,
            posts=posts,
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
        
        logger.info(f"✅ Score personnalisé calculé: {custom_score:.4f}")
        
        return {
            'custom_score': custom_score,
            'components': components,
            'user_id': user.id,
            'username': user.name,
            'timestamp': datetime.now().isoformat(),
            'weights_used': normalized_weights
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur calcul personnalisé: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Erreur lors du calcul: {str(e)}"
        )