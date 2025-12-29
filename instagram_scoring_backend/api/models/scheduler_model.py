from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field
import uuid

class ScheduleConfig(BaseModel):
    """Configuration d'une tâche planifiée."""
    schedule_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = Field(..., description="Nom de la planification")
    description: Optional[str] = None
    
    # Type de tâche
    task_type: str = Field(
        ..., 
        description="Type: 'batch-synthesis', 'batch-from-db', 'massive-batch'"  # ✅ AJOUT
    )
    
    # Configuration de la tâche
    target_city: str = Field(..., description="Ville cible")
    
    # Pour batch-from-db
    limit: Optional[int] = Field(500, description="Limite utilisateurs")
    offset: Optional[int] = Field(0, description="Offset")
    batch_size: Optional[int] = Field(50, description="Taille des sous-batches")
    
    # ✅ NOUVEAU - Pour traitement massif par vagues
    max_users: Optional[int] = Field(None, description="Nombre max d'utilisateurs (None = tous)")
    wave_size: Optional[int] = Field(1000, description="Taille des vagues")
    
    # Pour batch manuel (user_ids)
    user_ids: Optional[List[str]] = Field(None, description="Liste d'IDs utilisateurs")
    
    # Planification
    schedule_type: str = Field(..., description="Type: 'once', 'daily', 'weekly', 'monthly'")
    schedule_time: str = Field(..., description="Heure d'exécution (HH:MM)")
    schedule_days: Optional[List[int]] = Field(None, description="Jours de la semaine (0=Lun, 6=Dim)")
    schedule_date: Optional[str] = Field(None, description="Date spécifique pour 'once' (YYYY-MM-DD)")
    
    # État
    enabled: bool = Field(True, description="Actif ou non")
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    last_run: Optional[str] = None
    next_run: Optional[str] = None


class ScheduleCreateRequest(BaseModel):
    """Requête de création de planification."""
    name: str
    description: Optional[str] = None
    task_type: str  # ✅ 'batch-synthesis', 'batch-from-db', 'massive-batch'
    target_city: str
    limit: Optional[int] = 500
    offset: Optional[int] = 0
    batch_size: Optional[int] = 50
    max_users: Optional[int] = None  # ✅ AJOUT
    wave_size: Optional[int] = 1000  # ✅ AJOUT
    user_ids: Optional[List[str]] = None
    schedule_type: str
    schedule_time: str
    schedule_days: Optional[List[int]] = None
    schedule_date: Optional[str] = None


class ScheduleUpdateRequest(BaseModel):
    """Requête de modification de planification."""
    name: Optional[str] = None
    description: Optional[str] = None
    target_city: Optional[str] = None
    limit: Optional[int] = None
    offset: Optional[int] = None
    batch_size: Optional[int] = None
    max_users: Optional[int] = None  # ✅ AJOUT
    wave_size: Optional[int] = None  # ✅ AJOUT
    user_ids: Optional[List[str]] = None
    schedule_type: Optional[str] = None
    schedule_time: Optional[str] = None
    schedule_days: Optional[List[int]] = None
    schedule_date: Optional[str] = None
    enabled: Optional[bool] = None


class ExecutionHistory(BaseModel):
    """Historique d'une exécution."""
    execution_id: str
    schedule_id: str
    schedule_name: str
    task_id: str
    task_type: Optional[str] = None  # ✅ AJOUT
    status: str
    started_at: str
    completed_at: Optional[str] = None
    result_summary: Optional[dict] = None
    error: Optional[str] = None