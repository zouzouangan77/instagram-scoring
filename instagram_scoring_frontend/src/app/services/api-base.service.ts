import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';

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

  // Lire depuis window.__env (injecté par docker-entrypoint.sh) avec fallback sur environment
  protected baseUrl = (() => {
    const envUrl = (window as any).__env?.apiBaseUrl;

    // Si envUrl n'existe pas, est vide, ou contient le placeholder non remplacé
    if (!envUrl || envUrl === '%NG_APP_API_BASE_URL%') {
      // Utiliser la configuration de l'environnement (dev/prod)
      console.log('🔧 Using environment API URL:', environment.apiBaseUrl);
      return environment.apiBaseUrl;
    }

    // Utiliser l'URL injectée par Docker (production avec variable d'environnement)
    console.log('🔧 Using Docker-injected API URL:', envUrl);
    return envUrl;
  })();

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
