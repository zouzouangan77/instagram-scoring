// src/app/guards/maintenance.guard.ts
import { Injectable, inject } from '@angular/core';
import { CanActivate, Router, ActivatedRouteSnapshot } from '@angular/router';
import { AuthService } from '../services/auth.service';
import { AdminService } from '../services/admin.service';
import { map, catchError } from 'rxjs/operators';
import { Observable, of } from 'rxjs';

@Injectable({
  providedIn: 'root'
})
export class MaintenanceGuard implements CanActivate {
  private authService = inject(AuthService);
  private adminService = inject(AdminService);
  private router = inject(Router);

  canActivate(route: ActivatedRouteSnapshot): Observable<boolean> {
    const user = this.authService.getCurrentUser();
    
    // 👑 Les admins peuvent toujours passer
    if (user?.role === 'admin') {
      console.log('👑 Admin bypass maintenance');
      return of(true);
    }

    // 🔥 Vérifier le statut de maintenance
    return this.adminService.getMaintenanceStatus().pipe(
      map(response => {
        const maintenanceEnabled = response?.maintenance?.enabled ?? false;
        
        if (maintenanceEnabled) {
          console.log('🚧 Maintenance active → redirection /maintenance');
          // 🔥 IMPORTANT : Rediriger de manière synchrone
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
  }
}