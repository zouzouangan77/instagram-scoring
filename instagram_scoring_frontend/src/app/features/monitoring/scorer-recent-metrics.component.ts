import { Component, signal, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { MonitoringService } from '../../services/monitoring.service';

@Component({
  selector: 'app-scorer-recent-metrics',
  imports: [CommonModule],
  template: `
    <div class="recent-metrics">
      <div class="header">
        <h3 class="title">Exécutions récentes : {{ getScorerName() }}</h3>
        <button class="btn-refresh" (click)="loadRecent()" [disabled]="loading()">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" 
               class="w-4 h-4" [class.animate-spin]="loading()">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                  d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          Actualiser
        </button>
      </div>

      @if (loading()) {
        <div class="loading">
          <div class="spinner"></div>
          <p>Chargement des métriques...</p>
        </div>
      } @else if (error()) {
        <div class="error">
          <svg class="error-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                  d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <p>{{ error() }}</p>
        </div>
      } @else if (data()) {
        <div class="content">
          <!-- Stats récentes -->
          <div class="stats-grid">
            <div class="stat-card">
              <span class="stat-label">Moyenne</span>
              <span class="stat-value">{{ formatTime(data()?.recent_stats?.mean) }}</span>
            </div>
            <div class="stat-card">
              <span class="stat-label">Médiane</span>
              <span class="stat-value">{{ formatTime(data()?.recent_stats?.median) }}</span>
            </div>
            <div class="stat-card">
              <span class="stat-label">Min</span>
              <span class="stat-value text-green-600">{{ formatTime(data()?.recent_stats?.min) }}</span>
            </div>
            <div class="stat-card">
              <span class="stat-label">Max</span>
              <span class="stat-value text-red-600">{{ formatTime(data()?.recent_stats?.max) }}</span>
            </div>
            <div class="stat-card">
              <span class="stat-label">P95</span>
              <span class="stat-value">{{ formatTime(data()?.recent_stats?.p95) }}</span>
            </div>
            <div class="stat-card">
              <span class="stat-label">Exécutions</span>
              <span class="stat-value">{{ data()?.count || 0 }}</span>
            </div>
          </div>

          <!-- Graphique simplifié (barres horizontales) -->
          <div class="chart">
            <h4 class="chart-title">Historique des temps d'exécution</h4>
            <div class="chart-container">
              @for (execution of getChartData(); track $index) {
                <div class="chart-bar">
                  <div class="bar-fill" 
                       [style.width.%]="execution.percentage"
                       [class.bar-fast]="execution.isFast"
                       [class.bar-normal]="!execution.isFast && !execution.isSlow"
                       [class.bar-slow]="execution.isSlow">
                  </div>
                  <span class="bar-label">{{ formatTime(execution.time) }}</span>
                </div>
              }
            </div>
            <p class="chart-info">
              <svg class="info-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                      d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              Affichage des {{ Math.min(data()?.count || 0, 50) }} dernières exécutions
            </p>
          </div>

          <!-- Source des données -->
          <div class="footer">
            <span class="footer-badge">
              <svg class="badge-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                      d="M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2m-2-4h.01M17 16h.01" />
              </svg>
              Redis
            </span>
            <span class="footer-timestamp">{{ data()?.timestamp | date:'medium' }}</span>
          </div>
        </div>
      }
    </div>
  `,
  styles: `
    .recent-metrics { @apply bg-white rounded-xl p-6 shadow-md; }
    
    .header { @apply flex items-center justify-between mb-6; }
    .title { @apply text-lg font-bold text-slate-800; }
    .btn-refresh { 
      @apply flex items-center gap-2 px-3 py-1.5 text-sm bg-blue-600 text-white 
             rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50; 
    }

    .loading { @apply flex flex-col items-center justify-center py-12 text-slate-500; }
    .spinner { 
      @apply w-10 h-10 border-4 border-slate-200 border-t-blue-600 rounded-full 
             animate-spin mb-4; 
    }

    .error { 
      @apply flex flex-col items-center justify-center py-8 text-red-600 bg-red-50 
             rounded-lg; 
    }
    .error-icon { @apply w-10 h-10 mb-2; }

    .content { @apply space-y-6; }

    .stats-grid { @apply grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4; }
    .stat-card { 
      @apply bg-slate-50 rounded-lg p-4 flex flex-col items-center text-center; 
    }
    .stat-label { @apply text-xs font-medium text-slate-600 mb-1; }
    .stat-value { @apply text-lg font-bold text-slate-900; }

    .chart { @apply space-y-4; }
    .chart-title { @apply text-sm font-semibold text-slate-700; }
    .chart-container { @apply space-y-1 max-h-96 overflow-y-auto; }
    .chart-bar { 
      @apply relative h-6 bg-slate-100 rounded flex items-center px-2; 
    }
    .bar-fill { 
      @apply absolute left-0 top-0 h-full rounded transition-all duration-300; 
    }
    .bar-fast { @apply bg-green-500; }
    .bar-normal { @apply bg-blue-500; }
    .bar-slow { @apply bg-red-500; }
    .bar-label { 
      @apply relative z-10 text-xs font-medium text-slate-700 ml-2; 
    }
    .chart-info { 
      @apply flex items-center gap-2 text-xs text-slate-500 mt-2; 
    }
    .info-icon { @apply w-4 h-4; }

    .footer { 
      @apply flex items-center justify-between pt-4 border-t border-slate-200 
             text-sm text-slate-600; 
    }
    .footer-badge { 
      @apply flex items-center gap-1.5 px-2.5 py-1 bg-blue-50 text-blue-700 
             rounded-full font-medium; 
    }
    .badge-icon { @apply w-4 h-4; }
    .footer-timestamp { @apply text-slate-500; }
  `,
})
export class ScorerRecentMetricsComponent implements OnInit {
  private monitoringService = inject(MonitoringService);
  private route = inject(ActivatedRoute);

  // Signals pour stocker les données
  private _scorerName = signal<string>('');
  private _count = signal<number>(100);

  loading = signal(false);
  error = signal<string | null>(null);
  data = signal<any>(null);

  // Exposer Math pour le template
  Math = Math;

  // Getters pour accéder aux valeurs des signals
  getScorerName(): string {
    return this._scorerName();
  }

  getCount(): number {
    return this._count();
  }

  ngOnInit() {
    // ✅ Récupération du paramètre de route
    this.route.params.subscribe(params => {
      const scorerName = params['scorerName'];
      
      if (scorerName) {
        console.log('✅ Scorer reçu depuis la route:', scorerName);
        this._scorerName.set(scorerName);
        this.loadRecent();
      } else {
        console.error('❌ Aucun scorerName dans l\'URL');
        this.error.set('Nom du scorer manquant dans l\'URL');
      }
    });
  }

  loadRecent() {
    const scorerNameValue = this.getScorerName();
    
    if (!scorerNameValue) {
      this.error.set('Nom du scorer manquant');
      return;
    }

    console.log('🔄 Chargement des métriques pour:', scorerNameValue);
    
    this.loading.set(true);
    this.error.set(null);

    this.monitoringService
      .getRecentExecutions(scorerNameValue, this.getCount())
      .subscribe({
        next: (res) => {
          console.log('✅ Métriques chargées:', res);
          this.data.set(res);
          this.loading.set(false);
        },
        error: (err) => {
          console.error('❌ Erreur chargement métriques:', err);
          this.error.set(err.error?.detail || 'Erreur lors du chargement');
          this.loading.set(false);
        },
      });
  }

  formatTime(seconds?: number): string {
    if (seconds === undefined || seconds === null) return 'N/A';
    
    if (seconds < 0.001) {
      return `${(seconds * 1_000_000).toFixed(0)}µs`;
    } else if (seconds < 1) {
      return `${(seconds * 1000).toFixed(2)}ms`;
    } else {
      return `${seconds.toFixed(2)}s`;
    }
  }

  getChartData(): any[] {
    const executions = this.data()?.executions || [];
    if (executions.length === 0) return [];

    // Prendre les 50 dernières exécutions pour le graphique
    const recent = executions.slice(-50);
    
    const max = Math.max(...recent);
    const mean = this.data()?.recent_stats?.mean || 0;

    return recent.map((time: number) => {
      const percentage = max > 0 ? (time / max) * 100 : 0;
      const isFast = time < mean * 0.7;
      const isSlow = time > mean * 1.3;

      return {
        time,
        percentage,
        isFast,
        isSlow,
      };
    });
  }
}