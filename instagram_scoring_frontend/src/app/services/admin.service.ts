import { Injectable } from '@angular/core';
import { catchError, Observable, tap } from 'rxjs';
import { ApiBaseService } from './api-base.service';
import {
  CacheOperation,
  CacheOperationResponse,
  ConfigUpdateRequest,
  ConfigUpdateResponse,
} from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class AdminService extends ApiBaseService {
  /**
   * Clear cache
   */
  clearCache(): Observable<CacheOperationResponse> {
    return this.post('/admin/cache/clear', {});
  }

  /**
   * Invalidate cache
   */
  invalidateCache(operation: CacheOperation): Observable<CacheOperationResponse> {
    return this.post('/admin/cache/invalidate', operation);
  }

  /**
   * Get cache stats
   */
  getCacheStats(): Observable<any> {
    return this.get('/admin/cache/stats');
  }

  /**
   * Reload configuration
   */
  reloadConfiguration(): Observable<any> {
    return this.post('/admin/config/reload', {});
  }

  /**
   * Update configuration
   */
  updateConfiguration(request: ConfigUpdateRequest): Observable<ConfigUpdateResponse> {
    return this.put('/admin/config/update', request);
  }

  /**
   * Warm up system
   */
  warmUpSystem(): Observable<any> {
    return this.post('/admin/warm-up', {});
  }

  /**
   * Get system status
   */
  getSystemStatus(): Observable<any> {
    return this.get('/admin/system/status');
  }

  /**
   * Toggle maintenance mode
   */
  toggleMaintenanceMode(enabled: boolean, message?: string, durationSeconds?: number): Observable<any> {
    const payload: any = { enabled };
    
    if (message) {
      payload.message = message;
    }
    
    if (durationSeconds && durationSeconds > 0) {
      payload.duration_seconds = durationSeconds;
    }
    
    console.log('📤 Payload envoyé:', payload);
    
    return this.post('/admin/maintenance/mode', payload);
  }

  /**
   * Get maintenance status
   */
  getMaintenanceStatus(): Observable<any> {
    return this.get('/admin/maintenance/status').pipe(
      tap(response => {
        console.log('📊 Statut maintenance reçu:', response);
      }),
      catchError(error => {
        console.error('❌ Erreur getMaintenanceStatus:', error);
        throw error;
      })
    );
  }
}