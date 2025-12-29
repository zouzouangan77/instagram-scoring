import { Injectable } from '@angular/core';
import { Observable, of, shareReplay } from 'rxjs';
import { tap } from 'rxjs/operators';
import { ApiBaseService } from './api-base.service';
import { PipelineMetrics, HealthCheckResponse } from '../models/api.models';
import { HttpParams } from '@angular/common/http';

@Injectable({
  providedIn: 'root',
})
export class MonitoringService extends ApiBaseService {
  // ✅ Cache simple
  private healthCache$?: Observable<HealthCheckResponse>;
  private healthCacheTime = 0;
  private redisHealthCache$?: Observable<any>;
  private redisHealthCacheTime = 0;
  private metricsCache$?: Observable<PipelineMetrics>;
  private metricsCacheTime = 0;
  
  private readonly CACHE_DURATION = 60000; // 60 secondes

  /**
   * Health check avec cache
   */
  healthCheck(): Observable<HealthCheckResponse> {
    const now = Date.now();
    
    if (this.healthCache$ && (now - this.healthCacheTime) < this.CACHE_DURATION) {
      return this.healthCache$;
    }

    this.healthCacheTime = now;
    this.healthCache$ = this.get<HealthCheckResponse>('/monitoring/health').pipe(
      shareReplay(1)
    );

    return this.healthCache$;
  }

  /**
   * Redis health check avec cache
   */
  redisHealthCheck(): Observable<any> {
    const now = Date.now();
    
    if (this.redisHealthCache$ && (now - this.redisHealthCacheTime) < this.CACHE_DURATION) {
      return this.redisHealthCache$;
    }

    this.redisHealthCacheTime = now;
    this.redisHealthCache$ = this.get('/monitoring/redis/health').pipe(
      shareReplay(1)
    );

    return this.redisHealthCache$;
  }

  /**
   * Get performance metrics avec cache
   */
  getPerformanceMetrics(): Observable<PipelineMetrics> {
    const now = Date.now();
    
    if (this.metricsCache$ && (now - this.metricsCacheTime) < this.CACHE_DURATION) {
      return this.metricsCache$;
    }

    this.metricsCacheTime = now;
    this.metricsCache$ = this.get<PipelineMetrics>('/monitoring/metrics').pipe(
      shareReplay(1)
    );

    return this.metricsCache$;
  }

  /**
   * Get scorer metrics
   */
  getScorerMetrics(scorerName: string): Observable<any> {
    return this.get(`/monitoring/metrics/${scorerName}`);
  }

  /**
   * Get recent executions for a scorer
   */
  getRecentExecutions(scorerName: string, count: number = 100): Observable<any> {
    const params = this.buildParams({ count: count });
    return this.get(`/monitoring/metrics/recent/${scorerName}`, params);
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

  /**
   * Get all metrics from Redis
   */
  getAllMetrics(): Observable<any> {
    return this.get('/monitoring/all');
  }
}