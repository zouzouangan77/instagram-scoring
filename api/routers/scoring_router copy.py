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


from db_data.database import get_database_config
from src.utils.monitoring import format_execution_time
from src.utils.synthesis import convert_numpy_types, create_csv_response, create_excel_response, create_multi_sheet_excel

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
    
    db_config_dict = get_database_config()
    
    db_config = DatabaseConfig(
        type=db_config_dict['type'],
        host=db_config_dict['host'],
        port=db_config_dict['port'],
        database=db_config_dict['database'],
        username=db_config_dict['username'],
        password=db_config_dict['password']
    )
    
    logger.info(
        f"🔌 Connexion DB configurée: "
        f"{db_config.database}@{db_config.host}:{db_config.port} "
        f"(user: {db_config.username})"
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
    
    return user_service, post_service,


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
    


# ✅ NOUVEAU ENDPOINT: Analyse de réceptivité détaillée
@router.post("/calculate/receptivity", response_model=dict,
             summary="Analyse de réceptivité spirituelle détaillée")
async def analyze_receptivity(user_input: UserDataInput):
    """
    Analyse détaillée de la réceptivité spirituelle d'un compte Instagram.
    
    Fournit:
    - Score de réceptivité à l'évangile (gospel_receptivity)
    - Décomposition (religious + sentiment)
    - Niveau de réceptivité (très élevée / élevée / modérée / faible)
    - Forces et faiblesses du profil
    - Recommandations d'approche
    
    Args:
        user_input: ID ou données complètes de l'utilisateur
    
    Returns:
        Analyse complète de réceptivité avec recommandations
    """
    try:
        from src.scoring.core.score_registry import scorer_registry
        
        # Résolution
        user, posts = resolve_user_and_posts(user_input)
        
        # Récupération du GospelReceptivityScorer
        receptivity_scorer = scorer_registry.get_scorer('gospel_receptivity')
        
        if not receptivity_scorer:
            raise HTTPException(
                status_code=404,
                detail="GospelReceptivityScorer non disponible"
            )
        
        # Calcul des scores dépendants (religious et sentiment)
        from src.scoring.core.score_pipeline import scoring_pipeline
        
        base_result = scoring_pipeline.calculate_scores(
            user=user,
            posts=posts,
            scorer_names=['religious', 'sentiment'],
            use_cache=True,
            include_metadata=False
        )
        
        base_scores = base_result.get('scores', {})
        
        # Injection des dépendances
        receptivity_scorer.set_dependency_scores(base_scores)
        
        # Analyse détaillée
        if hasattr(receptivity_scorer, 'get_receptivity_breakdown'):
            analysis = receptivity_scorer.get_receptivity_breakdown(user, posts)
        else:
            # Fallback : calcul simple
            score = receptivity_scorer.calculate(user, posts)
            analysis = {
                'composite_score': score,
                'component_scores': base_scores,
                'receptivity_level': {
                    'level': 'high' if score >= 0.7 else 'moderate' if score >= 0.5 else 'low',
                    'score': score
                }
            }
        
        logger.info(
            f"✅ Analyse réceptivité: {analysis.get('receptivity_level', {}).get('level')} "
            f"(score={analysis.get('composite_score', 0):.3f})"
        )
        
        return analysis
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur analyse réceptivité: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'analyse: {str(e)}"
        )


# ✅ NOUVEAU ENDPOINT: Synthèse d'évangélisation
@router.post("/calculate/evangelization-synthesis", response_model=dict,
             summary="Synthèse complète du potentiel d'évangélisation")
async def generate_evangelization_synthesis(
    user_input: UserDataInput,
    target_city: str = Query("rouen", description="Ville cible pour la géolocalisation")
):
    """
    Génère une synthèse complète et structurée du potentiel d'évangélisation.
    
    **Cette synthèse remplace le score composite evangelization_potential.**
    
    Au lieu d'un simple score numérique, vous obtenez :
    - **Évaluations détaillées** par dimension (réceptivité, étudiant, influence, etc.)
    - **Type de profil identifié** (étudiant local réceptif, influenceur spirituel, etc.)
    - **Recommandations d'action concrètes** (timeline, canaux, message type)
    - **Actions spécifiques** selon la priorité et le statut du compte
    - **Commentaires explicatifs** pour chaque dimension
    
    **Dimensions analysées :**
    - 📊 Réceptivité spirituelle (gospelreceptivity)
    - 🎓 Profil étudiant (student)
    - 📢 Influence (influence)
    - 🏃 Activité (activity)
    - 📍 Localisation (geographic)
    - ✅ Autorité (authority)
    - 🔒 Statut du compte (privé/public)
    
    **Niveaux de priorité :**
    - 🔴 CRITIQUE (>75%) : Contact dans les 24-48h
    - 🟠 ÉLEVÉE (>55%) : Contact dans la semaine
    - 🟡 MOYENNE (>35%) : Contact dans le mois
    - 🟢 FAIBLE (<35%) : Suivi progressif
    
    Args:
        user_input: ID ou données complètes de l'utilisateur
        target_city: Ville cible pour évaluation géographique (défaut: rouen)
    
    Returns:
        Synthèse complète avec évaluations, recommandations et actions
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        
        # Résolution
        user, posts = resolve_user_and_posts(user_input)
        
        # Vérification que le synthesizer est disponible
        if not scoring_pipeline.synthesizer:
            # Initialisation on-demand avec la ville spécifiée
            from src.scoring.synthesis.evangelization_synthesis import EvangelizationSynthesizer
            scoring_pipeline.synthesizer = EvangelizationSynthesizer(target_city=target_city)
            logger.info(f"✓ Synthesizer initialisé on-demand (ville: {target_city})")
        
        if scoring_pipeline.synthesizer.target_city != target_city:
            scoring_pipeline.synthesizer.target_city = target_city
            if hasattr(scoring_pipeline.synthesizer, "geographic_scorer"):
                scoring_pipeline.synthesizer.geographic_scorer.target_city = target_city
            logger.info(f"✓ Mise à jour forcée du scorer géographique pour {target_city}")
        
        # Génération de la synthèse
        logger.info(f"🔍 Génération synthèse pour {user.name} (ville: {target_city})")
        
        synthesis_dict = scoring_pipeline.generate_synthesis_only(
            user=user,
            posts=posts,
            use_cache=True
        )
        
        # Mise à jour du nom de la ville dans le résultat si nécessaire
        if 'location' in synthesis_dict:
            synthesis_dict['location']['target_city'] = target_city.replace('_', ' ').title()
        
        logger.info(
            f"✅ Synthèse générée: "
            f"priorité={synthesis_dict.get('recommendation', {}).get('priority')}, "
            f"type={synthesis_dict.get('profile_type')}"
        )
        
        return synthesis_dict
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur génération synthèse: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de la génération de la synthèse: {str(e)}"
        )


# ✅ NOUVEAU ENDPOINT: Batch synthesis
@router.post("/calculate/evangelization-synthesis/batch", response_model=dict,
             summary="Synthèse d'évangélisation en batch")
async def generate_batch_evangelization_synthesis(
    request: BatchScoreRequest,
    target_city: str = Query("rouen", description="Ville cible"),
    background_tasks: BackgroundTasks = None
):
    """
    Génère les synthèses d'évangélisation pour plusieurs utilisateurs en batch.
    
    Optimisé pour le traitement de grandes quantités avec:
    - Traitement parallèle
    - Gestion automatique des erreurs
    - Export facilité (résumés + détails)
    
    Args:
        request: Liste d'utilisateurs
        target_city: Ville cible pour toutes les synthèses
        background_tasks: Tâches en arrière-plan (optionnel)
    
    Returns:
        Liste des synthèses avec résumé et statistiques
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.synthesis.evangelization_synthesis import EvangelizationSynthesizer
        
        start_time = datetime.now()
        
        logger.info(
            f"📊 Batch synthèse: {len(request.users_input)} utilisateurs, "
            f"ville={target_city}"
        )
        
        # Initialisation du synthesizer
        synthesizer = EvangelizationSynthesizer(target_city=target_city)
        
        # Résolution de tous les utilisateurs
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
        
        logger.info(f"🔄 Génération de {len(users_list)} synthèses...")
        
        # Génération des synthèses
        syntheses = []
        errors = []
        
        for user in users_list:
            try:
                # Calcul des scores
                result = scoring_pipeline.calculate_scores(
                    user=user,
                    posts=posts_by_user.get(user.id, []),
                    use_cache=True
                )
                
                scores = result.get('scores', {})
                
                # Extraction des métriques
                additional_metrics = scoring_pipeline._extract_additional_metrics(
                    user,
                    posts_by_user.get(user.id, []),
                    scores
                )
                
                # Génération de la synthèse
                synthesis = synthesizer.synthesize(
                    user=user,
                    scores=scores,
                    additional_metrics=additional_metrics
                )
                
                syntheses.append(synthesis.to_dict())
                
            except Exception as e:
                logger.error(f"❌ Erreur synthèse pour {user.name}: {str(e)}")
                errors.append({
                    'user_id': user.id,
                    'username': user.name,
                    'error': str(e)
                })
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        # Statistiques
        priority_counts = {}
        for synthesis in syntheses:
            priority = synthesis.get('recommendation', {}).get('priority', 'UNKNOWN')
            priority_counts[priority] = priority_counts.get(priority, 0) + 1
        
        logger.info(
            f"✅ Batch synthèse terminé: {len(syntheses)} succès, "
            f"{len(errors)} erreurs en {execution_time:.2f}s"
        )
        
        return {
            'total_requested': len(request.users_input),
            'successful': len(syntheses),
            'failed': len(errors),
            'target_city': target_city,
            'syntheses': syntheses,
            'errors': errors,
            'statistics': {
                'priority_breakdown': priority_counts,
                'execution_time_seconds': execution_time,
                'avg_time_per_user': execution_time / len(syntheses) if syntheses else 0
            },
            'timestamp': datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur batch synthèse: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors du batch: {str(e)}"
        )


# ✅ NOUVEAU ENDPOINT: Export simplifié pour l'équipe
@router.post("/calculate/evangelization-synthesis/export-summary", response_model=dict,
             summary="Export résumé pour l'équipe terrain")
async def export_synthesis_summary(
    request: BatchScoreRequest,
    target_city: str = Query("rouen", description="Ville cible"),
    priority_filter: Optional[str] = Query(None, description="Filtrer par priorité (CRITIQUE, ÉLEVÉE, MOYENNE, FAIBLE)")
):
    """
    Export simplifié des synthèses pour l'équipe terrain.
    
    Format optimisé pour :
    - Import dans Excel/Google Sheets
    - Partage avec l'équipe
    - Actions rapides
    
    Chaque ligne contient :
    - Infos utilisateur (ID, username, compte privé)
    - Priorité et type de profil
    - Scores clés (réceptivité, étudiant, local)
    - Recommandation en une phrase
    - Actions à entreprendre
    
    Args:
        request: Liste d'utilisateurs
        target_city: Ville cible
        priority_filter: Filtrer par niveau de priorité (optionnel)
    
    Returns:
        Liste résumée prête pour export CSV/Excel
    """
    try:
        # Génération du batch complet
        batch_result = await generate_batch_evangelization_synthesis(
            request=request,
            target_city=target_city
        )
        
        syntheses = batch_result.get('syntheses', [])
        
        # Filtrage par priorité si demandé
        if priority_filter:
            priority_filter = priority_filter.upper()
            syntheses = [
                s for s in syntheses
                if s.get('recommendation', {}).get('priority') == priority_filter
            ]
        
        # Construction du résumé simplifié
        summary_rows = []
        
        for synthesis in syntheses:
            recommendation = synthesis.get('recommendation', {})
            
            row = {
                # Identification
                'user_id': synthesis.get('user_id'),
                'username': synthesis.get('username'),
                'account_private': synthesis.get('account_private', False),
                'profile_type': synthesis.get('profile_type'),
                
                # Priorité
                'priority': recommendation.get('priority'),
                'timeline': recommendation.get('timeline'),
                
                # Scores clés
                'receptivity_level': synthesis.get('receptivity', {}).get('level'),
                'receptivity_score': round(synthesis.get('receptivity', {}).get('score', 0), 2),
                'is_student': synthesis.get('student', {}).get('is_student', False),
                'student_score': round(synthesis.get('student', {}).get('score', 0), 2),
                'is_local': synthesis.get('location', {}).get('score', 0) >= 0.7,
                'location_score': round(synthesis.get('location', {}).get('score', 0), 2),
                'influence_level': synthesis.get('influence', {}).get('level'),
                
                # Recommandation
                'approach': recommendation.get('approach'),
                'channels': ', '.join(recommendation.get('channels', [])),
                'recommendation_comment': recommendation.get('comment'),
                'first_action': recommendation.get('specific_actions', [''])[0] if recommendation.get('specific_actions') else '',
                
                # Métadonnées
                'overall_score': round(synthesis.get('overall_score', 0), 2),
                'computed_at': synthesis.get('computed_at')
            }
            
            summary_rows.append(row)
        
        # Tri par priorité (CRITIQUE → FAIBLE)
        priority_order = {'CRITIQUE': 0, 'ÉLEVÉE': 1, 'MOYENNE': 2, 'FAIBLE': 3}
        summary_rows.sort(
            key=lambda x: priority_order.get(x['priority'], 999)
        )
        
        logger.info(f"✅ Export résumé généré: {len(summary_rows)} lignes")
        
        result = {
            'total_rows': len(summary_rows),
            'target_city': target_city,
            'priority_filter': priority_filter,
            'summary': summary_rows,
            'timestamp': datetime.now().isoformat()
        }
        return convert_numpy_types(result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur export résumé: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'export: {str(e)}"
        )



# ✅ NOUVEAU ENDPOINT: Batch synthesis depuis la base de données
@router.post("/calculate/evangelization-synthesis/batch/from-db", response_model=dict,
             summary="Synthèse d'évangélisation en batch depuis la base de données")
async def generate_batch_evangelization_synthesis_from_db(
    request: BatchScoreFromDBRequest,
    target_city: str = Query("rouen", description="Ville cible"),
    background_tasks: BackgroundTasks = None
):
    """
    Génère les synthèses d'évangélisation pour plusieurs utilisateurs récupérés depuis la base de données.
    
    **Avantages:**
    - Pas besoin de fournir manuellement les données utilisateur
    - Pagination intégrée (limit/offset)
    - Filtrage optionnel des utilisateurs
    - Récupération automatique des posts
    - Export facilité pour l'équipe terrain
    
    **Exemple d'utilisation:**
    ```json
    {
        "limit": 500,
        "offset": 0,
        "batch_size": 50,
        "fetch_posts": true,
        "filter_criteria": {
            "min_followers": 1000
        }
    }
    ```
    
    Args:
        request: Configuration du batch avec limit, offset et filtres
        target_city: Ville cible pour toutes les synthèses
        background_tasks: Tâches en arrière-plan (optionnel)
    
    Returns:
        Liste des synthèses avec résumé et statistiques par priorité
    """
    try:
        from src.scoring.core.score_pipeline import scoring_pipeline
        from src.scoring.synthesis.evangelization_synthesis import EvangelizationSynthesizer
        
        start_time = datetime.now()
        
        # ✅ Ajuster automatiquement le batch_size
        effective_batch_size = min(request.batch_size, 50)
        if effective_batch_size != request.batch_size:
            logger.info(
                f"⚠️ batch_size réduit de {request.batch_size} à {effective_batch_size} "
                "pour éviter les timeouts"
            )
        
        logger.info(
            f"📊 Batch synthèse depuis DB: limit={request.limit}, "
            f"ville={target_city}, batch_size={effective_batch_size}"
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
        
        # Initialisation du synthesizer
        synthesizer = EvangelizationSynthesizer(target_city=target_city)
        
        logger.info(f"🔄 Génération de {len(users_list)} synthèses...")
        
        # ✅ CALCUL PAR MINI-BATCHES avec logging progressif
        all_syntheses = []
        all_errors = []
        total_batches = (len(users_list) + effective_batch_size - 1) // effective_batch_size
        
        for batch_idx in range(0, len(users_list), effective_batch_size):
            batch_num = batch_idx // effective_batch_size + 1
            batch_users = users_list[batch_idx:batch_idx + effective_batch_size]
            
            logger.info(
                f"📦 Batch {batch_num}/{total_batches}: "
                f"Traitement de {len(batch_users)} utilisateurs..."
            )
            
            try:
                for user in batch_users:
                    try:
                        # Calcul des scores
                        result = scoring_pipeline.calculate_scores(
                            user=user,
                            posts=posts_by_user.get(user.id, []),
                            use_cache=True
                        )
                        
                        scores = result.get('scores', {})
                        
                        # Extraction des métriques
                        additional_metrics = scoring_pipeline._extract_additional_metrics(
                            user,
                            posts_by_user.get(user.id, []),
                            scores
                        )
                        
                        # Génération de la synthèse
                        synthesis = synthesizer.synthesize(
                            user=user,
                            scores=scores,
                            additional_metrics=additional_metrics
                        )
                        
                        all_syntheses.append(synthesis.to_dict())
                        
                    except Exception as e:
                        logger.error(f"❌ Erreur synthèse pour {user.name}: {str(e)}")
                        all_errors.append({
                            'user_id': user.id,
                            'username': user.name,
                            'error': str(e)
                        })
                
                successful_in_batch = len(batch_users) - len([
                    e for e in all_errors[-len(batch_users):]
                ])
                logger.info(
                    f"✅ Batch {batch_num}/{total_batches} terminé: "
                    f"{successful_in_batch}/{len(batch_users)} succès"
                )
                
            except TimeoutError as e:
                logger.error(
                    f"⏱️ Timeout sur batch {batch_num}/{total_batches}: {str(e)}"
                )
                for user in batch_users:
                    all_errors.append({
                        'user_id': user.id,
                        'username': user.name,
                        'error': f'Timeout batch {batch_num}'
                    })
            
            except Exception as e:
                logger.error(
                    f"❌ Erreur sur batch {batch_num}/{total_batches}: {str(e)}"
                )
                for user in batch_users:
                    all_errors.append({
                        'user_id': user.id,
                        'username': user.name,
                        'error': str(e)
                    })
        
        # Calcul des statistiques finales
        execution_time = (datetime.now() - start_time).total_seconds()
        
        # Statistiques par priorité
        priority_counts = {}
        profile_type_counts = {}
        
        for synthesis in all_syntheses:
            priority = synthesis.get('recommendation', {}).get('priority', 'UNKNOWN')
            priority_counts[priority] = priority_counts.get(priority, 0) + 1
            
            profile_type = synthesis.get('profile_type', 'UNKNOWN')
            profile_type_counts[profile_type] = profile_type_counts.get(profile_type, 0) + 1
        
        logger.info(
            f"🎉 Batch synthèse DB terminé: {len(all_syntheses)} utilisateurs "
            f"({len(all_syntheses)} réussis, {len(all_errors)} échecs) "
            f"en {format_execution_time(execution_time)}"
        )
        
        avg_time_per_user = execution_time / len(users_list) if users_list else 0
        logger.info(
            f"📊 Statistiques: "
            f"Temps moyen/utilisateur: {avg_time_per_user:.2f}s, "
            f"Taux de réussite: {len(all_syntheses)/len(users_list)*100:.1f}%"
        )
        
        return {
            'total_requested': len(users_list),
            'successful': len(all_syntheses),
            'failed': len(all_errors),
            'target_city': target_city,
            'syntheses': all_syntheses,
            'errors': all_errors,
            'statistics': {
                'priority_breakdown': priority_counts,
                'profile_type_breakdown': profile_type_counts,
                'execution_time_seconds': execution_time,
                'avg_time_per_user': avg_time_per_user
            },
            'timestamp': datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur batch synthèse depuis DB: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors du batch synthèse: {str(e)}"
        )


# ✅ NOUVEAU ENDPOINT: Export résumé depuis DB
@router.post("/calculate/evangelization-synthesis/export-summary/from-db", response_model=dict,
             summary="Export résumé pour l'équipe terrain depuis la base de données")
async def export_synthesis_summary_from_db(
    request: BatchScoreFromDBRequest,
    target_city: str = Query("rouen", description="Ville cible"),
    priority_filter: Optional[str] = Query(None, description="Filtrer par priorité (CRITIQUE, ÉLEVÉE, MOYENNE, FAIBLE)"),
    sort_by: str = Query("priority", description="Trier par: priority, receptivity, student, location")
):
    """
    Export simplifié des synthèses pour l'équipe terrain depuis la base de données.
    
    **Avantages:**
    - Pas besoin de fournir manuellement les données
    - Pagination et filtrage intégrés
    - Format optimisé pour Excel/Google Sheets
    - Tri flexible par priorité ou score
    
    Format optimisé pour :
    - Import dans Excel/Google Sheets
    - Partage avec l'équipe
    - Actions rapides sur le terrain
    
    Chaque ligne contient :
    - Infos utilisateur (ID, username, compte privé)
    - Priorité et type de profil
    - Scores clés (réceptivité, étudiant, local)
    - Recommandation en une phrase
    - Actions à entreprendre
    
    Args:
        request: Configuration avec limit, offset et filtres
        target_city: Ville cible
        priority_filter: Filtrer par niveau de priorité (optionnel)
        sort_by: Critère de tri (priority, receptivity, student, location)
    
    Returns:
        Liste résumée prête pour export CSV/Excel
    """
    try:
        # Génération du batch complet depuis la DB
        batch_result = await generate_batch_evangelization_synthesis_from_db(
            request=request,
            target_city=target_city
        )
        
        syntheses = batch_result.get('syntheses', [])
        
        # Filtrage par priorité si demandé
        if priority_filter:
            priority_filter = priority_filter.upper()
            syntheses = [
                s for s in syntheses
                if s.get('recommendation', {}).get('priority') == priority_filter
            ]
            logger.info(f"🔍 Filtrage par priorité {priority_filter}: {len(syntheses)} résultats")
        
        # Construction du résumé simplifié
        summary_rows = []
        
        for synthesis in syntheses:
            recommendation = synthesis.get('recommendation', {})
            
            row = {
                # Identification
                'user_id': synthesis.get('user_id'),
                'username': synthesis.get('username'),
                'account_private': synthesis.get('account_private', False),
                'profile_type': synthesis.get('profile_type'),
                
                # Priorité
                'priority': recommendation.get('priority'),
                'priority_emoji': {
                    'CRITIQUE': '🔴',
                    'ÉLEVÉE': '🟠',
                    'MOYENNE': '🟡',
                    'FAIBLE': '🟢'
                }.get(recommendation.get('priority', ''), '⚪'),
                'timeline': recommendation.get('timeline'),
                
                # Scores clés
                'receptivity_level': synthesis.get('receptivity', {}).get('level'),
                'receptivity_score': round(synthesis.get('receptivity', {}).get('score', 0), 2),
                'is_student': synthesis.get('student', {}).get('is_student', False),
                'student_score': round(synthesis.get('student', {}).get('score', 0), 2),
                'is_local': synthesis.get('location', {}).get('score', 0) >= 0.7,
                'location_score': round(synthesis.get('location', {}).get('score', 0), 2),
                'influence_level': synthesis.get('influence', {}).get('level'),
                'influence_score': round(synthesis.get('influence', {}).get('score', 0), 2),
                
                # Recommandation
                'approach': recommendation.get('approach'),
                'channels': ', '.join(recommendation.get('channels', [])),
                'recommendation_comment': recommendation.get('comment'),
                'first_action': recommendation.get('specific_actions', [''])[0] if recommendation.get('specific_actions') else '',
                'all_actions': ' | '.join(recommendation.get('specific_actions', [])),
                
                # Métadonnées
                'overall_score': round(synthesis.get('overall_score', 0), 2),
                'computed_at': synthesis.get('computed_at')
            }
            
            summary_rows.append(row)
        
        # ✅ Tri flexible
        if sort_by == "priority":
            # Tri par priorité (CRITIQUE → FAIBLE)
            priority_order = {'CRITIQUE': 0, 'ÉLEVÉE': 1, 'MOYENNE': 2, 'FAIBLE': 3}
            summary_rows.sort(
                key=lambda x: priority_order.get(x['priority'], 999)
            )
        elif sort_by == "receptivity":
            # Tri par score de réceptivité décroissant
            summary_rows.sort(key=lambda x: x['receptivity_score'], reverse=True)
        elif sort_by == "student":
            # Tri par score étudiant décroissant
            summary_rows.sort(key=lambda x: x['student_score'], reverse=True)
        elif sort_by == "location":
            # Tri par score de localisation décroissant
            summary_rows.sort(key=lambda x: x['location_score'], reverse=True)
        else:
            # Par défaut: tri par overall_score
            summary_rows.sort(key=lambda x: x['overall_score'], reverse=True)
        
        logger.info(
            f"✅ Export résumé généré: {len(summary_rows)} lignes "
            f"(trié par {sort_by})"
        )
        
        # Statistiques d'export
        priority_breakdown = {}
        for row in summary_rows:
            priority = row['priority']
            priority_breakdown[priority] = priority_breakdown.get(priority, 0) + 1
        
        return {
            'total_rows': len(summary_rows),
            'target_city': target_city,
            'priority_filter': priority_filter,
            'sort_by': sort_by,
            'summary': summary_rows,
            'statistics': {
                'priority_breakdown': priority_breakdown,
                'total_students': sum(1 for r in summary_rows if r['is_student']),
                'total_locals': sum(1 for r in summary_rows if r['is_local']),
                'total_private_accounts': sum(1 for r in summary_rows if r['account_private']),
                'avg_receptivity': round(
                    sum(r['receptivity_score'] for r in summary_rows) / len(summary_rows), 2
                ) if summary_rows else 0,
                'avg_overall_score': round(
                    sum(r['overall_score'] for r in summary_rows) / len(summary_rows), 2
                ) if summary_rows else 0
            },
            'timestamp': datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur export résumé depuis DB: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'export: {str(e)}"
        )


@router.get("/calculate/evangelization-synthesis/export-csv",
            summary="Export CSV des synthèses")
async def export_synthesis_csv(
    target_city: str = Query("rouen", description="Ville cible"),
    priority_filter: Optional[str] = Query(None, description="Filtrer par priorité"),
    limit: int = Query(500, description="Nombre max d'utilisateurs")
):
    """
    **Télécharge un fichier CSV** avec les synthèses d'évangélisation.
    
    Format optimisé pour Excel/Google Sheets avec :
    - Encodage UTF-8 avec BOM (compatible Excel)
    - Toutes les colonnes pertinentes
    - Emojis de priorité
    
    **Usage :**
```
    GET /api/scoring/calculate/evangelization-synthesis/export-csv?target_city=toulouse&priority_filter=CRITIQUE
```
    
    Returns:
        Fichier CSV téléchargeable
    """
    try:
        # Récupérer les données
        request = BatchScoreFromDBRequest(
            limit=limit, 
            fetch_posts=True,
            batch_size=50
        )
        
        result = await export_synthesis_summary_from_db(
            request=request,
            target_city=target_city,
            priority_filter=priority_filter
        )
        
        summary_rows = result['summary']
        
        if not summary_rows:
            raise HTTPException(
                status_code=404,
                detail="Aucune donnée à exporter"
            )
        
        # Générer le nom de fichier
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        priority_suffix = f"_{priority_filter.lower()}" if priority_filter else ""
        filename = f"evangelisation_{target_city}{priority_suffix}_{timestamp}.csv"
        
        logger.info(f"📥 Export CSV: {len(summary_rows)} lignes → {filename}")
        
        return create_csv_response(summary_rows, filename)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur export CSV: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'export CSV: {str(e)}"
        )


@router.get("/calculate/evangelization-synthesis/export-excel",
            summary="Export Excel des synthèses")
async def export_synthesis_excel(
    target_city: str = Query("rouen", description="Ville cible"),
    priority_filter: Optional[str] = Query(None, description="Filtrer par priorité"),
    limit: int = Query(500, description="Nombre max d'utilisateurs")
):
    """
    **Télécharge un fichier Excel** avec les synthèses d'évangélisation.
    
    Avantages par rapport au CSV :
    - Colonnes auto-ajustées
    - Format .xlsx natif
    - Meilleure compatibilité
    
    **Usage :**
```
    GET /api/scoring/calculate/evangelization-synthesis/export-excel?target_city=rouen&priority_filter=ÉLEVÉE
```
    
    Returns:
        Fichier Excel (.xlsx) téléchargeable
    """
    try:
        # Récupérer les données
        request = BatchScoreFromDBRequest(
            limit=limit, 
            fetch_posts=True,
            batch_size=50
        )
        
        result = await export_synthesis_summary_from_db(
            request=request,
            target_city=target_city,
            priority_filter=priority_filter
        )
        
        summary_rows = result['summary']
        
        if not summary_rows:
            raise HTTPException(
                status_code=404,
                detail="Aucune donnée à exporter"
            )
        
        # Générer le nom de fichier
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        priority_suffix = f"_{priority_filter.lower()}" if priority_filter else ""
        filename = f"evangelisation_{target_city}{priority_suffix}_{timestamp}.xlsx"
        
        logger.info(f"📥 Export Excel: {len(summary_rows)} lignes → {filename}")
        
        return create_excel_response(
            summary_rows, 
            filename, 
            sheet_name="Synthèses"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur export Excel: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'export Excel: {str(e)}"
        )


@router.get("/calculate/evangelization-synthesis/export-excel-complet",
            summary="Export Excel multi-feuilles complet")
async def export_synthesis_excel_complet(
    target_city: str = Query("rouen", description="Ville cible"),
    limit: int = Query(500, description="Nombre max d'utilisateurs")
):
    """
    **Télécharge un fichier Excel multi-feuilles** avec séparation par priorité.
    
    **Feuilles créées :**
    - 🔴 CRITIQUE : Contacts urgents (24-48h)
    - 🟠 ÉLEVÉE : Contacts rapides (1 semaine)
    - 🟡 MOYENNE : Contacts planifiés (1 mois)
    - 🟢 FAIBLE : Suivi progressif
    - 📊 Tous : Vue d'ensemble
    
    **Usage :**
```
    GET /api/scoring/calculate/evangelization-synthesis/export-excel-complet?target_city=toulouse
```
    
    Returns:
        Fichier Excel (.xlsx) multi-feuilles téléchargeable
    """
    try:
        # Récupérer toutes les données
        request = BatchScoreFromDBRequest(
            limit=limit, 
            fetch_posts=True,
            batch_size=50
        )
        
        result = await export_synthesis_summary_from_db(
            request=request,
            target_city=target_city,
            priority_filter=None  # Toutes les priorités
        )
        
        summary_rows = result['summary']
        
        if not summary_rows:
            raise HTTPException(
                status_code=404,
                detail="Aucune donnée à exporter"
            )
        
        # Séparer par priorité
        sheets_data = {
            "🔴 CRITIQUE": [r for r in summary_rows if r.get('priority') == 'CRITIQUE'],
            "🟠 ÉLEVÉE": [r for r in summary_rows if r.get('priority') == 'ÉLEVÉE'],
            "🟡 MOYENNE": [r for r in summary_rows if r.get('priority') == 'MOYENNE'],
            "🟢 FAIBLE": [r for r in summary_rows if r.get('priority') == 'FAIBLE'],
            "📊 Tous": summary_rows
        }
        
        # Filtrer les feuilles vides
        sheets_data = {k: v for k, v in sheets_data.items() if v}
        
        # Générer le nom de fichier
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"evangelisation_{target_city}_complet_{timestamp}.xlsx"
        
        logger.info(
            f"📥 Export Excel complet: {len(summary_rows)} lignes, "
            f"{len(sheets_data)} feuilles → {filename}"
        )
        
        return create_multi_sheet_excel(sheets_data, filename)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur export Excel complet: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'export Excel: {str(e)}"
        )