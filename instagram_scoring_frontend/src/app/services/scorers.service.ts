import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { ApiBaseService } from './api-base.service';
import {
  ScorerListResponse,
  ScorerInfo,
  ScorerMetadata,
  ScorerCategory,
} from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class ScorersService extends ApiBaseService {
  /**
   * List all scorers
   */
  listScorers(category?: ScorerCategory, enabledOnly = true): Observable<ScorerListResponse> {
    const params = this.buildParams({ category, enabled_only: enabledOnly });
    return this.get('/scorers/list', params);
  }

  /**
   * Get scorer info
   */
  getScorerInfo(scorerName: string): Observable<ScorerInfo> {
    return this.get(`/scorers/${scorerName}`);
  }

  /**
   * Get scorer metadata
   */
  getScorerMetadata(scorerName: string): Observable<ScorerMetadata> {
    return this.get(`/scorers/${scorerName}/metadata`);
  }

  /**
   * Get scorers by category
   */
  getScorersByCategory(
    category: ScorerCategory,
    enabledOnly = true
  ): Observable<ScorerListResponse> {
    const params = this.buildParams({ enabled_only: enabledOnly });
    return this.get(`/scorers/categories/${category}`, params);
  }

  /**
   * Reload a scorer
   */
  reloadScorer(scorerName: string): Observable<any> {
    return this.post(`/scorers/${scorerName}/reload`, {});
  }

  /**
   * Get execution order
   */
  getExecutionOrder(scorerNames?: string[]): Observable<any> {
    const params = scorerNames ? this.buildParams({ scorer_names: scorerNames }) : undefined;
    return this.get('/scorers/execution-order', params);
  }

  /**
   * Validate dependencies
   */
  validateDependencies(): Observable<any> {
    return this.get('/scorers/dependencies/validate');
  }

  /**
   * Get registry summary
   */
  getRegistrySummary(): Observable<any> {
    return this.get('/scorers/registry/summary');
  }
}
