"""
Router pour les endpoints de calcul de scores - VERSION CELERY UNIQUEMENT.

Endpoints:
- POST /calculate - Calcul async pour un utilisateur
- POST /calculate/batch - Calcul async en batch
- POST /calculate/batch/from-db - Calcul async batch depuis DB
- GET /task/{task_id} - Statut d'une tâche Celery
- GET /task/{task_id}/download - Télécharger résultat Excel
- POST /calculate/receptivity - Analyse détaillée réceptivité (SYNC - rapide)
- POST /calculate/evangelization-synthesis - Synthèse évangélisation (ASYNC)
- POST /calculate/evangelization-synthesis/batch/from-db - Synthèse batch DB (ASYNC)
- GET /calculate/evangelization-synthesis/export-excel - Export Excel (ASYNC)
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from typing import Optional
import logging
from datetime import datetime
from tasks.celery_scoring_manager import celery_scoring_manager

from fastapi.responses import StreamingResponse
from celery.result import AsyncResult
import asyncio
import json

from datetime import datetime

from db_data.database import get_database_config
from src.utils.monitoring import format_execution_time
from src.utils.synthesis import create_excel_response

from ..models.requests_model import (
    BatchScoreFromDBRequest,
    BatchSynthesisRequest,
    ScoreCalculationRequest,
    BatchScoreRequest,
    UserDataInput
)

# Services et DTOs
from db_data.services.user_service import UserService
from db_data.services.post_service import PostService
from db_data.repositories.user_repository import UserRepository
from db_data.repositories.post_repository import PostRepository
from db_data.loader.data_loader import InstagramDataLoader, LoaderConfig, DatabaseConfig
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO
from src.utils.cache_manager import get_cache_manager

logger = logging.getLogger(__name__)
router = APIRouter()


# ============================================================================
# INITIALISATION DES SERVICES
# ============================================================================

def get_services():
    """Factory pour créer les services."""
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
        f"🔌 Connexion DB: {db_config.database}@{db_config.host}:{db_config.port}"
    )
    
    loader_config = LoaderConfig(
        cache_enabled=True,
        cache_ttl_seconds=1800,
        database=db_config
    )
    
    data_loader = InstagramDataLoader(loader_config, get_cache_manager)
    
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
                detail={
                    "error_code": "USER_NOT_FOUND",
                    "message": f"L'utilisateur '{user_input.user_id}' n'existe pas dans la base de données.",
                    "user_id": user_input.user_id,
                    "suggestion": "Vérifiez que le nom d'utilisateur est correct ou ajoutez-le d'abord à la base de données."
                }
            )
        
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


# ============================================================================
# ENDPOINTS CELERY (ASYNC)
# ============================================================================

@router.post("/calculate", response_model=dict,
             summary="Calculer les scores d'un utilisateur (ASYNC)")
async def calculate_scores_async(
    request: ScoreCalculationRequest,
    target_city: Optional[str] = Query(None, description="Ville cible (optionnel)")
    ):
    """
    Lance le calcul de scores en mode **asynchrone via Celery**.
    
    **Retourne immédiatement** un `task_id` pour suivre la progression.
    
    **DEUX OPTIONS D'UTILISATION:**
    
    1. **Lookup en base** (recommandé):
```json
       {
         "user_input": {
           "user_id": "john_doe",
           "fetch_posts": true
         },
         "scorer_names": ["influence", "engagement"]
       }
```
    
    2. **Données complètes**:
```json
       {
         "user_input": {
           "user_data": {...},
           "posts": [...]
         }
       }
```
    
    **Vérifier le résultat :**
```
    GET /api/scoring/task/{task_id}
```
    
    Args:
        request: Requête avec user_input, scorer_names, etc.
    
    Returns:
        task_id et URL de vérification
    """
    try:
        from tasks.scoring import calculate_user_score
        
        # Résolution pour obtenir l'user_id
        user, posts = resolve_user_and_posts(request.user_input)
        
        # Normaliser scorer_names
        scorer_names = request.scorer_names
        if scorer_names is not None and len(scorer_names) == 0:
            scorer_names = None
        
        # Lancer la tâche Celery
        task = calculate_user_score.delay(
            user_id=user.id,
            scorer_names=scorer_names,
            target_city=target_city 
        )
        
        logger.info(f"🚀 Tâche Celery lancée: {task.id} pour {user.id}")
        
        return {
            'task_id': task.id,
            'user_id': user.id,
            'username': user.name,
            'scorer_names': scorer_names,
            'target_city': target_city,
            'status': 'processing',
            'check_url': f'/api/instagram_scoring/scoring/task/{task.id}'
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur lancement async: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calculate/batch", response_model=dict,
             summary="Calculer les scores en batch (ASYNC)")
async def calculate_batch_scores_async(
    request: BatchScoreRequest,
    target_city: Optional[str] = Query(None, description="Ville cible (optionnel)")
    ):
    """
    Lance le calcul de scores pour **plusieurs utilisateurs** en mode asynchrone.
    
    **Optimisé pour le traitement de grandes quantités** avec Celery.
    
    **Exemple :**
```json
    {
      "users_input": [
        {"user_id": "user1", "fetch_posts": true},
        {"user_id": "user2", "fetch_posts": true}
      ],
      "scorer_names": ["influence", "engagement"]
    }
```
    
    Args:
        request: Liste d'utilisateurs (IDs ou données complètes)
    
    Returns:
        task_id et configuration du batch
    """
    try:
        from tasks.batch import calculate_batch_scores
        
        # Résolution des user_ids
        user_ids = []
        failed_users = []  # ✅ NOUVEAU : Collecter les échecs

        for user_input in request.users_input:
            user_id_attempt = user_input.user_id or user_input.user_data.get('id', 'unknown')
            
            try:
                user, posts = resolve_user_and_posts(user_input)
                user_ids.append(user.id)
            except HTTPException as e:
                # ✅ NOUVEAU : Collecter les détails de l'erreur
                error_detail = e.detail
                if isinstance(error_detail, dict):
                    failed_users.append({
                        'user_id': user_id_attempt,
                        'error': error_detail.get('message', str(error_detail)),
                        'error_code': error_detail.get('error_code', 'UNKNOWN_ERROR')
                    })
                else:
                    failed_users.append({
                        'user_id': user_id_attempt,
                        'error': str(error_detail),
                        'error_code': 'UNKNOWN_ERROR'
                    })
                logger.warning(f"⚠️ Utilisateur ignoré: {user_id_attempt} - {e.detail}")
                continue

        # ✅ NOUVEAU : Message détaillé avec liste des échecs
        if not user_ids:
            raise HTTPException(
                status_code=400,
                detail={
                    "error_code": "NO_VALID_USERS",
                    "message": "Aucun utilisateur valide dans le batch",
                    "failed_users": failed_users,
                    "total_attempted": len(request.users_input),
                    "total_failed": len(failed_users)
                }
            )
        
        # Normaliser scorer_names
        scorer_names = request.scorer_names
        if scorer_names is not None and len(scorer_names) == 0:
            scorer_names = None
        
        # Lancer la tâche Celery
        task = calculate_batch_scores.delay(
            user_ids=user_ids,
            scorer_names=scorer_names,
            target_city=target_city 
        )
        
        logger.info(
            f"🚀 Batch Celery lancé: {task.id} "
            f"({len(user_ids)} utilisateurs)"
        )
        
        return {
            'task_id': task.id,
            'batch_config': {
                'total_users': len(user_ids),
                'user_ids': user_ids,
                'scorer_names': scorer_names,
                'target_city': target_city,
                'failed_users': failed_users  
            },
            'status': 'processing',
            'check_url': f'/api/instagram_scoring/scoring/task/{task.id}'
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur lancement batch async: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calculate/batch/from-db", response_model=dict,
             summary="Calculer les scores en batch depuis la DB (ASYNC)")
async def calculate_batch_scores_from_db_async(
    request: BatchScoreFromDBRequest,
    target_city: Optional[str] = Query(None, description="Ville cible (optionnel)")
    ):
    """
    Lance le calcul de scores pour plusieurs utilisateurs **récupérés depuis la DB**.
    
    **Avantages :**
    - Pas besoin de fournir manuellement les user_ids
    - Pagination intégrée (limit/offset)
    - Traitement asynchrone avec Celery
    
    **Exemple :**
```json
    {
      "limit": 500,
      "offset": 0,
      "batch_size": 100,
      "scorer_names": ["influence", "engagement"]
    }
```
    
    Args:
        request: Configuration du batch (limit, batch_size, scorer_names)
    
    Returns:
        task_id et configuration du batch
    """
    try:
        from tasks.batch import process_batch_from_db
        
        # Normaliser scorer_names
        scorer_names = request.scorer_names
        if scorer_names is not None and len(scorer_names) == 0:
            scorer_names = None
        
        # Lancer la tâche Celery batch
        task = process_batch_from_db.delay(
            limit=request.limit,
            offset=request.offset,
            scorer_names=scorer_names,
            batch_size=request.batch_size,
            target_city=target_city
        )
        
        logger.info(
            f"🚀 Batch DB Celery lancé: {task.id} "
            f"(limit={request.limit}, batch_size={request.batch_size})"
        )
        
        return {
            'task_id': task.id,
            'batch_config': {
                'limit': request.limit,
                'offset': request.offset,
                'batch_size': request.batch_size,
                'scorer_names': scorer_names,
                'target_city': target_city
            },
            'status': 'processing',
            'check_url': f'/api/instagram_scoring/scoring/task/{task.id}'
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur lancement batch DB: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/task/{task_id}", response_model=dict,
            summary="Récupérer le statut d'une tâche Celery")
def get_task_status(task_id: str):
    """
    Récupère le **statut et le résultat** d'une tâche Celery.
    
    **États possibles :**
    - `PENDING` : En attente
    - `STARTED` : En cours d'exécution
    - `SUCCESS` : Terminé avec succès
    - `FAILURE` : Échec
    
    **Usage :**
```
    GET /api/scoring/task/{task_id}
```
    
    Args:
        task_id: ID de la tâche Celery
    
    Returns:
        Statut et résultat (si disponible)
    """
    from celery.result import AsyncResult
    
    result = AsyncResult(task_id, app=celery_scoring_manager)
    
    response = {
        "task_id": task_id,
        "status": result.status,
        "ready": result.ready()
    }
    
    if result.ready():
        if result.successful():
            task_result = result.result
            
            # Si c'est un batch, il contient un chord_id
            if isinstance(task_result, dict) and 'chord_id' in task_result:
                chord_id = task_result['chord_id']
                chord_result = AsyncResult(chord_id, app=celery_scoring_manager)
                
                response['batch_info'] = task_result
                response['chord_status'] = chord_result.status
                response['chord_ready'] = chord_result.ready()
                
                if chord_result.ready() and chord_result.successful():
                    response['result'] = chord_result.result
                else:
                    response['result'] = None
            else:
                response['result'] = task_result
                
        elif result.failed():
            response['error'] = str(result.result)
    
    return response


@router.get("/task/{task_id}/stream",
            summary="Stream du statut d'une tâche en temps réel")
async def stream_task_status(
    task_id: str,
    token: Optional[str] = Query(None, description="Token d'authentification")):
    """
    **Stream SSE (Server-Sent Events)** pour suivre une tâche en temps réel.
    
    Au lieu de faire du polling toutes les 3 secondes, le serveur envoie
    automatiquement les mises à jour au client.
    
    **Réduction d'appels : ~95%** (2-3 appels vs 40+ avec polling)
    
    Usage côté client :
```typescript
    const eventSource = new EventSource('/api/scoring/task/xxx/stream');
    eventSource.onmessage = (event) => {
      const status = JSON.parse(event.data);
      // Traiter le status
    };
```
    
    Args:
        task_id: ID de la tâche Celery
    
    Returns:
        Stream SSE avec mises à jour en temps réel
    """
    if token:
        try:
            from api.service.auth_service import get_auth_service
            
            auth_service = get_auth_service()
            payload = auth_service.verify_token(token, expected_type="access")
            
            if not payload:
                logger.warning(f"❌ Token invalide pour stream {task_id}")
                return StreamingResponse(
                    iter([f"data: {json.dumps({'error': 'Token invalide', 'status': 'ERROR'})}\n\n"]),
                    media_type="text/event-stream"
                )
            
            logger.info(f"✅ Stream authentifié pour {payload.get('email')}")
            
        except Exception as e:
            logger.error(f"❌ Erreur validation token: {str(e)}")
            return StreamingResponse(
                iter([f"data: {json.dumps({'error': 'Authentification échouée', 'status': 'ERROR'})}\n\n"]),
                media_type="text/event-stream"
            )
    async def event_generator():
        """Générateur d'événements SSE."""
        try:
            last_status = None
            poll_count = 0
            max_polls = 100  # Sécurité : arrêter après 100 vérifications (5 minutes)
            
            while poll_count < max_polls:
                poll_count += 1
                
                # Récupérer le statut de la tâche
                result = AsyncResult(task_id, app=celery_scoring_manager)
                
                current_response = {
                    "task_id": task_id,
                    "status": result.status,
                    "ready": result.ready(),
                    "poll_count": poll_count
                }
                
                # Gérer les résultats
                if result.ready():
                    if result.successful():
                        task_result = result.result
                        
                        # Si batch avec chord
                        if isinstance(task_result, dict) and 'chord_id' in task_result:
                            chord_id = task_result['chord_id']
                            chord_result = AsyncResult(chord_id, app=celery_scoring_manager)
                            
                            current_response['batch_info'] = task_result
                            current_response['chord_status'] = chord_result.status
                            current_response['chord_ready'] = chord_result.ready()
                            
                            if chord_result.ready() and chord_result.successful():
                                current_response['result'] = chord_result.result
                                current_response['status'] = 'SUCCESS'
                            elif chord_result.failed():
                                current_response['error'] = str(chord_result.result)
                                current_response['status'] = 'FAILURE'
                        else:
                            current_response['result'] = task_result
                            
                    elif result.failed():
                        current_response['error'] = str(result.result)
                
                # ✅ Envoyer SEULEMENT si le statut a changé (évite spam)
                if current_response != last_status:
                    yield f"data: {json.dumps(current_response)}\n\n"
                    last_status = current_response
                    
                    # ✅ Si terminé (SUCCESS ou FAILURE), arrêter le stream
                    if current_response['status'] in ['SUCCESS', 'FAILURE']:
                        logger.info(f"✅ Stream terminé pour {task_id}: {current_response['status']}")
                        break
                
                # ⏱️ Attendre 3 secondes avant la prochaine vérification
                await asyncio.sleep(3)
            
            # Timeout
            if poll_count >= max_polls:
                yield f"data: {json.dumps({'error': 'Timeout', 'status': 'TIMEOUT'})}\n\n"
                
        except Exception as e:
            logger.error(f"❌ Erreur stream {task_id}: {str(e)}")
            yield f"data: {json.dumps({'error': str(e), 'status': 'ERROR'})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Important pour Nginx
        }
    )
# ============================================================================
# ENDPOINTS SPÉCIALISÉS - VERSION CELERY
# ============================================================================

@router.post("/calculate/evangelization-synthesis", response_model=dict,
             summary="Synthèse d'évangélisation (ASYNC)")
async def generate_evangelization_synthesis_async(
    user_input: UserDataInput,
    target_city: str = Query(..., description="Ville cible")
):
    """
    Lance la génération de synthèse d'évangélisation en mode **asynchrone**.
    
    **Exemple :**
```json
    {
      "user_id": "john_doe",
      "fetch_posts": true
    }
```
    
    Args:
        user_input: ID utilisateur
        target_city: Ville cible
    
    Returns:
        task_id pour suivre la progression
    """
    try:
        from tasks.synthesis import generate_evangelization_synthesis
        
        # Résolution user_id
        user, posts = resolve_user_and_posts(user_input)
        
        # Lancer tâche Celery
        task = generate_evangelization_synthesis.delay(
            user_id=user.id,
            target_city=target_city
        )
        
        logger.info(f"🚀 Synthèse Celery lancée: {task.id} pour {user.id}")
        
        return {
            'task_id': task.id,
            'user_id': user.id,
            'username': user.name,
            'target_city': target_city,
            'status': 'processing',
            'check_url': f'/api/instagram_scoring/scoring/task/{task.id}'
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur lancement synthèse: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calculate/evangelization-synthesis/batch", response_model=dict,
             summary="Batch synthèse avec user_ids fournis (ASYNC)")
async def generate_batch_synthesis_async(request: BatchSynthesisRequest):
    """
    Lance la génération de synthèses pour **plusieurs utilisateurs** en mode asynchrone.
    
    **Différence avec /batch/from-db :**
    - `/batch` : Vous fournissez la liste d'user_ids manuellement
    - `/batch/from-db` : Récupère automatiquement les users depuis la DB
    
    **Exemple :**
```json
    {
      "users_input": [
        {"user_id": "john_doe", "fetch_posts": true},
        {"user_id": "jane_smith", "fetch_posts": true},
        {"user_id": "bob_martin", "fetch_posts": true}
      ],
      "target_city": "rouen"
    }
```
    
    **Workflow :**
    1. POST `/batch` → Récupérer `task_id`
    2. GET `/task/{task_id}` → Vérifier `chord_id` dans la réponse
    3. GET `/task/{chord_id}` → Récupérer les synthèses complètes
    
    Args:
        request: Liste d'utilisateurs + ville cible
    
    Returns:
        task_id pour suivre la progression
    """
    try:
        from tasks.synthesis import generate_batch_synthesis
        
        # Résolution des user_ids
        user_ids = []
        failed_users = []  # ✅ NOUVEAU : Collecter les échecs

        for user_input in request.users_input:
            user_id_attempt = user_input.user_id or user_input.user_data.get('id', 'unknown')
            
            try:
                user, posts = resolve_user_and_posts(user_input)
                user_ids.append(user.id)
            except HTTPException as e:
                # ✅ NOUVEAU : Collecter les détails de l'erreur
                error_detail = e.detail
                if isinstance(error_detail, dict):
                    failed_users.append({
                        'user_id': user_id_attempt,
                        'error': error_detail.get('message', str(error_detail)),
                        'error_code': error_detail.get('error_code', 'UNKNOWN_ERROR')
                    })
                else:
                    failed_users.append({
                        'user_id': user_id_attempt,
                        'error': str(error_detail),
                        'error_code': 'UNKNOWN_ERROR'
                    })
                logger.warning(f"⚠️ Utilisateur ignoré: {user_id_attempt} - {e.detail}")
                continue

        # ✅ NOUVEAU : Message détaillé avec liste des échecs
        if not user_ids:
            raise HTTPException(
                status_code=400,
                detail={
                    "error_code": "NO_VALID_USERS",
                    "message": "Aucun utilisateur valide dans le batch",
                    "failed_users": failed_users,
                    "total_attempted": len(request.users_input),
                    "total_failed": len(failed_users)
                }
            )
        
        # Lancer tâche Celery
        task = generate_batch_synthesis.delay(
            user_ids=user_ids,
            target_city=request.target_city
        )
        
        logger.info(
            f"🚀 Batch synthèse Celery: {task.id} "
            f"({len(user_ids)} utilisateurs)"
        )
        
        return {
            'task_id': task.id,
            'batch_config': {
                'total_users': len(user_ids),
                'user_ids': user_ids,
                'target_city': request.target_city
            },
            'status': 'processing',
            'check_url': f'/api/instagram_scoring/scoring/task/{task.id}',
            'message': 'La tâche retournera un chord_id. Utilisez-le pour récupérer tous les résultats.'
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur lancement batch synthèse: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calculate/evangelization-synthesis/batch/from-db", response_model=dict,
             summary="Batch synthèse depuis DB (ASYNC)")
async def generate_batch_synthesis_from_db_async(
    request: BatchScoreFromDBRequest,
    target_city: str = Query(..., description="Ville cible")
):
    """
    Lance le batch de synthèses depuis la DB en mode **asynchrone**.
    
    **Exemple :**
```json
    {
      "limit": 500,
      "offset": 0,
      "batch_size": 50
    }
```
    
    Args:
        request: Configuration batch
        target_city: Ville cible
    
    Returns:
        task_id pour suivre la progression
    """
    try:
        from tasks.synthesis import generate_batch_synthesis_from_db
        
        # Lancer tâche Celery
        task = generate_batch_synthesis_from_db.delay(
            limit=request.limit,
            offset=request.offset,
            target_city=target_city,
            batch_size=request.batch_size
        )
        
        logger.info(
            f"🚀 Batch synthèse DB Celery lancé: {task.id} "
            f"(limit={request.limit})"
        )
        
        return {
            'task_id': task.id,
            'batch_config': {
                'limit': request.limit,
                'offset': request.offset,
                'batch_size': request.batch_size,
                'target_city': target_city
            },
            'status': 'processing',
            'check_url': f'/api/instagram_scoring/scoring/task/{task.id}'
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur lancement batch synthèse: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/calculate/evangelization-synthesis/export-excel",
            summary="Export Excel (ASYNC)")
async def export_synthesis_excel_async(
    target_city: str = Query(..., description="Ville cible"),
    priority_filter: Optional[str] = Query(None, description="Filtrer par priorité"),
    sort_by: str = Query("priority", description="Tri"),
    limit: int = Query(500, description="Limite")
):
    """
    **Lance l'export Excel** en mode asynchrone.
    
    **Usage :**
    1. Appeler cet endpoint → Récupérer `task_id`
    2. Vérifier statut via `/task/{task_id}`
    3. Quand `status=SUCCESS`, télécharger le fichier
    
    Returns:
        task_id pour suivre la génération de l'Excel
    """
    try:
        from tasks.synthesis import generate_batch_synthesis_from_db
        
        # Lancer génération des données
        task = generate_batch_synthesis_from_db.delay(
            limit=limit,
            offset=0,
            target_city=target_city,
            batch_size=50
        )
        
        logger.info(f"🚀 Export Excel lancé: {task.id}")
        
        return {
            'task_id': task.id,
            'export_config': {
                'target_city': target_city,
                'priority_filter': priority_filter,
                'sort_by': sort_by,
                'limit': limit
            },
            'status': 'processing',
            'message': 'Une fois terminé, utilisez /task/{task_id}/download pour télécharger',
            'check_url': f'/api/instagram_scoring/scoring/task/{task.id}'
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur export Excel: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))



@router.get("/task/{task_id}/download",
            summary="Télécharger le résultat Excel d'une tâche")
async def download_task_excel(
    task_id: str,
    priority_filter: Optional[str] = Query(None),
    sort_by: str = Query("receptivity", description="Tri: receptivity, status_etudiant ou none")
):
    """
    Télécharge le fichier Excel généré par une tâche.
    
    **Workflow :**
    1. POST `/export-excel` → Récupérer `task_id`
    2. GET `/task/{task_id}` → Vérifier que `status=SUCCESS`
    3. GET `/task/{task_id}/download` → Télécharger le fichier
    
    Args:
        task_id: ID de la tâche Celery
        priority_filter: Filtrer résultats (optionnel)
        sort_by: Tri des données (receptivity par défaut, status_etudiant, ou none)
    
    Returns:
        Fichier Excel téléchargeable
    """
    from celery.result import AsyncResult
    
    result = AsyncResult(task_id, app=celery_scoring_manager)
    
    if not result.ready():
        raise HTTPException(
            status_code=400,
            detail=f"Tâche non terminée (status: {result.status})"
        )
    
    if not result.successful():
        raise HTTPException(
            status_code=500,
            detail=f"Tâche échouée: {str(result.result)}"
        )
    
    try:
        # Récupérer les résultats
        task_result = result.result
        
        # Si c'est un chord, récupérer le vrai résultat
        if isinstance(task_result, dict) and 'chord_id' in task_result:
            chord_id = task_result['chord_id']
            chord_result = AsyncResult(chord_id, app=celery_scoring_manager)
            
            if not chord_result.ready() or not chord_result.successful():
                raise HTTPException(
                    status_code=400,
                    detail="Résultats batch non disponibles"
                )
            
            task_result = chord_result.result
        
        syntheses = task_result.get('syntheses', [])
        
        if not syntheses:
            raise HTTPException(
                status_code=404,
                detail="Aucune donnée disponible"
            )
        
        # Filtrage
        if priority_filter:
            priority_filter = priority_filter.upper()
            syntheses = [
                s for s in syntheses
                if s.get('recommendation', {}).get('priority') == priority_filter
            ]
        
        # Construction rows Excel
        summary_rows = []
        for synthesis in syntheses:
            recommendation = synthesis.get('recommendation', {})
            location_info = synthesis.get('location', {})
            receptivity_info = synthesis.get('receptivity', {})
            student_info = synthesis.get('student', {})
            
            # Extraire target_city depuis les données de synthèse
            target_city = location_info.get('target_city')
            
            computed_at_str = synthesis.get('computed_at')
            if computed_at_str:
                date_analyse = datetime.fromisoformat(computed_at_str)
            else:
                date_analyse = None

            row = {
                'user_id': synthesis.get('user_id'),
                'username': synthesis.get('username'),
                'account_private': synthesis.get('account_private', False),
                'profile_type': synthesis.get('influence', {}).get('level'),
                'account_activity': synthesis.get('activity', {}).get('comment'),
                'receptivity_level': receptivity_info.get('level'),
                'receptivity_score': round(receptivity_info.get('score', 0), 2),
                'status_etudiant': student_info.get('level'),
                'student_score': round(student_info.get('score', 0), 2), 
                f'position_{target_city}': location_info.get('level'),
                'channels': ', '.join(recommendation.get('channels', [])),
                'date_analyse': date_analyse  # datetime object
            }
            summary_rows.append(row)
        
        # Tri
        if sort_by == "receptivity":
            # Tri par score de réceptivité décroissant
            summary_rows.sort(key=lambda x: x.get('receptivity_score', 0), reverse=False)
        
        elif sort_by == "status_etudiant":
            # Tri par score étudiant décroissant
            summary_rows.sort(key=lambda x: x.get('student_score', 0), reverse=False)
        
        # Si sort_by est autre chose, aucun tri n'est appliqué
        
        # Nom fichier
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"evangelisation_{timestamp}.xlsx"
        
        logger.info(f"📥 Téléchargement: {filename} (tri: {sort_by})")
        
        return create_excel_response(summary_rows, filename, "Synthèses")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur téléchargement: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))