import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { ApiBaseService } from './api-base.service';
import { PipelineMetrics, HealthCheckResponse } from '../models/api.models';
import { HttpParams } from '@angular/common/http';

@Injectable({
  providedIn: 'root',
})
export class MonitoringService extends ApiBaseService {
  /**
   * Get performance metrics
   * ✅ Lecture depuis Redis via MetricsManager
   */
  getPerformanceMetrics(): Observable<PipelineMetrics> {
    return this.get('/monitoring/metrics');
  }

  /**
   * Get scorer metrics
   * ✅ Statistiques persistantes depuis Redis
   */
  getScorerMetrics(scorerName: string): Observable<any> {
    return this.get(`/monitoring/metrics/${scorerName}`);
  }

  /**
   * ✅ NOUVEAU : Get recent executions for a scorer
   * Récupère les N dernières exécutions d'un scorer depuis Redis
   * 
   * @param scorerName - Nom du scorer
   * @param count - Nombre d'exécutions à récupérer (1-1000, défaut: 100)
   * @returns Liste des temps d'exécution récents + stats
   */
  getRecentExecutions(scorerName: string, count: number = 100): Observable<any> {
  const params = this.buildParams({ count: count });

  return this.get(`/monitoring/metrics/recent/${scorerName}`, params );
  }

  /**
   * Health check
   * ✅ Inclut maintenant la vérification de Redis/MetricsManager
   */
  healthCheck(): Observable<HealthCheckResponse> {
    return this.get('/monitoring/health');
  }

  /**
   * ✅ NOUVEAU : Redis-specific health check
   * Health check dédié pour Redis et MetricsManager
   * 
   * @returns État de santé détaillé de Redis/MetricsManager
   */
  redisHealthCheck(): Observable<any> {
    return this.get('/monitoring/redis/health');
  }

  /**
   * Reset metrics
   * ⚠️ Affecte TOUS les workers (métriques partagées dans Redis)
   */
  resetMetrics(): Observable<any> {
    return this.post('/monitoring/metrics/reset', {});
  }

  /**
   * Get pipeline info
   * ✅ Inclut les métriques Redis
   */
  getPipelineInfo(): Observable<any> {
    return this.get('/monitoring/pipeline/info');
  }

  /**
   * Get stats summary
   * ✅ Toutes les stats depuis Redis
   */
  getStatsSummary(): Observable<any> {
    return this.get('/monitoring/stats/summary');
  }

  /**
   * Compare scorer performance
   * ✅ Données persistantes depuis Redis
   */
  comparePerformance(): Observable<any> {
    return this.get('/monitoring/performance/comparison');
  }

  /**
   * ✅ NOUVEAU : Get all metrics from Redis
   * Export complet de toutes les métriques stockées dans Redis
   * 
   * @returns Dictionnaire complet (execution_metrics + error_metrics)
   */
  getAllMetrics(): Observable<any> {
    return this.get('/monitoring/all');
  }
}