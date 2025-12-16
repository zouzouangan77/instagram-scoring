import { Injectable } from '@angular/core';
import { HttpHeaders } from '@angular/common/http';
import { Router } from '@angular/router';
import { BehaviorSubject, Observable, of } from 'rxjs';
import { tap, catchError } from 'rxjs/operators';
import { ApiBaseService } from './api-base.service';

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  firstname?: string;
  lastname?: string;
  roles: string[];
  password: string;
}

export interface User {
  id: string;
  email: string;
  firstname?: string;
  lastname?: string;
  roles: string[];
  created_at?: string;
  updated_at?: string;
}

export interface AuthResponse {
  success: boolean;
  message: string;
  data?: {
    user?: User;
    tokens?: {
      access_token: string;
      refresh_token: string;
      token_type: string;
      expires_in: number;
    };
  };
  timestamp: string;
}

@Injectable({
  providedIn: 'root'
})
export class AuthService extends ApiBaseService {
  private currentUserSubject = new BehaviorSubject<User | null>(this.getUserFromStorage());
  public currentUser$ = this.currentUserSubject.asObservable();
  private isAuthenticatedSubject = new BehaviorSubject<boolean>(!!this.getAccessToken());
  public isAuthenticated$ = this.isAuthenticatedSubject.asObservable();

  constructor(private router: Router) {
    super();
   
    
    // Vérifier si l'utilisateur est déjà connecté au chargement
    if (this.getAccessToken()) {
      this.getProfile().subscribe({
        next: user => this.currentUserSubject.next(user),
        error: () => this.logout()
      });
    }
  }

  /**
   * Enregistrer un nouvel utilisateur
   */
  register(request: RegisterRequest): Observable<AuthResponse> {
    
    return this.post<AuthResponse>('/auth/register', request).pipe(
      tap(response => {
        
        this.handleAuthResponse(response);
      }),
      catchError(error => {
        
        throw error;
      })
    );
  }

  /**
   * Se connecter avec email/password
   */
  login(request: LoginRequest): Observable<AuthResponse> {
 
    
    return this.post<AuthResponse>('/auth/login', request).pipe(
      tap(response => {
      
        this.handleAuthResponse(response);
      }),
      catchError(error => {
        console.error('❌ Erreur connexion:', error);
        console.error('❌ Error details:', {
          status: error.status,
          statusText: error.statusText,
          url: error.url,
          message: error.message,
          error: error.error
        });
        throw error;
      })
    );
  }

  /**
   * Récupérer le profil de l'utilisateur actuel
   */
  getProfile(): Observable<User> {
  
    return this.get<any>('/auth/me').pipe(
      tap(response => {
      
        const user = response.data?.user || response;
        this.currentUserSubject.next(user);
        this.saveUserToStorage(user);
      }),
      catchError(error => {
        console.error('❌ Erreur récupération profil:', error);
        return of(null as any);
      })
    );
  }

  /**
   * Rafraîchir le token d'accès
   */
  refreshToken(): Observable<AuthResponse> {
    const refreshToken = this.getRefreshToken();
    if (!refreshToken) {
      return of(null as any);
    }

    
    return this.post<AuthResponse>('/auth/refresh', {
      refresh_token: refreshToken
    }).pipe(
      tap(response => {
       
        this.handleAuthResponse(response);
      }),
      catchError(error => {
        console.error('❌ Erreur refresh token:', error);
        this.logout();
        return of(null as any);
      })
    );
  }

  /**
   * Changer le mot de passe
   */
  changePassword(oldPassword: string, newPassword: string): Observable<any> {
    return this.post('/auth/change-password', {
      old_password: oldPassword,
      new_password: newPassword
    }).pipe(
      catchError(error => {
        console.error('❌ Erreur changement password:', error);
        throw error;
      })
    );
  }

  /**
   * Demander une réinitialisation de mot de passe
   */
  requestPasswordReset(email: string): Observable<any> {
    return this.post('/auth/password-reset', { email }).pipe(
      catchError(error => {
        console.error('❌ Erreur demande reset password:', error);
        throw error;
      })
    );
  }

  /**
   * Confirmer la réinitialisation de mot de passe
   */
  confirmPasswordReset(token: string, newPassword: string): Observable<any> {
    return this.post('/auth/password-reset-confirm', {
      token,
      new_password: newPassword
    }).pipe(
      catchError(error => {
        console.error('❌ Erreur confirmation reset password:', error);
        throw error;
      })
    );
  }

  /**
   * Se déconnecter
   */
  logout(): void {
    
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
    this.currentUserSubject.next(null);
    this.isAuthenticatedSubject.next(false);
    this.router.navigate(['/login']);
  }

  /**
   * Obtenir le token d'accès
   */
  getAccessToken(): string | null {
    return localStorage.getItem('access_token');
  }

  /**
   * Obtenir le token de rafraîchissement
   */
  getRefreshToken(): string | null {
    return localStorage.getItem('refresh_token');
  }

  /**
   * Vérifier si l'utilisateur est authentifié
   */
  isAuthenticated(): boolean {
    const hasToken = !!this.getAccessToken();
    
    return hasToken;
  }

  /**
   * Obtenir l'utilisateur actuel
   */
  getCurrentUser(): User | null {
    return this.currentUserSubject.value;
  }

  /**
   * Obtenir les headers d'authentification
   */
  getAuthHeaders(): HttpHeaders {
    const token = this.getAccessToken();
    return new HttpHeaders({
      'Authorization': `Bearer ${token}`,
      'Content-Type': 'application/json'
    });
  }

  /**
   * Traiter la réponse d'authentification
   */
  private handleAuthResponse(response: AuthResponse): void {
   
    
    if (response && response.data && response.data.tokens) {
      const { access_token, refresh_token } = response.data.tokens;
      const user = response.data.user;
      
     
      localStorage.setItem('access_token', access_token);
      localStorage.setItem('refresh_token', refresh_token);
      
    
      
      if (user) {
     
        this.currentUserSubject.next(user);
        this.saveUserToStorage(user);
      }
      
      this.isAuthenticatedSubject.next(true);
   
    } else {
      console.error('❌ Structure de réponse invalide:', response);
    }
  }

  /**
   * Sauvegarder l'utilisateur dans le localStorage
   */
  private saveUserToStorage(user: User): void {
    localStorage.setItem('user', JSON.stringify(user));
 
  }

  /**
   * Récupérer l'utilisateur du localStorage
   */
  private getUserFromStorage(): User | null {
    const user = localStorage.getItem('user');
    return user ? JSON.parse(user) : null;
  }
}