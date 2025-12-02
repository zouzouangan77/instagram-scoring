import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { ApiBaseService } from './api-base.service';
import { UserEntityDTO, PostEntityDTO } from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class DataService extends ApiBaseService {
  protected override baseUrl = 'http://localhost:8000';

  /**
   * Get all users
   */
  getAllUsers(limit = 10): Observable<UserEntityDTO[]> {
    const params = this.buildParams({ limit });
    return this.get('/data/users', params);
  }

  /**
   * Get user by ID
   */
  getUserById(userId: string): Observable<UserEntityDTO> {
    return this.get(`/data/users/${userId}`);
  }

  /**
   * Get user followers
   */
  getUserFollowers(userId: string, limit = 50): Observable<any> {
    const params = this.buildParams({ limit });
    return this.get(`/data/users/${userId}/followers`, params);
  }

  /**
   * Get user followings
   */
  getUserFollowings(userId: string, limit = 50): Observable<any> {
    const params = this.buildParams({ limit });
    return this.get(`/data/users/${userId}/followings`, params);
  }

  /**
   * Get user posts
   */
  getUserPosts(userId: string, limit = 50): Observable<PostEntityDTO[]> {
    const params = this.buildParams({ limit });
    return this.get(`/data/users/${userId}/posts`, params);
  }

  /**
   * Get top users
   */
  getTopUsers(limit = 10): Observable<UserEntityDTO[]> {
    const params = this.buildParams({ limit });
    return this.get('/data/stats/top-users', params);
  }

  /**
   * Health check
   */
  healthCheck(): Observable<any> {
    return this.get('/data/health');
  }
}
