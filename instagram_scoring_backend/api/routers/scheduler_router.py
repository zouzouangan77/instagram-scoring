"""
Router pour les tâches planifiées (scheduled tasks).
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from datetime import datetime, timezone  # ✅ AJOUT timezone
import logging
from pathlib import Path
from fastapi.responses import FileResponse
import uuid  # ✅ AJOUT

from api.models.scheduler_model import (
    ScheduleConfig, 
    ScheduleCreateRequest, 
    ScheduleUpdateRequest, 
    ExecutionHistory
)
from api.helper.scheduler_helper import ( 
    calculate_next_run, 
    save_schedule, 
    load_schedule, 
    load_all_schedules, 
    delete_schedule_data
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/scheduled-tasks", response_model=ScheduleConfig,
             summary="Créer une nouvelle planification")
async def create_schedule(request: ScheduleCreateRequest):
    """
    Crée une nouvelle tâche planifiée.
    
    **Types de tâches supportés :**
    - `batch-synthesis` : Batch avec liste d'IDs fournie
    - `batch-from-db` : Batch standard depuis la DB
    - `massive-batch` : Traitement massif par vagues (millions d'users)
    
    **Exemple - Batch quotidien à 9h :**
```json
    {
      "name": "Synthèse quotidienne Rouen",
      "description": "Génération automatique tous les jours",
      "task_type": "batch-from-db",
      "target_city": "rouen",
      "limit": 500,
      "batch_size": 50,
      "schedule_type": "daily",
      "schedule_time": "09:00"
    }
```
    
    **Exemple - Traitement massif hebdomadaire :**
```json
    {
      "name": "Analyse massive hebdomadaire",
      "task_type": "massive-batch",
      "target_city": "paris",
      "max_users": null,
      "wave_size": 1000,
      "schedule_type": "weekly",
      "schedule_time": "02:00",
      "schedule_days": [0]
    }
```
    """
    try:
        # ✅ VALIDATION ÉTENDUE
        valid_task_types = ['batch-synthesis', 'batch-from-db', 'massive-batch']
        if request.task_type not in valid_task_types:
            raise HTTPException(400, f"task_type doit être parmi: {valid_task_types}")
        
        if request.schedule_type not in ['once', 'daily', 'weekly', 'monthly']:
            raise HTTPException(400, "schedule_type invalide")
        
        if request.task_type == 'batch-synthesis' and not request.user_ids:
            raise HTTPException(400, "user_ids requis pour batch-synthesis")
        
        if request.schedule_type == 'once' and not request.schedule_date:
            raise HTTPException(400, "schedule_date requis pour type 'once'")
        
        if request.schedule_type == 'weekly' and not request.schedule_days:
            raise HTTPException(400, "schedule_days requis pour type 'weekly'")
        
        # ✅ CRÉATION AVEC TOUS LES CHAMPS
        config = ScheduleConfig(
            schedule_id=str(uuid.uuid4()),  # ✅ Générer ID
            name=request.name,
            description=request.description,
            task_type=request.task_type,
            target_city=request.target_city,
            limit=request.limit,
            offset=request.offset,
            batch_size=request.batch_size,
            max_users=request.max_users,
            wave_size=request.wave_size,
            user_ids=request.user_ids,
            schedule_type=request.schedule_type,
            schedule_time=request.schedule_time,
            schedule_days=request.schedule_days,
            schedule_date=request.schedule_date,
            enabled=True,
            created_at=datetime.now(timezone.utc).isoformat(),  # ✅ UTC
            updated_at=datetime.now(timezone.utc).isoformat(),
            last_run=None,
            next_run=None
        )
        
        # Calculer next_run
        config.next_run = calculate_next_run(config)
        
        if not config.next_run:
            raise HTTPException(400, "Impossible de calculer la prochaine exécution")
        
        # Sauvegarder
        success = await save_schedule(config)
        
        if not success:
            raise HTTPException(500, "Erreur lors de la sauvegarde")
        
        logger.info(f"✅ Planification créée: {config.name} (next: {config.next_run})")
        return config
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur création planification: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks", response_model=List[ScheduleConfig],
            summary="Lister toutes les planifications")
async def list_schedules(
    enabled_only: bool = Query(False, description="Uniquement les planifications actives")
):
    """Récupère la liste de toutes les planifications."""
    try:
        schedules = await load_all_schedules()
        
        if enabled_only:
            schedules = [s for s in schedules if s.enabled]
        
        # Trier par prochaine exécution
        schedules.sort(key=lambda s: s.next_run or "9999")
        
        logger.info(f"📋 {len(schedules)} planifications récupérées")
        return schedules
        
    except Exception as e:
        logger.error(f"❌ Erreur liste planifications: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks/{schedule_id}", response_model=ScheduleConfig,
            summary="Détails d'une planification")
async def get_schedule(schedule_id: str):
    """Récupère les détails d'une planification spécifique."""
    try:
        config = await load_schedule(schedule_id)
        
        if not config:
            raise HTTPException(404, "Planification introuvable")
        
        return config
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur récupération: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.put("/scheduled-tasks/{schedule_id}", response_model=ScheduleConfig,
            summary="Modifier une planification")
async def update_schedule(schedule_id: str, request: ScheduleUpdateRequest):
    """Modifie une planification existante."""
    try:
        config = await load_schedule(schedule_id)
        
        if not config:
            raise HTTPException(404, "Planification introuvable")
        
        # Appliquer les modifications
        update_data = request.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(config, key, value)
        
        config.updated_at = datetime.now(timezone.utc).isoformat()  # ✅ UTC
        
        # Recalculer next_run si nécessaire
        if any(k in update_data for k in ['schedule_type', 'schedule_time', 'schedule_days', 'schedule_date']):
            config.next_run = calculate_next_run(config)
        
        # Sauvegarder
        success = await save_schedule(config)
        
        if not success:
            raise HTTPException(500, "Erreur lors de la sauvegarde")
        
        logger.info(f"✅ Planification modifiée: {config.name}")
        return config
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur modification: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.delete("/scheduled-tasks/{schedule_id}",
               summary="Supprimer une planification")
async def delete_schedule(schedule_id: str):
    """Supprime définitivement une planification."""
    try:
        config = await load_schedule(schedule_id)
        
        if not config:
            raise HTTPException(404, "Planification introuvable")
        
        success = await delete_schedule_data(schedule_id)
        
        if not success:
            raise HTTPException(500, "Erreur lors de la suppression")
        
        logger.info(f"✅ Planification supprimée: {config.name}")
        return {"message": "Planification supprimée avec succès", "schedule_id": schedule_id}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur suppression: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.post("/scheduled-tasks/{schedule_id}/toggle", response_model=ScheduleConfig,
             summary="Activer/désactiver une planification")
async def toggle_schedule(schedule_id: str):
    """Bascule l'état d'une planification (actif ↔ inactif)."""
    try:
        config = await load_schedule(schedule_id)
        
        if not config:
            raise HTTPException(404, "Planification introuvable")
        
        config.enabled = not config.enabled
        config.updated_at = datetime.now(timezone.utc).isoformat()  # ✅ UTC
        
        success = await save_schedule(config)
        
        if not success:
            raise HTTPException(500, "Erreur lors de la sauvegarde")
        
        status = "activée" if config.enabled else "désactivée"
        logger.info(f"✅ Planification {status}: {config.name}")
        
        return config
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur toggle: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks/{schedule_id}/history", response_model=List[ExecutionHistory],
            summary="Historique d'une planification")
async def get_schedule_history(
    schedule_id: str,
    limit: int = Query(10, ge=1, le=100, description="Nombre max de résultats")
):
    """Récupère l'historique des exécutions d'une planification."""
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        # Pattern pour trouver les historiques
        pattern = f"scoring_cache:history:{schedule_id}:*"
        
        # Scanner Redis
        history_keys = []
        cursor = 0
        while True:
            cursor, keys = cache.redis_client.scan(cursor, match=pattern, count=100)
            history_keys.extend(keys)
            if cursor == 0:
                break
        
        # Charger les entrées
        history_entries = []
        for key in history_keys:
            key_str = key.decode('utf-8') if isinstance(key, bytes) else key
            entry = cache.get(key_str)
            if entry:
                history_entries.append(ExecutionHistory(**entry))
        
        # Trier par date (plus récent d'abord)
        history_entries.sort(key=lambda x: x.started_at, reverse=True)
        
        # Limiter
        history_entries = history_entries[:limit]
        
        logger.info(f"📜 {len(history_entries)} entrées d'historique récupérées")
        return history_entries
        
    except Exception as e:
        logger.error(f"❌ Erreur historique: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks/outputs", 
            summary="Lister les fichiers générés")
async def list_scheduled_outputs():
    """Liste tous les fichiers Excel générés par les planifications."""
    try:
        output_dir = Path("/app/scheduled_outputs")
        
        if not output_dir.exists():
            return []
        
        files = []
        for file_path in sorted(
            output_dir.glob("*.xlsx"), 
            key=lambda p: p.stat().st_mtime, 
            reverse=True
        ):
            stat = file_path.stat()
            files.append({
                'filename': file_path.name,
                'size_mb': round(stat.st_size / 1024 / 1024, 2),
                'created': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'download_url': f"/api/instagram_scoring/scheduled-tasks/outputs/{file_path.name}"
            })
        
        logger.info(f"📋 {len(files)} fichiers trouvés")
        return files
        
    except Exception as e:
        logger.error(f"❌ Erreur liste outputs: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks/outputs/{filename}",
            summary="Télécharger un fichier généré")
async def download_scheduled_output(filename: str):
    """Télécharge un fichier Excel généré automatiquement."""
    try:
        output_dir = Path("/app/scheduled_outputs")
        file_path = output_dir / filename
        
        # Sécurité : vérifier que le fichier est dans le bon dossier
        if not file_path.resolve().is_relative_to(output_dir.resolve()):
            raise HTTPException(403, "Accès interdit")
        
        if not file_path.exists():
            raise HTTPException(404, "Fichier introuvable")
        
        if not file_path.is_file() or file_path.suffix != '.xlsx':
            raise HTTPException(400, "Fichier invalide")
        
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur téléchargement: {e}", exc_info=True)
        raise HTTPException(500, str(e))