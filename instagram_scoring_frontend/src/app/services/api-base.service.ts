import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { defaultConfig } from '../config/app-config';

// Extend Window interface to include __env
declare global {
  interface Window {
    __env?: {
      apiBaseUrl?: string;
    };
  }
}

@Injectable({
  providedIn: 'root',
})
export class ApiBaseService {
  protected http = inject(HttpClient);
  
  // Correction : mieux gérer le fallback
  protected baseUrl: string;

  constructor() {
    // Vérifier d'abord window.__env
    const envUrl = window.__env?.apiBaseUrl;
    
    // Si la variable n'est pas remplacée (contient encore %), utiliser localhost
    if (envUrl && !envUrl.includes('%')) {
      this.baseUrl = envUrl;
      console.log('🔧 Using environment URL:', this.baseUrl);
    } else {
      this.baseUrl = 'http://localhost:8081/api/instagram_scoring';
      console.log('🔧 Using default URL:', this.baseUrl);
    }
  }

  protected get<T>(endpoint: string, params?: HttpParams): Observable<T> {
    return this.http.get<T>(`${this.baseUrl}${endpoint}`, { params });
  }

  protected post<T>(endpoint: string, body: any, params?: HttpParams): Observable<T> {
    return this.http.post<T>(`${this.baseUrl}${endpoint}`, body, { params });
  }

  protected put<T>(endpoint: string, body: any, params?: HttpParams): Observable<T> {
    return this.http.put<T>(`${this.baseUrl}${endpoint}`, body, { params });
  }

  protected delete<T>(endpoint: string, params?: HttpParams): Observable<T> {
    return this.http.delete<T>(`${this.baseUrl}${endpoint}`, { params });
  }

  protected buildParams(params: Record<string, any>): HttpParams {
    let httpParams = new HttpParams();
    Object.keys(params).forEach((key) => {
      const value = params[key];
      if (value !== null && value !== undefined) {
        if (Array.isArray(value)) {
          value.forEach((item) => {
            httpParams = httpParams.append(key, item.toString());
          });
        } else {
          httpParams = httpParams.append(key, value.toString());
        }
      }
    });
    return httpParams;
  }
}
