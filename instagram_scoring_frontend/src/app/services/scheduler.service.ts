import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { ApiBaseService } from './api-base.service';
import { ExecutionHistory, ScheduleConfig, ScheduleCreateRequest, ScheduleUpdateRequest } from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class SchedulerService extends ApiBaseService {
  
  /**
   * Créer une nouvelle planification
   * Supporte : batch-synthesis, batch-from-db, massive-batch
   */
  createSchedule(request: ScheduleCreateRequest): Observable<ScheduleConfig> {
    return this.post('/scheduled-tasks', request);
  }

  /**
   * Lister toutes les planifications
   * @param enabledOnly - Si true, retourne uniquement les planifications actives
   */
  listSchedules(enabledOnly: boolean = false): Observable<ScheduleConfig[]> {
    const params = this.buildParams({ enabled_only: enabledOnly });
    return this.get('/scheduled-tasks', params);
  }

  /**
   * Récupérer une planification spécifique
   * @param scheduleId - ID de la planification
   */
  getSchedule(scheduleId: string): Observable<ScheduleConfig> {
    return this.get(`/scheduled-tasks/${scheduleId}`);
  }

  /**
   * Modifier une planification existante
   * @param scheduleId - ID de la planification
   * @param request - Données à modifier (partielles)
   */
  updateSchedule(
    scheduleId: string, 
    request: ScheduleUpdateRequest
  ): Observable<ScheduleConfig> {
    return this.put(`/scheduled-tasks/${scheduleId}`, request);
  }

  /**
   * Supprimer définitivement une planification
   * @param scheduleId - ID de la planification
   */
  deleteSchedule(scheduleId: string): Observable<{ 
    message: string; 
    schedule_id: string 
  }> {
    return this.delete(`/scheduled-tasks/${scheduleId}`);
  }

  /**
   * Activer/désactiver une planification (toggle)
   * @param scheduleId - ID de la planification
   */
  toggleSchedule(scheduleId: string): Observable<ScheduleConfig> {
    return this.post(`/scheduled-tasks/${scheduleId}/toggle`, {});
  }

  /**
   *  Récupérer l'historique des exécutions d'une planification
   * 
   * ATTENTION : scheduleId est REQUIS (pas optionnel)
   * L'endpoint backend attend : /scheduled-tasks/{schedule_id}/history
   * 
   * @param scheduleId - ID de la planification (REQUIS)
   * @param limit - Nombre max d'entrées (1-100, défaut: 10)
   */
  getExecutionHistory(
    scheduleId: string,  // ✅ Plus optionnel !
    limit: number = 10   // ✅ Défaut aligné avec backend
  ): Observable<ExecutionHistory[]> {
    const params = this.buildParams({ limit });
    // ✅ CORRECTION : scheduleId dans l'URL, pas en query param
    return this.get(`/scheduled-tasks/${scheduleId}/history`, params);
  }

  /**
   * Lister tous les fichiers générés
   * Endpoint : GET /scheduled-tasks/outputs
   */
  listOutputFiles(): Observable<Array<{
    filename: string;
    size_mb: number;
    created: string;
    download_url: string;
  }>> {
    return this.get('/scheduled-tasks/outputs');
  }
  /**
   * ✅ NOUVEAU : Télécharger un fichier généré
   * @param filename - Nom du fichier Excel
   * @returns URL de téléchargement
   */
  getOutputFileUrl(filename: string): string {
    return `${this.baseUrl}/scheduled-tasks/outputs/${filename}`;
  }
  
}