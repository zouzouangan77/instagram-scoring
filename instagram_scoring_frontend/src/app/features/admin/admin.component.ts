import { Component, signal, inject, ChangeDetectionStrategy, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { AdminService } from '../../services/admin.service';

@Component({
  selector: 'app-admin',
  imports: [CommonModule, FormsModule],
  template: `
    <div class="container">
      <h1 class="title">Administration</h1>
      <p class="subtitle">Gérez le cache, la configuration et le système</p>

      <div class="grid">
        <!-- Cache Management -->
        <div class="card">
          <h2 class="card-title">Gestion du Cache</h2>
          <div class="actions">
            <button class="btn-action" (click)="clearCache()">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
              Vider le Cache
            </button>
            <button class="btn-action" (click)="getCacheStats()">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
              Statistiques
            </button>
          </div>
          @if (cacheStats()) {
            <div class="stats">
              <pre>{{ cacheStats() | json }}</pre>
            </div>
          }
        </div>

        <!-- Configuration -->
        <div class="card">
          <h2 class="card-title">Configuration</h2>
          <div class="actions">
            <button class="btn-action" (click)="reloadConfig()">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              Recharger la Config
            </button>
            <button class="btn-action" (click)="warmUp()">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
              Warm-up Système
            </button>
          </div>
        </div>

        <!-- Mode Maintenance -->
        <div class="card col-span-2">
          <h2 class="card-title">🚧 Mode Maintenance</h2>
          <p class="text-sm text-slate-600 mb-4">
            En mode maintenance, toutes les API sont bloquées (sauf admin et health)
          </p>
          
          <div class="maintenance-controls">
            <div class="flex gap-3 mb-4">
              <button 
                class="btn-action btn-danger" 
                (click)="enableMaintenance()"
                [disabled]="isMaintenanceEnabled()">
                🚧 Activer Maintenance
              </button>
              <button 
                class="btn-action btn-success" 
                (click)="disableMaintenance()"
                [disabled]="!isMaintenanceEnabled()">
                ✅ Désactiver Maintenance
              </button>
              <button 
                class="btn-action" 
                (click)="getMaintenanceStatus()">
                🔄 Rafraîchir Status
              </button>
            </div>

            <div class="form-grid">
              <div class="form-group">
                <label class="form-label">
                  Message personnalisé (optionnel):
                </label>
                <input 
                  type="text" 
                  [(ngModel)]="maintenanceMessage"
                  placeholder="Ex: Maintenance en cours, retour à 14h"
                  class="input-field"
                  [disabled]="isMaintenanceEnabled()">
              </div>

              <div class="form-group">
                <label class="form-label">
                  Durée estimée (optionnel):
                </label>
                <div class="duration-inputs">
                  <div class="duration-input-group">
                    <input 
                      type="number" 
                      [(ngModel)]="durationHours"
                      min="0"
                      max="24"
                      placeholder="0"
                      class="input-field-small"
                      [disabled]="isMaintenanceEnabled()">
                    <span class="duration-label">heures</span>
                  </div>
                  <div class="duration-input-group">
                    <input 
                      type="number" 
                      [(ngModel)]="durationMinutes"
                      min="0"
                      max="59"
                      placeholder="0"
                      class="input-field-small"
                      [disabled]="isMaintenanceEnabled()">
                    <span class="duration-label">minutes</span>
                  </div>
                </div>
                @if (getTotalDurationSeconds() > 0) {
                  <p class="text-xs text-slate-500 mt-1">
                    Durée totale: {{ formatDuration(getTotalDurationSeconds()) }}
                  </p>
                }
              </div>
            </div>
          </div>

          @if (maintenanceStatus()) {
            <div class="maintenance-status" 
                 [class.status-enabled]="maintenanceStatus().maintenance.enabled"
                 [class.status-disabled]="!maintenanceStatus().maintenance.enabled">
              <div class="status-header">
                <span class="status-badge">
                  {{ maintenanceStatus().maintenance.enabled ? '🚧 ACTIF' : '✅ INACTIF' }}
                </span>
                @if (maintenanceStatus().maintenance.enabled) {
                  <span class="status-time">
                    Depuis {{ formatDuration(maintenanceStatus().maintenance.duration_seconds) }}
                  </span>
                }
              </div>
              
              @if (maintenanceStatus().maintenance.enabled) {
                <div class="status-details">
                  <div class="detail-item">
                    <span class="detail-label">Message:</span>
                    <span class="detail-value">{{ maintenanceStatus().maintenance.message }}</span>
                  </div>
                  <div class="detail-item">
                    <span class="detail-label">Activé le:</span>
                    <span class="detail-value">{{ formatDate(maintenanceStatus().maintenance.enabled_at) }}</span>
                  </div>
                  <div class="detail-item">
                    <span class="detail-label">Activé par:</span>
                    <span class="detail-value">{{ maintenanceStatus().maintenance.enabled_by }}</span>
                  </div>
                </div>
              }
            </div>
          }
        </div>

        <!-- System Status -->
        <div class="card col-span-2">
          <h2 class="card-title">Status Système</h2>
          <button class="btn-action mb-4" (click)="getSystemStatus()">
            Charger le Status
          </button>
          @if (systemStatus()) {
            <div class="status-grid">
              <pre class="status-pre">{{ systemStatus() | json }}</pre>
            </div>
          }
        </div>
      </div>

      @if (message()) {
        <div class="alert" [class.alert-success]="!error()" [class.alert-error]="error()">
          {{ message() }}
        </div>
      }
    </div>
  `,
  styles: `
    .container { @apply space-y-6; }
    .title { @apply text-3xl font-bold text-slate-800; }
    .subtitle { @apply text-slate-600; }
    .grid { @apply grid-cols-1 lg:grid-cols-2 gap-6; }
    .col-span-2 { grid-column: span 2 / span 2; }
    .card { @apply bg-white rounded-xl p-6 shadow-md; }
    .card-title { @apply text-xl font-bold text-slate-800 mb-4; }
    .actions { @apply flex flex-wrap gap-3; }
    .btn-action {
      @apply flex items-center gap-2 px-4 py-2 bg-slate-100 text-slate-700 rounded-lg
             hover:bg-slate-200 transition-colors font-medium disabled:opacity-50 disabled:cursor-not-allowed;
    }
    .btn-danger {
      @apply bg-red-100 text-red-700 hover:bg-red-200;
    }
    .btn-success {
      @apply bg-green-100 text-green-700 hover:bg-green-200;
    }
    .stats, .status-grid { @apply mt-4 p-4 bg-slate-50 rounded-lg; }
    .status-pre { @apply text-xs overflow-auto; }
    .alert { @apply fixed bottom-6 right-6 px-6 py-4 rounded-lg shadow-lg z-50; }
    .alert-success { @apply bg-green-100 text-green-800 border border-green-200; }
    .alert-error { @apply bg-red-100 text-red-800 border border-red-200; }
    
    /* Maintenance specific styles */
    .maintenance-controls { @apply space-y-4; }
    .form-grid { @apply  grid-cols-1 md:grid-cols-2 gap-4; }
    .form-group { @apply space-y-2; }
    .form-label {
      @apply block text-sm font-medium text-slate-700;
    }
    .input-field {
      @apply w-full px-3 py-2 border border-slate-300 rounded-lg
             focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent
             disabled:bg-slate-100 disabled:cursor-not-allowed;
    }
    .duration-inputs {
      @apply flex gap-3;
    }
    .duration-input-group {
      @apply flex items-center gap-2;
    }
    .input-field-small {
      @apply w-20 px-3 py-2 border border-slate-300 rounded-lg
             focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent
             disabled:bg-slate-100 disabled:cursor-not-allowed;
    }
    .duration-label {
      @apply text-sm text-slate-600 font-medium;
    }
    .maintenance-status {
      @apply mt-4 p-4 rounded-lg border-2;
    }
    .status-enabled {
      @apply bg-red-50 border-red-300;
    }
    .status-disabled {
      @apply bg-green-50 border-green-300;
    }
    .status-header {
      @apply flex items-center justify-between mb-3;
    }
    .status-badge {
      @apply px-3 py-1 rounded-full font-bold text-sm;
    }
    .status-enabled .status-badge {
      @apply bg-red-200 text-red-800;
    }
    .status-disabled .status-badge {
      @apply bg-green-200 text-green-800;
    }
    .status-time {
      @apply text-sm text-slate-600 font-medium;
    }
    .status-details {
      @apply space-y-2 border-t border-slate-200 pt-3;
    }
    .detail-item {
      @apply flex gap-2;
    }
    .detail-label {
      @apply font-semibold text-slate-700 min-w-24;
    }
    .detail-value {
      @apply text-slate-600;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminComponent implements OnInit {
  private adminService = inject(AdminService);

  cacheStats = signal<any>(null);
  systemStatus = signal<any>(null);
  maintenanceStatus = signal<any>(null);
  message = signal<string | null>(null);
  error = signal(false);
  maintenanceMessage = '';
  durationHours = 0;
  durationMinutes = 0;

  ngOnInit() {
    this.getMaintenanceStatus();
  }

  isMaintenanceEnabled(): boolean {
    return this.maintenanceStatus()?.maintenance?.enabled ?? false;
  }

  getTotalDurationSeconds(): number {
    return (this.durationHours * 3600) + (this.durationMinutes * 60);
  }

  clearCache() {
    this.adminService.clearCache().subscribe({
      next: (res) => this.showMessage(res.message),
      error: (err) => this.showError(err.message),
    });
  }

  getCacheStats() {
    this.adminService.getCacheStats().subscribe({
      next: (res) => this.cacheStats.set(res),
      error: (err) => this.showError(err.message),
    });
  }

  reloadConfig() {
    this.adminService.reloadConfiguration().subscribe({
      next: (res) => this.showMessage('Configuration rechargée'),
      error: (err) => this.showError(err.message),
    });
  }

  warmUp() {
    this.adminService.warmUpSystem().subscribe({
      next: (res) => this.showMessage('Système réchauffé'),
      error: (err) => this.showError(err.message),
    });
  }

  getSystemStatus() {
    this.adminService.getSystemStatus().subscribe({
      next: (res) => this.systemStatus.set(res),
      error: (err) => this.showError(err.message),
    });
  }

  enableMaintenance() {
    console.log('🔴 enableMaintenance() called');
    const message = this.maintenanceMessage.trim() || undefined;
    const durationSeconds = this.getTotalDurationSeconds() || undefined;
    
    this.adminService.toggleMaintenanceMode(true, message, durationSeconds).subscribe({
      next: (res) => {
        this.showMessage('🚧 Mode maintenance ACTIVÉ');
        this.maintenanceStatus.set(res);
      },
      error: (err) => this.showError(err.message),
    });
  }

  disableMaintenance() {
    console.log('🟢 disableMaintenance() called');
    
    this.adminService.toggleMaintenanceMode(false).subscribe({
      next: (res) => {
        this.showMessage('✅ Mode maintenance DÉSACTIVÉ');
        this.maintenanceStatus.set(res);
        this.maintenanceMessage = '';
        this.durationHours = 0;
        this.durationMinutes = 0;
      },
      error: (err) => this.showError(err.message),
    });
  }

  getMaintenanceStatus() {
    this.adminService.getMaintenanceStatus().subscribe({
      next: (res) => this.maintenanceStatus.set(res),
      error: (err) => this.showError(err.message),
    });
  }

  formatDuration(seconds: number | null): string {
    if (!seconds) return 'N/A';
    
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    
    if (hours > 0) {
      return `${hours}h ${minutes}m`;
    } else if (minutes > 0) {
      return `${minutes}m ${secs}s`;
    } else {
      return `${secs}s`;
    }
  }

  formatDate(isoDate: string | null): string {
    if (!isoDate) return 'N/A';
    
    const date = new Date(isoDate);
    return date.toLocaleString('fr-FR', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });
  }

  private showMessage(msg: string) {
    this.error.set(false);
    this.message.set(msg);
    setTimeout(() => this.message.set(null), 5000);
  }

  private showError(msg: string) {
    this.error.set(true);
    this.message.set(msg);
    setTimeout(() => this.message.set(null), 5000);
  }
}