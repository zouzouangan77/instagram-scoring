import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { ApiBaseService } from './api-base.service';
import { PipelineMetrics, HealthCheckResponse } from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class MonitoringService extends ApiBaseService {
  /**
   * Get performance metrics
   */
  getPerformanceMetrics(): Observable<PipelineMetrics> {
    return this.get('/monitoring/metrics');
  }

  /**
   * Get scorer metrics
   */
  getScorerMetrics(scorerName: string): Observable<any> {
    return this.get(`/monitoring/metrics/${scorerName}`);
  }

  /**
   * Health check
   */
  healthCheck(): Observable<HealthCheckResponse> {
    return this.get('/monitoring/health');
  }

  /**
   * Reset metrics
   */
  resetMetrics(): Observable<any> {
    return this.post('/monitoring/metrics/reset', {});
  }

  /**
   * Get pipeline info
   */
  getPipelineInfo(): Observable<any> {
    return this.get('/monitoring/pipeline/info');
  }

  /**
   * Get stats summary
   */
  getStatsSummary(): Observable<any> {
    return this.get('/monitoring/stats/summary');
  }

  /**
   * Compare scorer performance
   */
  comparePerformance(): Observable<any> {
    return this.get('/monitoring/performance/comparison');
  }
}
