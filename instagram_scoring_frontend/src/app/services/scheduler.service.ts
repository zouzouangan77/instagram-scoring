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
   */
  createSchedule(request: ScheduleCreateRequest): Observable<ScheduleConfig> {
    return this.post('/scheduled-tasks', request);
  }

  /**
   * Lister toutes les planifications
   */
  listSchedules(enabledOnly: boolean = false): Observable<ScheduleConfig[]> {
    const params = this.buildParams({ enabled_only: enabledOnly });
    return this.get('/scheduled-tasks', params);
  }

  /**
   * Récupérer une planification spécifique
   */
  getSchedule(scheduleId: string): Observable<ScheduleConfig> {
    return this.get(`/scheduled-tasks/${scheduleId}`);
  }

  /**
   * Modifier une planification
   */
  updateSchedule(scheduleId: string, request: ScheduleUpdateRequest): Observable<ScheduleConfig> {
    return this.put(`/scheduled-tasks/${scheduleId}`, request);
  }

  /**
   * Supprimer une planification
   */
  deleteSchedule(scheduleId: string): Observable<{ message: string; schedule_id: string }> {
    return this.delete(`/scheduled-tasks/${scheduleId}`);
  }

  /**
   * Activer/désactiver une planification
   */
  toggleSchedule(scheduleId: string): Observable<ScheduleConfig> {
    return this.post(`/scheduled-tasks/${scheduleId}/toggle`, {});
  }

  /**
   * Récupérer l'historique des exécutions
   */
  getExecutionHistory(scheduleId?: string, limit: number = 50): Observable<ExecutionHistory[]> {
    const params = this.buildParams({ 
      schedule_id: scheduleId, 
      limit: limit 
    });
    return this.get('/scheduled-tasks/history', params);
  }
}