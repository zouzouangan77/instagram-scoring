"""
Router pour les tâches planifiées (scheduled tasks).

Endpoints:
- POST /scheduled-tasks - Créer une nouvelle planification
- GET /scheduled-tasks - Lister toutes les planifications
- GET /scheduled-tasks/{schedule_id} - Détails d'une planification
- PUT /scheduled-tasks/{schedule_id} - Modifier une planification
- DELETE /scheduled-tasks/{schedule_id} - Supprimer une planification
- POST /scheduled-tasks/{schedule_id}/toggle - Activer/désactiver
- GET /scheduled-tasks/history - Historique des exécutions
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from datetime import datetime
import logging
from pathlib import Path
from fastapi.responses import FileResponse

from ..models.scheduler_model import ScheduleConfig, ScheduleCreateRequest, ScheduleUpdateRequest, ExecutionHistory
from ..helper.scheduler_helper import calculate_next_run, save_schedule, load_schedule, load_all_schedules, delete_schedule_data


logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/scheduled-tasks", response_model=ScheduleConfig,
             summary="Créer une nouvelle planification")
async def create_schedule(request: ScheduleCreateRequest):
    """
    Crée une nouvelle tâche planifiée.
    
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
    
    **Exemple - Batch hebdomadaire (Lundi et Vendredi) :**
    ```json
    {
      "name": "Synthèse hebdomadaire",
      "task_type": "batch-from-db",
      "target_city": "toulouse",
      "schedule_type": "weekly",
      "schedule_time": "14:30",
      "schedule_days": [0, 4]
    }
    ```
    
    **Exemple - Batch unique à une date précise :**
    ```json
    {
      "name": "Synthèse ponctuelle",
      "task_type": "batch-synthesis",
      "target_city": "le_havre",
      "user_ids": ["user1", "user2", "user3"],
      "schedule_type": "once",
      "schedule_time": "15:00",
      "schedule_date": "2025-12-20"
    }
    ```
    """
    try:
        # Validation
        if request.task_type not in ['batch-synthesis', 'batch-from-db']:
            raise HTTPException(400, "task_type doit être 'batch-synthesis' ou 'batch-from-db'")
        
        if request.schedule_type not in ['once', 'daily', 'weekly', 'monthly']:
            raise HTTPException(400, "schedule_type invalide")
        
        if request.task_type == 'batch-synthesis' and not request.user_ids:
            raise HTTPException(400, "user_ids requis pour batch-synthesis")
        
        if request.schedule_type == 'once' and not request.schedule_date:
            raise HTTPException(400, "schedule_date requis pour type 'once'")
        
        if request.schedule_type == 'weekly' and not request.schedule_days:
            raise HTTPException(400, "schedule_days requis pour type 'weekly'")
        
        # Créer la config
        config = ScheduleConfig(**request.dict())
        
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
        logger.error(f"❌ Erreur création planification: {e}")
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks", response_model=List[ScheduleConfig],
            summary="Lister toutes les planifications")
async def list_schedules(
    enabled_only: bool = Query(False, description="Uniquement les planifications actives")
):
    """
    Récupère la liste de toutes les planifications.
    
    **Filtres :**
    - `enabled_only=true` : Uniquement les planifications actives
    """
    try:
        schedules = await load_all_schedules()
        
        if enabled_only:
            schedules = [s for s in schedules if s.enabled]
        
        # Trier par prochaine exécution
        schedules.sort(key=lambda s: s.next_run or "9999")
        
        logger.info(f"📋 {len(schedules)} planifications récupérées")
        return schedules
        
    except Exception as e:
        logger.error(f"❌ Erreur liste planifications: {e}")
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
        logger.error(f"❌ Erreur récupération: {e}")
        raise HTTPException(500, str(e))


@router.put("/scheduled-tasks/{schedule_id}", response_model=ScheduleConfig,
            summary="Modifier une planification")
async def update_schedule(schedule_id: str, request: ScheduleUpdateRequest):
    """
    Modifie une planification existante.
    
    **Exemple - Changer l'heure :**
    ```json
    {
      "schedule_time": "10:30"
    }
    ```
    
    **Exemple - Désactiver temporairement :**
    ```json
    {
      "enabled": false
    }
    ```
    """
    try:
        config = await load_schedule(schedule_id)
        
        if not config:
            raise HTTPException(404, "Planification introuvable")
        
        # Appliquer les modifications
        update_data = request.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(config, key, value)
        
        config.updated_at = datetime.now().isoformat()
        
        # Recalculer next_run si les paramètres de planification ont changé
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
        logger.error(f"❌ Erreur modification: {e}")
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
        logger.error(f"❌ Erreur suppression: {e}")
        raise HTTPException(500, str(e))


@router.post("/scheduled-tasks/{schedule_id}/toggle", response_model=ScheduleConfig,
             summary="Activer/désactiver une planification")
async def toggle_schedule(schedule_id: str):
    """
    Bascule l'état d'une planification (actif ↔ inactif).
    
    Pratique pour suspendre temporairement une planification sans la supprimer.
    """
    try:
        config = await load_schedule(schedule_id)
        
        if not config:
            raise HTTPException(404, "Planification introuvable")
        
        config.enabled = not config.enabled
        config.updated_at = datetime.now().isoformat()
        
        success = await save_schedule(config)
        
        if not success:
            raise HTTPException(500, "Erreur lors de la sauvegarde")
        
        status = "activée" if config.enabled else "désactivée"
        logger.info(f"✅ Planification {status}: {config.name}")
        
        return config
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur toggle: {e}")
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks/history", response_model=List[ExecutionHistory],
            summary="Historique des exécutions")
async def get_execution_history(
    schedule_id: Optional[str] = Query(None, description="Filtrer par planification"),
    limit: int = Query(50, description="Nombre max de résultats")
):
    """
    Récupère l'historique des exécutions passées.
    
    **Filtres :**
    - `schedule_id` : Historique d'une planification spécifique
    - `limit` : Nombre max de résultats (défaut: 50)
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        # Récupérer l'historique depuis Redis
        if schedule_id:
            history_keys = [f"history:{schedule_id}:*"]
        else:
            history_keys = cache.keys("history:*")
        
        history = []
        for key in history_keys[:limit]:
            data = cache.get(key)
            if data:
                history.append(ExecutionHistory(**data))
        
        # Trier par date (plus récent en premier)
        history.sort(key=lambda h: h.started_at, reverse=True)
        
        return history[:limit]
        
    except Exception as e:
        logger.error(f"❌ Erreur historique: {e}")
        raise HTTPException(500, str(e))



@router.get("/scheduled-tasks/outputs", 
            summary="Lister les fichiers générés automatiquement")
async def list_scheduled_outputs():
    """
    Liste tous les fichiers Excel générés par les planifications.
    """
    try:
        output_dir = Path("/app/scheduled_outputs")
        
        if not output_dir.exists():
            return []
        
        files = []
        for file_path in sorted(output_dir.glob("*.xlsx"), key=lambda p: p.stat().st_mtime, reverse=True):
            stat = file_path.stat()
            files.append({
                'filename': file_path.name,
                'size': stat.st_size,
                'created': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'download_url': f"/api/instagram_scoring/scheduled-tasks/outputs/{file_path.name}"
            })
        
        logger.info(f"📋 {len(files)} fichiers trouvés")
        return files
        
    except Exception as e:
        logger.error(f"❌ Erreur liste outputs: {e}")
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks/outputs/{filename}",
            summary="Télécharger un fichier généré")
async def download_scheduled_output(filename: str):
    """
    Télécharge un fichier Excel généré automatiquement.
    """
    try:
        output_dir = Path("/app/scheduled_outputs")
        file_path = output_dir / filename
        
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
        logger.error(f"❌ Erreur téléchargement: {e}")
        raise HTTPException(500, str(e))