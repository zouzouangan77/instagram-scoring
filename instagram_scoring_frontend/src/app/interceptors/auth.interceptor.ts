// src/app/interceptors/auth.interceptor.ts - CORRIGÉ
import { HttpInterceptorFn, HttpErrorResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, switchMap, throwError, from } from 'rxjs';


let isRefreshing = false;
/**
 * Récupère l'URL de base de l'API (même logique que ApiBaseService)
 */
function getApiBaseUrl(): string {
  const envUrl = (window as any).__env?.apiBaseUrl;
  
  // Si la variable n'est pas remplacée (contient encore %), utiliser localhost
  if (envUrl && !envUrl.includes('%')) {
    return envUrl;
  }
  
  return 'http://localhost:8081/api/instagram_scoring';
}


export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);

  // 🔥 CORRECTION: Créer une nouvelle variable pour la requête modifiée
  let authReq = req;

  // Récupérer le token directement depuis localStorage
  const token = localStorage.getItem('access_token');

  // Ajouter le token si disponible et si ce n'est pas une route d'auth
  if (token && !req.url.includes('/auth/login') && !req.url.includes('/auth/register')) {
    console.log('🔑 Ajout du token pour:', req.url);
    authReq = req.clone({
      setHeaders: {
        Authorization: `Bearer ${token}`
      }
    });
  } else {
    console.log('⚠️ Pas de token pour:', req.url);
  }

  // 🔥 IMPORTANT: Passer authReq (pas req) à next()
  return next(authReq).pipe(
    catchError((error: HttpErrorResponse) => {
      console.error('❌ Erreur HTTP:', error.status, error.url);

      // Gérer l'erreur 401 - Token expiré
      if (error.status === 401 && !isRefreshing && !req.url.includes('/auth/')) {
        console.log('🔄 Tentative de refresh du token...');
        isRefreshing = true;

        const refreshToken = localStorage.getItem('refresh_token');
        
        if (!refreshToken) {
          console.error('❌ Pas de refresh token');
          isRefreshing = false;
          handleLogout(router);
          return throwError(() => error);
        }
        const refreshUrl = `${getApiBaseUrl()}/auth/refresh`;
        // Convertir la Promise fetch en Observable avec from()
        return from(
          fetch(refreshUrl, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json'
            },
            body: JSON.stringify({ refresh_token: refreshToken })
          })
            .then(response => {
              if (!response.ok) {
                console.error('❌ Refresh failed:', response.status);
                throw new Error('Refresh failed');
              }
              return response.json();
            })
            .then((authResponse: any) => {
              isRefreshing = false;
              
              // Sauvegarder les nouveaux tokens
              const { access_token, refresh_token } = authResponse.data.tokens;
              const user = authResponse.data.user;
              localStorage.setItem('access_token', access_token);
              localStorage.setItem('refresh_token', refresh_token);
              if (user) {
                localStorage.setItem('user', JSON.stringify(user));
              }
              console.log('✅ Token rafraîchi avec succès');

              return access_token;
            })
            .catch((err) => {
              console.error('❌ Erreur refresh:', err);
              isRefreshing = false;
              handleLogout(router);
              throw error;
            })
        ).pipe(
          switchMap((newToken) => {
            console.log('🔄 Réessai de la requête avec le nouveau token');
            // Réessayer la requête originale avec le nouveau token
            const clonedReq = req.clone({
              setHeaders: {
                Authorization: `Bearer ${newToken}`
              }
            });
            
            return next(clonedReq);
          }),
          catchError((err) => {
            return throwError(() => err);
          })
        );
      }

      // Autres erreurs
      return throwError(() => error);
    })
  );
};

/**
 * Fonction helper pour gérer la déconnexion
 */
function handleLogout(router: Router) {
  console.log('🔒 Session expirée - Déconnexion');
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
  localStorage.removeItem('user');
  router.navigate(['/login']);
}