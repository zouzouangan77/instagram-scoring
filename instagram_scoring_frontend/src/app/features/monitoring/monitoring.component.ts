import { Component, signal, inject, OnInit, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MonitoringService } from '../../services/monitoring.service';
import { ScorersService } from '../../services/scorers.service';

@Component({
  selector: 'app-monitoring',
  imports: [CommonModule],
  template: `
    <div class="container">
      <div class="header">
        <h1 class="title">Monitoring & Métriques</h1>
        <button class="btn-refresh" (click)="refresh()">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5" [class.animate-spin]="loading()">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          Actualiser
        </button>
      </div>

      <!-- Health Status -->
      <div class="health-card" [class]="'health-' + health()?.status">
        <div class="health-icon">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        </div>
        <div>
          <h2 class="health-title">État du Système</h2>
          <p class="health-status">{{ health()?.status || 'Vérification...' }}</p>
          <p class="health-uptime">Uptime: {{ formatUptime(health()?.uptime_seconds) }}</p>
        </div>
      </div>

      <!-- Metrics Grid -->
      <div class="metrics-grid">
        <div class="metric-card">
          <h3 class="metric-title">Scorers</h3>
          <p class="metric-value">{{ scorersCount() }}</p>
          <p class="metric-label">Scorers actifs</p>
        </div>

        <div class="metric-card">
          <h3 class="metric-title">Exécutions</h3>
          <p class="metric-value">{{ metrics()?.execution_metrics?.pipeline?.count || 0 }}</p>
          <p class="metric-label">Total d'exécutions</p>
        </div>

        <div class="metric-card">
          <h3 class="metric-title">Temps Moyen</h3>
          <p class="metric-value">{{ (metrics()?.execution_metrics?.pipeline?.mean || 0).toFixed(2) }}s</p>
          <p class="metric-label">Temps d'exécution</p>
        </div>

        <div class="metric-card">
          <h3 class="metric-title">Erreurs</h3>
          <p class="metric-value text-red-600">{{ getTotalErrors() }}</p>
          <p class="metric-label">Total des erreurs</p>
        </div>
      </div>

      <!-- Scorers Performance -->
      <div class="card">
        <h2 class="card-title">Performance des Scorers</h2>
        <div class="scorers-list">
          @for (scorer of getScorersMetrics(); track scorer.name) {
            <div class="scorer-item">
              <div class="scorer-header">
                <span class="scorer-name">{{ scorer.name }}</span>
                <span class="scorer-time">{{ scorer.mean }}ms</span>
              </div>
              <div class="scorer-bar">
                <div class="scorer-fill" [style.width.%]="scorer.percentage"></div>
              </div>
              <div class="scorer-stats">
                <span>Min: {{ scorer.min }}ms</span>
                <span>Max: {{ scorer.max }}ms</span>
                <span>Count: {{ scorer.count }}</span>
              </div>
            </div>
          }
        </div>
      </div>
    </div>
  `,
  styles: `
    .container { @apply space-y-6; }
    .header { @apply flex items-center justify-between mb-6; }
    .title { @apply text-3xl font-bold text-slate-800; }
    .btn-refresh { @apply flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700; }

    .health-card { @apply bg-white rounded-xl p-6 shadow-md flex items-start gap-6 border-l-4; }
    .health-healthy { @apply border-green-500; }
    .health-warning { @apply border-yellow-500; }
    .health-error { @apply border-red-500; }
    .health-icon { @apply w-12 h-12 rounded-full flex items-center justify-center text-white; }
    .health-healthy .health-icon { @apply bg-green-500; }
    .health-warning .health-icon { @apply bg-yellow-500; }
    .health-error .health-icon { @apply bg-red-500; }
    .health-title { @apply text-xl font-bold text-slate-800; }
    .health-status { @apply text-slate-600 mt-1 capitalize; }
    .health-uptime { @apply text-sm text-slate-500 mt-2; }

    .metrics-grid { @apply grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6; }
    .metric-card { @apply bg-white rounded-xl p-6 shadow-md; }
    .metric-title { @apply text-sm font-medium text-slate-600 mb-2; }
    .metric-value { @apply text-3xl font-bold text-slate-900 mb-1; }
    .metric-label { @apply text-sm text-slate-500; }

    .card { @apply bg-white rounded-xl p-6 shadow-md; }
    .card-title { @apply text-xl font-bold text-slate-800 mb-6; }
    .scorers-list { @apply space-y-4; }
    .scorer-item { @apply p-4 bg-slate-50 rounded-lg; }
    .scorer-header { @apply flex items-center justify-between mb-2; }
    .scorer-name { @apply font-medium text-slate-800; }
    .scorer-time { @apply text-blue-600 font-semibold; }
    .scorer-bar { @apply w-full h-2 bg-slate-200 rounded-full overflow-hidden mb-2; }
    .scorer-fill { @apply h-full bg-blue-600 transition-all duration-300; }
    .scorer-stats { @apply flex gap-4 text-xs text-slate-600; }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MonitoringComponent implements OnInit {
  private monitoringService = inject(MonitoringService);
  private scorersService = inject(ScorersService);

  loading = signal(false);
  health = signal<any>(null);
  metrics = signal<any>(null);
  scorersCount = signal(0);

  ngOnInit() {
    this.loadData();
  }

  refresh() {
    this.loadData();
  }

  private loadData() {
    this.loading.set(true);

    this.monitoringService.healthCheck().subscribe({
      next: (res) => this.health.set(res),
      error: (err) => console.error(err),
    });

    this.monitoringService.getPerformanceMetrics().subscribe({
      next: (res) => {
        this.metrics.set(res);
        this.loading.set(false);
      },
      error: (err) => {
        console.error(err);
        this.loading.set(false);
      },
    });

    this.scorersService.listScorers().subscribe({
      next: (res) => this.scorersCount.set(res.total_scorers),
      error: (err) => console.error(err),
    });
  }

  formatUptime(seconds?: number): string {
    if (!seconds) return 'N/A';
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    return `${hours}h ${minutes}m`;
  }

  getTotalErrors(): number {
    const m = this.metrics();
    if (!m?.error_metrics) return 0;
    return Object.values(m.error_metrics).reduce((sum: number, val) => sum + (val as number), 0);
  }

  getScorersMetrics(): any[] {
    const m = this.metrics();
    if (!m?.execution_metrics) return [];

    const metrics = Object.entries(m.execution_metrics)
      .filter(([key]) => key !== 'pipeline')
      .map(([name, stats]: [string, any]) => ({
        name,
        mean: stats.mean.toFixed(2),
        min: stats.min.toFixed(2),
        max: stats.max.toFixed(2),
        count: stats.count,
        percentage: Math.min((stats.mean / stats.max) * 100, 100),
      }));

    return metrics.sort((a, b) => parseFloat(b.mean) - parseFloat(a.mean));
  }
}
