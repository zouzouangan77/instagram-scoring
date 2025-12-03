import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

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
  // Lire depuis window.__env (injecté par docker-entrypoint.sh) avec fallback
  //protected baseUrl = (window as any).__env?.apiBaseUrl || 'https://instagram-scraping-scoring.qxy.fr/api/instagram_scoring';
  protected baseUrl = 'http://localhost:8081/api/instagram_scoring';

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
