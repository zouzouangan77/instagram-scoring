import { Injectable } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Router } from '@angular/router';
import { BehaviorSubject, Observable, throwError } from 'rxjs';
import { tap, catchError } from 'rxjs/operators';
import { of } from 'rxjs';

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  username: string;
  password: string;
  full_name: string;
}

// ✅ NOUVELLE STRUCTURE qui correspond au backend
export interface AuthResponse {
  success: boolean;
  message: string;
  data: {
    user: {
      id: string;
      email: string;
      username: string;
      full_name: string;
      role: string;
    };
    tokens: {
      access_token: string;
      refresh_token: string;
      token_type: string;
      expires_in: number;
    };
  };
  timestamp: string;
}

export interface User {
  id: string;
  email: string;
  username: string;
  full_name: string;
  role: string;
  is_active?: boolean;
  created_at?: string;
}

@Injectable({
  providedIn: 'root'
})
export class AuthService {
  private apiUrl = 'http://localhost:8081/api/instagram_scoring/auth'; 
  private currentUserSubject = new BehaviorSubject<User | null>(this.getUserFromStorage());
  public currentUser$ = this.currentUserSubject.asObservable();

  private isAuthenticatedSubject = new BehaviorSubject<boolean>(!!this.getAccessToken());
  public isAuthenticated$ = this.isAuthenticatedSubject.asObservable();

  constructor(private http: HttpClient, private router: Router) {
  const token = this.getAccessToken();
  if (token) {
    this.getProfile().subscribe({
      next: user => {
        if (user) this.currentUserSubject.next(user);
      },
      error: () => {
        console.warn("⚠️ Le token est invalide → logout()");
        this.logout();
      }
    });
  }
}


  /**
   * Enregistrer un nouvel utilisateur
   */
  register(request: RegisterRequest): Observable<AuthResponse> {
    return this.http.post<AuthResponse>(`${this.apiUrl}/register`, request)
      .pipe(
        tap(response => {
          console.log('✅ Register response:', response);
          this.handleAuthResponse(response);
        }),
        catchError(error => {
          console.error('❌ Erreur enregistrement:', error);
          throw error;
        })
      );
  }

  /**
   * Se connecter avec email/password
   */
  login(request: LoginRequest): Observable<AuthResponse> {
    return this.http.post<AuthResponse>(`${this.apiUrl}/login`, request)
      .pipe(
        tap(response => {
          console.log('✅ Login response:', response);
          this.handleAuthResponse(response);
        }),
        catchError(error => {
          console.error('❌ Erreur connexion:', error);
          throw error;
        })
      );
  }

  /**
   * Récupérer le profil de l'utilisateur actuel
   */
  getProfile(): Observable<User> {
    return this.http.get<any>(`${this.apiUrl}/me`)
      .pipe(
        tap(response => {
          console.log('✅ Profile response:', response);
          const user = response.data?.user || response;
          this.currentUserSubject.next(user);
          this.saveUserToStorage(user);
        }),
        catchError(error => {
          console.error('❌ Erreur récupération profil:', error);
          return throwError(() => error); 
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

    return this.http.post<AuthResponse>(`${this.apiUrl}/refresh`, {
      refresh_token: refreshToken
    })
      .pipe(
        tap(response => {
          console.log('✅ Refresh response:', response);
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
    return this.http.post(`${this.apiUrl}/change-password`, {
      old_password: oldPassword,
      new_password: newPassword
    })
      .pipe(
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
    return this.http.post(`${this.apiUrl}/password-reset`, { email })
      .pipe(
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
    return this.http.post(`${this.apiUrl}/password-reset-confirm`, {
      token,
      new_password: newPassword
    })
      .pipe(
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
    console.log('🔓 Déconnexion...');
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
    console.log('🔍 isAuthenticated:', hasToken);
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
    console.log('🔍 handleAuthResponse appelé avec:', response);
    
    // ✅ NOUVELLE LOGIQUE qui correspond à la structure backend
    if (response && response.data && response.data.tokens) {
      const { access_token, refresh_token } = response.data.tokens;
      const user = response.data.user;
      
      console.log('✅ Stockage des tokens...');
      localStorage.setItem('access_token', access_token);
      localStorage.setItem('refresh_token', refresh_token);
      
      console.log('✅ Token stocké:', access_token.substring(0, 20) + '...');
      
      if (user) {
        console.log('✅ Stockage de l\'utilisateur:', user);
        this.currentUserSubject.next(user);
        this.saveUserToStorage(user);
      }
      
      this.isAuthenticatedSubject.next(true);
      console.log('✅ handleAuthResponse terminé');
    } else {
      console.error('❌ Structure de réponse invalide:', response);
    }
  }

  /**
   * Sauvegarder l'utilisateur dans le localStorage
   */
  private saveUserToStorage(user: User): void {
    localStorage.setItem('user', JSON.stringify(user));
    console.log('✅ Utilisateur sauvegardé dans localStorage');
  }

  /**
   * Récupérer l'utilisateur du localStorage
   */
  private getUserFromStorage(): User | null {
    const user = localStorage.getItem('user');
    return user ? JSON.parse(user) : null;
  }
}