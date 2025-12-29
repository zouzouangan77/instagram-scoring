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
    
    
    // 🔥 CORRECTION: Attendre que l'utilisateur soit chargé
    return this.authService.currentUser$.pipe(
      take(1), // Prendre seulement la première valeur
      switchMap(user => {
        
        
        // 👑 Les admins peuvent toujours passer
        if (user?.roles?.includes('ADMIN')) {
         
          return of(true);
        }

   
       
        return this.adminService.getMaintenanceStatus().pipe(
          map(response => {
            const maintenanceEnabled = response?.maintenance?.enabled ?? false;
            
            
            if (maintenanceEnabled) {
             
              setTimeout(() => this.router.navigate(['/maintenance']), 0);
              return false;
            }
            
            
            return true;
          }),
          catchError(error => {
            
            // En cas d'erreur API, autoriser l'accès
            return of(true);
          })
        );
      }),
      catchError(error => {
        
        return of(true);
      })
    );
  }
}