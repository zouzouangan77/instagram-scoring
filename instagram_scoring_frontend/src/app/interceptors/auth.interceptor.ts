import { HttpInterceptorFn, HttpErrorResponse, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, switchMap, throwError, from } from 'rxjs';

let isRefreshing = false;

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);

  //  Récupérer le token directement depuis localStorage
  const token = localStorage.getItem('access_token');

  // Ajouter le token si disponible et si ce n'est pas une route d'auth
  if (token && !req.url.includes('/auth/login') && !req.url.includes('/auth/register')) {
    req = req.clone({
      setHeaders: {
        Authorization: `Bearer ${token}`
      }
    });
  }

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      // Gérer l'erreur 401 - Token expiré
      if (error.status === 401 && !isRefreshing && !req.url.includes('/auth/')) {
        isRefreshing = true;

        const refreshToken = localStorage.getItem('refresh_token');
        
        if (!refreshToken) {
          isRefreshing = false;
          handleLogout(router);
          return throwError(() => error);
        }

        //  Convertir la Promise fetch en Observable avec from()
        return from(
          fetch('http://localhost:8081/api/instagram_scoring/auth/refresh', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json'
            },
            body: JSON.stringify({ refresh_token: refreshToken })
          })
            .then(response => {
              if (!response.ok) throw new Error('Refresh failed');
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
              console.log('Token rafraîchi avec succès');

              return access_token;
            })
            .catch(() => {
              isRefreshing = false;
              handleLogout(router);
              throw error;
            })
        ).pipe(
          switchMap((newToken) => {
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

      return throwError(() => error);
    })
  );
};

/**
 * Fonction helper pour gérer la déconnexion
 */
function handleLogout(router: Router) {
  console.log('Session expirée - Déconnexion');
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
  localStorage.removeItem('user');
  router.navigate(['/login']);
}