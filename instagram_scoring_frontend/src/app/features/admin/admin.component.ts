import { Component, signal, inject, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AdminService } from '../../services/admin.service';

@Component({
  selector: 'app-admin',
  imports: [CommonModule],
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
             hover:bg-slate-200 transition-colors font-medium;
    }
    .stats, .status-grid { @apply mt-4 p-4 bg-slate-50 rounded-lg; }
    .status-pre { @apply text-xs overflow-auto; }
    .alert { @apply fixed bottom-6 right-6 px-6 py-4 rounded-lg shadow-lg; }
    .alert-success { @apply bg-green-100 text-green-800 border border-green-200; }
    .alert-error { @apply bg-red-100 text-red-800 border border-red-200; }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminComponent {
  private adminService = inject(AdminService);

  cacheStats = signal<any>(null);
  systemStatus = signal<any>(null);
  message = signal<string | null>(null);
  error = signal(false);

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
