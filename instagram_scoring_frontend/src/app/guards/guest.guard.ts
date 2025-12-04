import { Injectable } from '@angular/core';
import { CanActivate, Router } from '@angular/router';
import { AuthService } from '../services/auth.service';

@Injectable({
  providedIn: 'root'
})
export class GuestGuard implements CanActivate {
  constructor(
    private authService: AuthService,
    private router: Router
  ) {}

  canActivate(): boolean {
    if (this.authService.isAuthenticated()) {
      // Déjà connecté → rediriger vers dashboard
      this.router.navigate(['/dashboard']);
      return false;
    }
    
    // Non connecté → autoriser l'accès
    return true;
  }
}