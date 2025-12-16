import { Component, ChangeDetectionStrategy, signal, inject, OnInit } from '@angular/core';
import { Router, RouterOutlet, NavigationEnd } from '@angular/router';
import { CommonModule } from '@angular/common';
import { filter } from 'rxjs';
import { SidebarComponent } from './shared/layout/sidebar.component';
import { HeaderComponent } from './shared/layout/header.component';
import { AdminService } from './services/admin.service';
import { AuthService } from './services/auth.service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, SidebarComponent, HeaderComponent, CommonModule],
  templateUrl: './app.html',
  styleUrl: './app.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App implements OnInit {
  showLayout = signal(true);
  
  private router = inject(Router);
  private adminService = inject(AdminService);
  private authService = inject(AuthService);

  ngOnInit() {
    // Observer les changements de route pour afficher/masquer le layout
    this.router.events
      .pipe(filter(event => event instanceof NavigationEnd))
      .subscribe((event: any) => {
        const url = event.url.split('?')[0];
        const publicRoutes = ['/login', '/register', '/maintenance'];
        this.showLayout.set(!publicRoutes.includes(url));
      });

    // 🔥 Vérification de maintenance UNIQUEMENT au chargement initial de l'app
    this.checkMaintenanceOnStartup();
  }

  /**
   * Vérifie le mode maintenance au démarrage de l'application
   * Après ça, le MaintenanceGuard et l'interceptor prennent le relais
   */
  private checkMaintenanceOnStartup() {
    const user = this.authService.getCurrentUser();
    
    // 👑 Les admins ne sont pas concernés
    if (user?.roles?.includes('ADMIN')) {
      return;
    }

    // Ne pas vérifier si on est déjà sur une route publique
    const currentUrl = this.router.url.split('?')[0];
    const publicRoutes = ['/maintenance', '/login', '/register'];
    
    if (publicRoutes.includes(currentUrl)) {
     
      return;
    }

    // Vérifier le statut de maintenance une seule fois
    this.adminService.getMaintenanceStatus().subscribe({
      next: (response) => {
        if (response?.maintenance?.enabled) {
          
          this.router.navigate(['/maintenance']);
        } else {
          // Pas en maintenance, on continue normalement
        }
      },
      error: (err) => {
        console.error('❌ Erreur check maintenance startup:', err);
        // En cas d'erreur, on laisse l'utilisateur continuer
      }
    });
  }
}