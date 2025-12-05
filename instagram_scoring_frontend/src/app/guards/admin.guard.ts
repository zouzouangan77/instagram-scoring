// src/app/guards/admin.guard.ts
import { Injectable } from '@angular/core';
import { CanActivate, Router } from '@angular/router';
import { AuthService } from '../services/auth.service';

@Injectable({
  providedIn: 'root'
})
export class AdminGuard implements CanActivate {
  constructor(
    private authService: AuthService,
    private router: Router
  ) {}

  canActivate(): boolean {
    const user = this.authService.getCurrentUser();
    
    // Vérifier si l'utilisateur est connecté ET a le rôle admin
    if (user?.roles?.includes('ADMIN')) {
      return true;
    }
    
    // Sinon, rediriger vers le dashboard
    this.router.navigate(['/dashboard']);
    return false;
  }
}