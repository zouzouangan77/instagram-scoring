// src/app/guards/maintenance.guard.ts
import { Injectable, inject } from '@angular/core';
import { CanActivate, Router, ActivatedRouteSnapshot } from '@angular/router';
import { AuthService } from '../services/auth.service';
import { AdminService } from '../services/admin.service';
import { map, catchError, switchMap, take } from 'rxjs/operators';
import { Observable, of } from 'rxjs';

@Injectable({
  providedIn: 'root'
})
export class MaintenanceGuard implements CanActivate {
  private authService = inject(AuthService);
  private adminService = inject(AdminService);
  private router = inject(Router);

  canActivate(route: ActivatedRouteSnapshot): Observable<boolean> {
    console.log('🔍 MaintenanceGuard: Vérification...');
    
    // 🔥 CORRECTION: Attendre que l'utilisateur soit chargé
    return this.authService.currentUser$.pipe(
      take(1), // Prendre seulement la première valeur
      switchMap(user => {
        console.log('👤 Utilisateur actuel:', user?.email, 'Rôles:', user?.roles);
        
        // 👑 Les admins peuvent toujours passer
        if (user?.roles?.includes('ADMIN')) {
          console.log('👑 Admin bypass maintenance');
          return of(true);
        }

        // 🔥 Vérifier le statut de maintenance
        console.log('🔍 Vérification statut maintenance...');
        return this.adminService.getMaintenanceStatus().pipe(
          map(response => {
            const maintenanceEnabled = response?.maintenance?.enabled ?? false;
            console.log('🚧 Maintenance enabled:', maintenanceEnabled);
            
            if (maintenanceEnabled) {
              console.log('🚧 Maintenance active → redirection /maintenance');
              setTimeout(() => this.router.navigate(['/maintenance']), 0);
              return false;
            }
            
            console.log('✅ Pas de maintenance, accès autorisé');
            return true;
          }),
          catchError(error => {
            console.error('❌ Erreur vérification maintenance:', error);
            // En cas d'erreur API, autoriser l'accès
            return of(true);
          })
        );
      }),
      catchError(error => {
        console.error('❌ Erreur récupération utilisateur:', error);
        return of(true);
      })
    );
  }
}