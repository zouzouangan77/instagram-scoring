import { Component, signal, inject, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { AdminService } from '../../services/admin.service';
import { AuthService } from '../../services/auth.service';
import { interval, Subscription } from 'rxjs';
import { switchMap } from 'rxjs/operators';

@Component({
  selector: 'app-maintenance',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="maintenance-container">
      <div class="maintenance-card">
        <div class="icon-wrapper">
          <svg class="maintenance-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                  d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                  d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
          </svg>
        </div>

        <h1 class="title">🚧 Maintenance en cours</h1>
        
        @if (maintenanceMessage()) {
          <p class="message">{{ maintenanceMessage() }}</p>
        } @else {
          <p class="message">
            Notre plateforme est actuellement en maintenance. 
            Nous serons de retour très bientôt !
          </p>
        }

        @if (estimatedDuration()) {
          <div class="duration-box">
            <p class="duration-text">
              ⏱️ Durée estimée : {{ estimatedDuration() }}
            </p>
          </div>
        }

        <div class="info-box">
          <p class="info-text">
            <strong>Note :</strong> Vous pouvez toujours vous connecter ou créer un compte pendant la maintenance.
          </p>
        </div>

        <div class="actions">
          <button class="btn-primary" (click)="checkStatus()" [disabled]="checking()">
            @if (checking()) {
              <svg class="w-5 h-5 animate-spin" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
            } @else {
              <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                      d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
            }
            Vérifier le statut
          </button>

          @if (isAuthenticated()) {
            <button class="btn-danger" (click)="logout()">
              <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                      d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
              </svg>
              Se déconnecter
            </button>
          } @else {
            <button class="btn-secondary" (click)="goToLogin()">
              <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                      d="M11 16l-4-4m0 0l4-4m-4 4h14m-5 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h7a3 3 0 013 3v1" />
              </svg>
              Se connecter
            </button>
          }
        </div>

        @if (autoCheckEnabled()) {
          <p class="auto-check-text">
            🔄 Vérification automatique toutes les 30 secondes
          </p>
        }
      </div>
    </div>
  `,
  styles: `
    .maintenance-container {
      @apply min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 
             flex items-center justify-center p-4;
    }

    .maintenance-card {
      @apply bg-white rounded-2xl shadow-2xl p-8 md:p-12 max-w-2xl w-full text-center;
    }

    .icon-wrapper {
      @apply flex justify-center mb-6;
    }

    .maintenance-icon {
      @apply w-24 h-24 text-orange-500 animate-spin-slow;
    }

    .title {
      @apply text-3xl md:text-4xl font-bold text-slate-800 mb-4;
    }

    .message {
      @apply text-lg text-slate-600 mb-6 leading-relaxed;
    }

    .duration-box {
      @apply bg-purple-50 border border-purple-200 rounded-lg p-3 mb-4;
    }

    .duration-text {
      @apply text-sm font-medium text-purple-700;
    }

    .info-box {
      @apply bg-blue-50 border border-blue-200 rounded-lg p-4 mb-6;
    }

    .info-text {
      @apply text-sm text-blue-800;
    }

    .actions {
      @apply flex flex-col sm:flex-row gap-3 justify-center mb-4;
    }

    .btn-primary {
      @apply flex items-center justify-center gap-2 px-6 py-3 
             bg-gradient-to-r from-blue-600 to-cyan-600 text-white 
             rounded-lg font-medium shadow-lg hover:shadow-xl 
             transition-all duration-200 hover:scale-105
             disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100;
    }

    .btn-secondary {
      @apply flex items-center justify-center gap-2 px-6 py-3 
             bg-slate-100 text-slate-700 rounded-lg font-medium 
             hover:bg-slate-200 transition-colors;
    }

    .btn-danger {
      @apply flex items-center justify-center gap-2 px-6 py-3 
             bg-gradient-to-r from-red-600 to-red-700 text-white 
             rounded-lg font-medium shadow-lg hover:shadow-xl 
             transition-all duration-200 hover:scale-105;
    }

    .auto-check-text {
      @apply text-xs text-slate-500 mt-4;
    }

    @keyframes spin-slow {
      from { transform: rotate(0deg); }
      to { transform: rotate(360deg); }
    }

    .animate-spin-slow {
      animation: spin-slow 3s linear infinite;
    }
  `
})
export class MaintenanceComponent implements OnInit, OnDestroy {
  private adminService = inject(AdminService);
  private authService = inject(AuthService);
  private router = inject(Router);

  maintenanceMessage = signal<string>('');
  estimatedDuration = signal<string>('');
  checking = signal(false);
  autoCheckEnabled = signal(true);
  
  private autoCheckSubscription?: Subscription;

  ngOnInit() {
    this.loadMaintenanceInfo();
    this.startAutoCheck();
  }

  ngOnDestroy() {
    this.stopAutoCheck();
  }

  isAuthenticated(): boolean {
    return this.authService.isAuthenticated();
  }

  loadMaintenanceInfo() {
    this.adminService.getMaintenanceStatus().subscribe({
      next: (response) => {
        if (response?.maintenance) {
          this.maintenanceMessage.set(response.maintenance.message || '');
          
          // Calculer la durée estimée
          if (response.maintenance.duration_seconds) {
            const duration = this.formatDuration(response.maintenance.duration_seconds);
            this.estimatedDuration.set(duration);
          }
        }
      },
      error: (err) => console.error('❌ Erreur chargement maintenance:', err)
    });
  }

  checkStatus() {
    this.checking.set(true);
    
    this.adminService.getMaintenanceStatus().subscribe({
      next: (response) => {
        this.checking.set(false);
        
        if (!response?.maintenance?.enabled) {
          console.log('✅ Maintenance terminée !');
          this.router.navigate(['/dashboard']);
        } else {
          // Mise à jour des informations
          this.maintenanceMessage.set(
            response.maintenance.message || 'Maintenance toujours en cours...'
          );
        }
      },
      error: () => {
        this.checking.set(false);
      }
    });
  }

  startAutoCheck() {
    // Vérification automatique toutes les 30 secondes
    this.autoCheckSubscription = interval(30000).pipe(
      switchMap(() => this.adminService.getMaintenanceStatus())
    ).subscribe({
      next: (response) => {
        if (!response?.maintenance?.enabled) {
          console.log('✅ Maintenance terminée (auto-check)');
          this.router.navigate(['/dashboard']);
        }
      },
      error: (err) => console.error('❌ Erreur auto-check:', err)
    });
  }

  stopAutoCheck() {
    this.autoCheckSubscription?.unsubscribe();
  }

  formatDuration(seconds: number): string {
    if (seconds < 60) return `${seconds} secondes`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)} minutes`;
    return `${Math.floor(seconds / 3600)} heures`;
  }

  logout() {
    console.log('🔓 Déconnexion depuis la page maintenance');
    this.authService.logout();
  }

  goToLogin() {
    this.router.navigate(['/login']);
  }
}