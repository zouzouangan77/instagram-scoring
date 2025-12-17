import { Component, signal, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MonitoringService } from '../../services/monitoring.service';

@Component({
  selector: 'app-redis-health',
  imports: [CommonModule],
  template: `
    <div class="redis-health">
      <div class="header">
        <div class="title-group">
          <svg class="redis-logo" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                  d="M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2m-2-4h.01M17 16h.01" />
          </svg>
          <h2 class="title">Redis MetricsManager</h2>
        </div>
        <button class="btn-refresh" (click)="checkHealth()" [disabled]="loading()">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" 
               class="w-4 h-4" [class.animate-spin]="loading()">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                  d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          Vérifier
        </button>
      </div>

      @if (loading()) {
        <div class="loading">
          <div class="spinner"></div>
          <p>Vérification de Redis...</p>
        </div>
      } @else if (error()) {
        <div class="error-card">
          <svg class="error-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                  d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <div>
            <h3 class="error-title">Erreur de connexion Redis</h3>
            <p class="error-message">{{ error() }}</p>
          </div>
        </div>
      } @else if (health()) {
        <div class="content">
          <!-- Status principal -->
          <div class="status-card" [class.status-healthy]="health()?.healthy" 
               [class.status-unhealthy]="!health()?.healthy">
            <div class="status-icon">
              @if (health()?.healthy) {
                <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                        d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              } @else {
                <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                        d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              }
            </div>
            <div>
              <h3 class="status-title">
                {{ health()?.healthy ? 'Redis Connecté' : 'Redis Déconnecté' }}
              </h3>
              <p class="status-subtitle">MetricsManager DB 3</p>
            </div>
          </div>

          <!-- Métriques Redis -->
          @if (health()?.healthy) {
            <div class="metrics-grid">
              <!-- Buffer local -->
              @if (health()?.buffer_size !== undefined) {
                <div class="metric-card">
                  <svg class="metric-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                          d="M4 7v10c0 2.21 3.582 4 8 4s8-1.79 8-4V7M4 7c0 2.21 3.582 4 8 4s8-1.79 8-4M4 7c0-2.21 3.582-4 8-4s8 1.79 8 4" />
                  </svg>
                  <div>
                    <p class="metric-label">Buffer Local</p>
                    <p class="metric-value">{{ health()?.buffer_size || 0 }}</p>
                    <p class="metric-desc">Métriques en attente</p>
                  </div>
                </div>
              }

              <!-- Métriques stockées -->
              @if (health()?.metrics_count) {
                <div class="metric-card">
                  <svg class="metric-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                          d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                  </svg>
                  <div>
                    <p class="metric-label">Métriques Redis</p>
                    <p class="metric-value">{{ health()?.metrics_count?.total || 0 }}</p>
                    <p class="metric-desc">
                      {{ health()?.metrics_count?.execution || 0 }} exec · 
                      {{ health()?.metrics_count?.errors || 0 }} errors
                    </p>
                  </div>
                </div>
              }
            </div>

            <!-- Info détaillées -->
            <div class="details-grid">
              <div class="detail-item">
                <span class="detail-label">Timestamp</span>
                <span class="detail-value">{{ health()?.timestamp | date:'medium' }}</span>
              </div>
              
              @if (health()?.redis_version) {
                <div class="detail-item">
                  <span class="detail-label">Version Redis</span>
                  <span class="detail-value">{{ health()?.redis_version }}</span>
                </div>
              }
              
              @if (health()?.uptime_seconds) {
                <div class="detail-item">
                  <span class="detail-label">Uptime Redis</span>
                  <span class="detail-value">{{ formatUptime(health()?.uptime_seconds) }}</span>
                </div>
              }
              
              @if (health()?.used_memory_human) {
                <div class="detail-item">
                  <span class="detail-label">Mémoire utilisée</span>
                  <span class="detail-value">{{ health()?.used_memory_human }}</span>
                </div>
              }
            </div>

            <!-- Avantages Redis -->
            <div class="benefits">
              <h4 class="benefits-title">✅ Avantages des métriques Redis</h4>
              <ul class="benefits-list">
                <li>
                  <svg class="benefit-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                          d="M5 13l4 4L19 7" />
                  </svg>
                  Métriques <strong>persistantes</strong> (survivent aux redémarrages)
                </li>
                <li>
                  <svg class="benefit-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                          d="M5 13l4 4L19 7" />
                  </svg>
                  Métriques <strong>partagées</strong> entre tous les workers Celery
                </li>
                <li>
                  <svg class="benefit-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                          d="M5 13l4 4L19 7" />
                  </svg>
                  Historique des <strong>10,000 dernières exécutions</strong>
                </li>
                <li>
                  <svg class="benefit-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                          d="M5 13l4 4L19 7" />
                  </svg>
                  TTL automatique de <strong>7 jours</strong>
                </li>
              </ul>
            </div>
          }
        </div>
      }
    </div>
  `,
  styles: `
    .redis-health { @apply bg-white rounded-xl p-6 shadow-md; }
    
    .header { @apply flex items-center justify-between mb-6; }
    .title-group { @apply flex items-center gap-3; }
    .redis-logo { @apply w-8 h-8 text-red-600; }
    .title { @apply text-xl font-bold text-slate-800; }
    .btn-refresh { 
      @apply flex items-center gap-2 px-3 py-1.5 text-sm bg-red-600 text-white 
             rounded-lg hover:bg-red-700 transition-colors disabled:opacity-50; 
    }

    .loading { @apply flex flex-col items-center justify-center py-12 text-slate-500; }
    .spinner { 
      @apply w-10 h-10 border-4 border-slate-200 border-t-red-600 rounded-full 
             animate-spin mb-4; 
    }

    .error-card { 
      @apply flex items-start gap-4 p-4 bg-red-50 border border-red-200 
             rounded-lg text-red-800; 
    }
    .error-icon { @apply w-6 h-6 flex-shrink-0; }
    .error-title { @apply font-semibold mb-1; }
    .error-message { @apply text-sm; }

    .content { @apply space-y-6; }

    .status-card { 
      @apply flex items-center gap-4 p-6 rounded-lg border-2 transition-colors; 
    }
    .status-healthy { @apply bg-green-50 border-green-500; }
    .status-unhealthy { @apply bg-red-50 border-red-500; }
    .status-icon { @apply w-12 h-12 flex items-center justify-center rounded-full; }
    .status-healthy .status-icon { @apply bg-green-500 text-white; }
    .status-unhealthy .status-icon { @apply bg-red-500 text-white; }
    .status-title { @apply text-lg font-bold text-slate-800; }
    .status-subtitle { @apply text-sm text-slate-600; }

    .metrics-grid { @apply grid grid-cols-1 md:grid-cols-2 gap-4; }
    .metric-card { @apply flex items-start gap-4 p-4 bg-slate-50 rounded-lg; }
    .metric-icon { @apply w-8 h-8 text-blue-600 flex-shrink-0; }
    .metric-label { @apply text-xs font-medium text-slate-600; }
    .metric-value { @apply text-2xl font-bold text-slate-900 my-1; }
    .metric-desc { @apply text-xs text-slate-500; }

    .details-grid { @apply grid grid-cols-1 md:grid-cols-2 gap-4; }
    .detail-item { @apply flex flex-col gap-1 p-3 bg-slate-50 rounded-lg; }
    .detail-label { @apply text-xs font-medium text-slate-600; }
    .detail-value { @apply text-sm font-semibold text-slate-900; }

    .benefits { @apply p-4 bg-blue-50 rounded-lg; }
    .benefits-title { @apply text-sm font-bold text-blue-900 mb-3; }
    .benefits-list { @apply space-y-2; }
    .benefits-list li { @apply flex items-start gap-2 text-sm text-blue-800; }
    .benefit-icon { @apply w-5 h-5 text-blue-600 flex-shrink-0; }
  `,
})
export class RedisHealthComponent implements OnInit {
  private monitoringService = inject(MonitoringService);

  loading = signal(false);
  error = signal<string | null>(null);
  health = signal<any>(null);

  ngOnInit() {
    this.checkHealth();
  }

  checkHealth() {
    // ✅ Empêcher les appels multiples simultanés
    if (this.loading()) return;
    
    this.loading.set(true);
    this.error.set(null);

    this.monitoringService.redisHealthCheck().subscribe({
      next: (res) => {
        this.health.set(res);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail || 'Erreur lors de la vérification Redis');
        this.loading.set(false);
      },
    });
  }

  formatUptime(seconds: number): string {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    
    if (days > 0) return `${days}j ${hours}h`;
    if (hours > 0) return `${hours}h ${minutes}m`;
    return `${minutes}m`;
  }
}