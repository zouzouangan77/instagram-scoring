// src/app/interceptors/maintenance.interceptor.ts - VERSION FINALE CORRIGÉE
import { HttpInterceptorFn, HttpErrorResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

export const maintenanceInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      // Vérifier si c'est une erreur 503 (Maintenance)
      if (error.status === 503) {
        console.log('🚧 Mode maintenance détecté (503)');
        
        // 👑 Vérifier si l'utilisateur est admin AVANT de rediriger
        const isAdmin = checkIfUserIsAdmin();
        
        if (isAdmin) {
          console.log('👑 Admin détecté → Pas de redirection maintenance');
          // Ne PAS rediriger, mais propager l'erreur pour que le composant la gère
          return throwError(() => error);
        }
        
        // Vérifier si on n'est pas déjà sur /maintenance
        if (!router.url.includes('/maintenance')) {
          console.log('🚧 Redirection vers /maintenance');
          router.navigate(['/maintenance']);
        }
      }

      // Toujours propager l'erreur
      return throwError(() => error);
    })
  );
};

/**
 * Vérifie si l'utilisateur actuel est admin en décodant le token JWT
 */
function checkIfUserIsAdmin(): boolean {
  try {
    const token = localStorage.getItem('access_token');
    if (!token) {
      console.log('❌ Pas de token trouvé');
      return false;
    }

    // Décoder le token JWT (sans vérifier la signature)
    const payload = decodeJWT(token);
    if (!payload) {
      console.log('❌ Impossible de décoder le payload');
      return false;
    }
    
    // Extraire le rôle (singulier, string) OU roles (pluriel, array)
    let isAdmin = false;
    
    // Cas 1: role (string)
    if (payload.role && typeof payload.role === 'string') {
      isAdmin = payload.role === 'ADMIN';
      console.log('👤 Rôle depuis token (string):', payload.role, '→ Admin?', isAdmin);
    }
    // Cas 2: roles (array)
    else if (payload.roles && Array.isArray(payload.roles)) {
      isAdmin = payload.roles.includes('ADMIN');
      console.log('👤 Rôles depuis token (array):', payload.roles, '→ Admin?', isAdmin);
    }
    // Cas 3: authorities (Spring Security)
    else if (payload.authorities && Array.isArray(payload.authorities)) {
      isAdmin = payload.authorities.some((a: any) => 
        a === 'ADMIN' || a === 'ROLE_ADMIN' || a.authority === 'ADMIN'
      );
      console.log('👤 Authorities depuis token:', payload.authorities, '→ Admin?', isAdmin);
    }
    else {
      console.warn('⚠️ Aucun champ de rôle trouvé dans le token');
    }
    
    return isAdmin;
    
  } catch (error) {
    console.error('❌ Erreur décodage token:', error);
    return false;
  }
}

/**
 * Décode un token JWT (payload seulement, sans vérification de signature)
 */
function decodeJWT(token: string): any {
  try {
    const parts = token.split('.');
    if (parts.length !== 3) {
      throw new Error('Token JWT invalide - doit avoir 3 parties');
    }

    // Décoder la partie payload (base64url)
    const payload = parts[1];
    const decoded = atob(payload.replace(/-/g, '+').replace(/_/g, '/'));
    return JSON.parse(decoded);
    
  } catch (error) {
    console.error('❌ Erreur décodage JWT:', error);
    return null;
  }
}