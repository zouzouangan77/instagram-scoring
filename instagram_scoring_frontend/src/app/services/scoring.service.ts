import { Injectable } from '@angular/core';
import { Observable, Observer } from 'rxjs';
import { ApiBaseService } from './api-base.service';
import {
  ScoreCalculationRequest,
  BatchScoreRequest,
  BatchScoreFromDBRequest,
  UserDataInput,
  BatchSynthesisRequest,
  TaskStatusResponse,
  AsyncTaskResponse,  
  BatchScoreResponse 
} from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class ScoringService extends ApiBaseService {
  /**
   * Calculate scores for a single user (ASYNC)
   */
  calculateScores(request: ScoreCalculationRequest, targetCity?: string): Observable<{ task_id: string }> {
    const params = targetCity ? this.buildParams({ target_city: targetCity }) : undefined;
    return this.post('/scoring/calculate', request, params);
  }

  /**
   * Calculate scores in batch (ASYNC)
   */
  calculateBatchScores(request: BatchScoreRequest,targetCity?: string): Observable<BatchScoreResponse> {
    const params = targetCity ? this.buildParams({ target_city: targetCity }) : undefined;
    return this.post('/scoring/calculate/batch', request, params);
  }

  /**
   * Calculate batch scores from DB (ASYNC)
   */
  calculateBatchScoresFromDB(request: BatchScoreFromDBRequest, targetCity?: string): Observable<{ task_id: string }> {
    const params = targetCity ? this.buildParams({ target_city: targetCity }) : undefined;
    return this.post('/scoring/calculate/batch/from-db', request,params);
  }

  /**
   * Get task status
   */
  getTaskStatus(taskId: string): Observable<TaskStatusResponse> {
    return this.get(`/scoring/task/${taskId}`);
  }

  /**
   * Generate evangelization synthesis (ASYNC)
   */
  generateEvangelizationSynthesis(
    userInput: UserDataInput,
    targetCity: string
  ): Observable<{ task_id: string }> {
    const params = this.buildParams({ target_city: targetCity });
    return this.post('/scoring/calculate/evangelization-synthesis', userInput, params);
  }

  /**
   * Generate batch synthesis (ASYNC)
   */
  generateBatchSynthesis(request: BatchSynthesisRequest): Observable<BatchScoreResponse> {
    return this.post('/scoring/calculate/evangelization-synthesis/batch', request);
  }

  /**
   * Generate batch synthesis from DB (ASYNC)
   */
  generateBatchSynthesisFromDB(
    request: BatchScoreFromDBRequest,
    targetCity: string
  ): Observable<{ task_id: string }> {
    const params = this.buildParams({ target_city: targetCity });
    return this.post('/scoring/calculate/evangelization-synthesis/batch/from-db', request, params);
  }

  /**
   * Export synthesis to Excel (ASYNC)
   */
  exportSynthesisExcel(
    targetCity: string,
    priorityFilter?: string | null,
    sortBy?: string,
    limit?: number
  ): Observable<{ task_id: string }> {
    const params = this.buildParams({
      target_city: targetCity,
      priority_filter: priorityFilter,
      sort_by: sortBy || 'priority',
      limit: limit || 500,
    });
    return this.get('/scoring/calculate/evangelization-synthesis/export-excel', params);
  }

  /**
   * Download Excel file from task
   */
  downloadTaskExcel(
    taskId: string,
    priorityFilter?: string | null,
    sortBy?: string
  ): Observable<Blob> {
    const params = this.buildParams({
      priority_filter: priorityFilter,
      sort_by: sortBy || 'receptivity',
    });
    return this.http.get(`${this.baseUrl}/scoring/task/${taskId}/download`, {
      params,
      responseType: 'blob',
    });
  }

  /**
   * ✅ NOUVEAU : Stream SSE pour suivre une tâche en temps réel
   */
  streamTaskStatus(taskId: string): Observable<TaskStatusResponse> {
    return new Observable((observer) => {
      // ✅ Récupérer le token (adapter selon votre système d'auth)
      const token = localStorage.getItem('access_token'); // ou votre méthode
      
      // ✅ Construire l'URL avec le token
      const url = token 
        ? `${this.baseUrl}/scoring/task/${taskId}/stream?token=${encodeURIComponent(token)}`
        : `${this.baseUrl}/scoring/task/${taskId}/stream`;
      
      const eventSource = new EventSource(url);

      eventSource.onmessage = (event) => {
        try {
          const status = JSON.parse(event.data);
          observer.next(status);

          if (status.status === 'SUCCESS' || status.status === 'FAILURE' || status.status === 'TIMEOUT') {
            eventSource.close();
            observer.complete();
          }
        } catch (error) {
          observer.error(error);
          eventSource.close();
        }
      };

      eventSource.onerror = (error) => {
        console.error('❌ Erreur SSE:', error);
        observer.error(error);
        eventSource.close();
      };

      return () => eventSource.close();
    });
  }
}
