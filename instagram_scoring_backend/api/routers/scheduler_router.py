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


@router.get("/scheduled-tasks/{schedule_id}/history", 
            response_model=List[ExecutionHistory],
            summary="Historique d'une planification")
async def get_schedule_history(
    schedule_id: str,
    limit: int = Query(10, ge=1, le=100, description="Nombre max de résultats")
):
    """
    Récupère l'historique des exécutions d'une planification.
    
    ⚠️ IMPORTANT : L'historique est stocké dans Redis avec le pattern :
       scoring_cache:history:{schedule_id}:{execution_id}
    
    Si aucune entrée n'est trouvée, vérifiez que la tâche Celery 
    sauvegarde bien l'historique après chaque exécution.
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        logger.info(f"🔍 Recherche historique pour schedule_id={schedule_id}")
        
        # Pattern pour trouver les historiques
        pattern = f"scoring_cache:history:{schedule_id}:*"
        
        # Scanner Redis avec logs détaillés
        history_keys = []
        cursor = 0
        scan_count = 0
        
        while True:
            cursor, keys = cache.redis_client.scan(cursor, match=pattern, count=100)
            history_keys.extend(keys)
            scan_count += 1
            
            logger.debug(f"📊 Scan #{scan_count}: {len(keys)} clés trouvées (cursor={cursor})")
            
            if cursor == 0:
                break
        
        logger.info(f"✅ Scan Redis terminé : {len(history_keys)} clés trouvées")
        
        # Si aucune clé trouvée, essayer un pattern alternatif
        if len(history_keys) == 0:
            logger.warning(f"⚠️ Aucune clé trouvée avec pattern : {pattern}")
            
            # Essayer de lister quelques clés pour déboguer
            all_keys_sample = cache.redis_client.keys("scoring_cache:history:*")[:10]
            if all_keys_sample:
                logger.info(f"📋 Exemples de clés existantes : {[k.decode() for k in all_keys_sample[:5]]}")
            else:
                logger.warning("❌ Aucune clé d'historique trouvée dans Redis")
        
        # Charger les entrées
        history_entries = []
        failed_count = 0
        
        for key in history_keys:
            try:
                key_str = key.decode('utf-8') if isinstance(key, bytes) else key
                entry_data = cache.get(key_str)
                
                if entry_data:
                    # Créer l'objet ExecutionHistory
                    entry = ExecutionHistory(**entry_data)
                    history_entries.append(entry)
                    logger.debug(f"✅ Entrée chargée : {entry.execution_id} ({entry.status})")
                else:
                    logger.warning(f"⚠️ Clé vide : {key_str}")
                    failed_count += 1
                    
            except Exception as e:
                logger.error(f"❌ Erreur chargement clé {key}: {e}")
                failed_count += 1
        
        if failed_count > 0:
            logger.warning(f"⚠️ {failed_count} entrées n'ont pas pu être chargées")
        
        # Trier par date (plus récent d'abord)
        history_entries.sort(key=lambda x: x.started_at, reverse=True)
        
        # Limiter
        history_entries = history_entries[:limit]
        
        logger.info(f"📜 {len(history_entries)} entrées d'historique retournées (limit={limit})")
        
        # Log détaillé des résultats
        if history_entries:
            for entry in history_entries[:3]:  # Afficher les 3 premiers
                result_summary = entry.result_summary or {}
                filename = result_summary.get('filename', 'N/A')
                logger.debug(f"  - {entry.execution_id}: {entry.status} | filename={filename}")
        
        return history_entries
        
    except Exception as e:
        logger.error(f"❌ Erreur historique pour {schedule_id}: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks/outputs", 
            summary="Lister les fichiers générés")
async def list_scheduled_outputs():
    """Liste tous les fichiers Excel générés par les planifications."""
    try:
        output_dir = Path("/app/scheduled_outputs")
        
        logger.info(f"📋 Liste des fichiers dans : {output_dir}")
        
        if not output_dir.exists():
            logger.warning(f"⚠️ Dossier outputs n'existe pas : {output_dir}")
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
        
        logger.info(f"✅ {len(files)} fichiers trouvés")
        return files
        
    except Exception as e:
        logger.error(f"❌ Erreur liste outputs: {e}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/scheduled-tasks/outputs/{filename}",
            summary="Télécharger un fichier généré")
async def download_scheduled_output(filename: str):
    """
    Télécharge un fichier Excel généré automatiquement.
    
    SÉCURITÉ :
    - Vérifie que le fichier est dans /app/scheduled_outputs
    - Accepte uniquement les fichiers .xlsx
    - Interdit les path traversal (../)
    """
    try:
        output_dir = Path("/app/scheduled_outputs")
        file_path = output_dir / filename
        
        logger.info(f"📥 Demande téléchargement : {filename}")
        logger.debug(f"   Chemin complet : {file_path}")
        
        # Sécurité : vérifier que le fichier est dans le bon dossier
        if not file_path.resolve().is_relative_to(output_dir.resolve()):
            logger.error(f"🚫 Tentative d'accès hors dossier : {file_path}")
            raise HTTPException(403, "Accès interdit")
        
        # Vérifier l'existence
        if not file_path.exists():
            logger.error(f"❌ Fichier introuvable : {file_path}")
            raise HTTPException(404, f"Fichier introuvable : {filename}")
        
        # Vérifier que c'est un fichier .xlsx
        if not file_path.is_file() or file_path.suffix != '.xlsx':
            logger.error(f"❌ Fichier invalide (non .xlsx) : {file_path}")
            raise HTTPException(400, "Fichier invalide (doit être .xlsx)")
        
        logger.info(f"✅ Téléchargement autorisé : {filename} ({file_path.stat().st_size} bytes)")
        
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur téléchargement {filename}: {e}", exc_info=True)
        raise HTTPException(500, str(e))
    

# ✅ Endpoint de debug pour vérifier Redis
@router.get("/scheduled-tasks/debug/redis-keys",
            summary="[DEBUG] Lister les clés Redis d'historique")
async def debug_redis_keys(
    pattern: str = Query("scoring_cache:history:*", description="Pattern de recherche")
):
    """
    Endpoint de debug pour voir les clés Redis disponibles.
    
    ⚠️ À RETIRER EN PRODUCTION
    """
    try:
        from src.utils.cache_manager import get_cache_manager
        cache = get_cache_manager()
        
        # Scanner toutes les clés matchant le pattern
        all_keys = []
        cursor = 0
        
        while True:
            cursor, keys = cache.redis_client.scan(cursor, match=pattern, count=1000)
            all_keys.extend([k.decode('utf-8') if isinstance(k, bytes) else k for k in keys])
            if cursor == 0:
                break
        
        logger.info(f"🔍 Debug Redis : {len(all_keys)} clés trouvées pour pattern={pattern}")
        
        # Retourner les clés et un échantillon de données
        samples = []
        for key in all_keys[:5]:  # Limite à 5 exemples
            data = cache.get(key)
            samples.append({
                'key': key,
                'data': data
            })
        
        return {
            'pattern': pattern,
            'total_keys': len(all_keys),
            'keys': all_keys[:50],  # Limite à 50 clés
            'samples': samples
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur debug: {e}", exc_info=True)
        raise HTTPException(500, str(e))
