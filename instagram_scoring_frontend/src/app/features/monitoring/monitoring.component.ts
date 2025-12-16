import { Component, signal, inject, OnInit, OnDestroy, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MonitoringService } from '../../services/monitoring.service';
import { ScorersService } from '../../services/scorers.service';
import { Subscription } from 'rxjs';

@Component({
  selector: 'app-monitoring',
  imports: [CommonModule, RouterLink],  // ✅ Ajout de RouterLink
  template: `
    <div class="container">
      <div class="header">
        <h1 class="title">Monitoring & Métriques</h1>
        <button class="btn-refresh" (click)="refresh()" [disabled]="loading()">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5" [class.animate-spin]="loading()">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          Actualiser
        </button>
      </div>

      <!-- Health Status -->
      <div class="health-card" [class]="'health-' + (health()?.status || 'healthy')">
        <div class="health-icon">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        </div>
        <div>
          <h2 class="health-title">État du Système</h2>
          <p class="health-status">{{ health()?.status || 'healthy' }}</p>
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
          <p class="metric-value">{{ getTotalExecutions() }}</p>
          <p class="metric-label">Total d'exécutions</p>
        </div>

        <div class="metric-card">
          <h3 class="metric-title">Temps Moyen</h3>
          <p class="metric-value">{{ getAverageExecutionTime() }}</p>
          <p class="metric-label">Temps d'exécution</p>
        </div>

        <div class="metric-card">
          <h3 class="metric-title">Erreurs</h3>
          <p class="metric-value" [class.text-red-600]="getTotalErrors() > 0">{{ getTotalErrors() }}</p>
          <p class="metric-label">Total des erreurs</p>
        </div>
      </div>

      <!-- Configuration -->
      <div class="card">
        <h2 class="card-title">Configuration du Pipeline</h2>
        @if (metrics()?.configuration) {
          <div class="config-grid">
            <div class="config-item">
              <span class="config-label">Cache:</span>
              <span class="config-value" [class.text-green-600]="metrics().configuration.cache_enabled">
                {{ metrics().configuration.cache_enabled ? '✓ Activé' : '✗ Désactivé' }}
              </span>
            </div>
            <div class="config-item">
              <span class="config-label">Parallélisme:</span>
              <span class="config-value" [class.text-green-600]="metrics().configuration.parallel_enabled">
                {{ metrics().configuration.parallel_enabled ? '✓ Activé' : '✗ Désactivé' }}
              </span>
            </div>
            <div class="config-item">
              <span class="config-label">Workers:</span>
              <span class="config-value">{{ metrics().configuration.max_workers || 'N/A' }}</span>
            </div>
            <div class="config-item">
              <span class="config-label">Timeout:</span>
              <span class="config-value">{{ metrics().configuration.timeout_seconds || 'N/A' }}s</span>
            </div>
          </div>
        }
      </div>

      <!-- ✅ NOUVEAU : Scorers Performance avec liens cliquables -->
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Performance des Scorers</h2>
          <p class="card-subtitle">Cliquez sur un scorer pour voir ses métriques détaillées</p>
        </div>
        @if (getScorersMetrics().length > 0) {
          <div class="scorers-list">
            @for (scorer of getScorersMetrics(); track scorer.name) {
               @if (scorer.name !== 'pipeline') {
              <!-- ✅ Lien cliquable vers les métriques détaillées -->
              <a [routerLink]="['/systeme/metric', scorer.name]" class="scorer-item">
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
                  <span>Exécutions: {{ scorer.count }}</span>
                </div>
                <!-- ✅ Indicateur de lien -->
                <div class="scorer-action">
                  <span>Voir les métriques détaillées</span>
                  <svg class="arrow-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                          d="M13 7l5 5m0 0l-5 5m5-5H6" />
                  </svg>
                </div>
              </a>
            }
            }
          </div>
        } @else {
          <div class="empty-state">
            <svg class="empty-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                    d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
            </svg>
            <p class="empty-text">Aucune métrique disponible</p>
            <p class="empty-subtext">Effectuez des calculs de scoring pour voir les performances des scorers</p>
          </div>
        }
      </div>
    </div>
  `,
  styles: `
    .container { @apply space-y-6; }
    .header { @apply flex items-center justify-between mb-6; }
    .title { @apply text-3xl font-bold text-slate-800; }
    .btn-refresh { 
      @apply flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg 
             hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed; 
    }

    .health-card { @apply bg-white rounded-xl p-6 shadow-md flex items-start gap-6 border-l-4; }
    .health-healthy { @apply border-green-500; }
    .health-warning { @apply border-yellow-500; }
    .health-error { @apply border-red-500; }
    .health-icon { @apply w-12 h-12 rounded-full flex items-center justify-center text-white; }
    .health-healthy .health-icon { @apply bg-green-500; }
    .health-warning .health-icon { @apply bg-yellow-500; }
    .health-error .health-icon { @apply bg-red-500; }
    .health-title { @apply text-xl font-bold text-slate-800; }
    .health-status { @apply text-slate-600 mt-1 capitalize font-semibold; }
    .health-uptime { @apply text-sm text-slate-500 mt-2; }

    .metrics-grid { @apply grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6; }
    .metric-card { @apply bg-white rounded-xl p-6 shadow-md; }
    .metric-title { @apply text-sm font-medium text-slate-600 mb-2; }
    .metric-value { @apply text-3xl font-bold text-slate-900 mb-1; }
    .metric-label { @apply text-sm text-slate-500; }

    .card { @apply bg-white rounded-xl p-6 shadow-md; }
    .card-header { @apply mb-6; }
    .card-title { @apply text-xl font-bold text-slate-800; }
    .card-subtitle { @apply text-sm text-slate-600 mt-1; }
    
    .config-grid { @apply grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4; }
    .config-item { @apply flex flex-col gap-1; }
    .config-label { @apply text-sm font-medium text-slate-600; }
    .config-value { @apply text-base font-semibold text-slate-900; }
    
    .scorers-list { @apply space-y-4; }
    
    /* ✅ NOUVEAU : Styles pour les cartes cliquables */
    .scorer-item { 
      @apply p-4 bg-slate-50 rounded-lg cursor-pointer
             transition-all duration-300 hover:bg-blue-50 hover:shadow-md
             hover:scale-[1.02] border-2 border-transparent hover:border-blue-500
             block; 
    }
    
    .scorer-header { @apply flex items-center justify-between mb-2; }
    .scorer-name { @apply font-medium text-slate-800; }
    .scorer-time { @apply text-blue-600 font-semibold; }
    .scorer-bar { @apply w-full h-2 bg-slate-200 rounded-full overflow-hidden mb-2; }
    .scorer-fill { @apply h-full bg-blue-600 transition-all duration-300; }
    .scorer-stats { @apply flex gap-4 text-xs text-slate-600 mb-3; }
    
    /* ✅ NOUVEAU : Action pour indiquer que c'est cliquable */
    .scorer-action { 
      @apply flex items-center justify-between text-sm font-medium text-blue-600
             border-t border-slate-200 pt-3 mt-2; 
    }
    .arrow-icon { @apply w-4 h-4 transition-transform group-hover:translate-x-1; }
    .scorer-item:hover .arrow-icon { @apply translate-x-1; }
    
    .empty-state { @apply p-12 text-center; }
    .empty-icon { @apply w-16 h-16 mx-auto text-slate-300 mb-4; }
    .empty-text { @apply text-lg font-medium text-slate-600 mb-2; }
    .empty-subtext { @apply text-sm text-slate-500; }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MonitoringComponent implements OnInit, OnDestroy {
  private monitoringService = inject(MonitoringService);
  private scorersService = inject(ScorersService);

  loading = signal(false);
  health = signal<any>(null);
  metrics = signal<any>(null);
  scorersCount = signal(0);

  private subscriptions: Subscription[] = [];

  ngOnInit() {
    this.loadData();
  }

  ngOnDestroy() {
    this.subscriptions.forEach(sub => sub.unsubscribe());
  }

  refresh() {
    if (this.loading()) return;
    this.loadData();
  }

  private loadData() {
    this.subscriptions.forEach(sub => sub.unsubscribe());
    this.subscriptions = [];

    this.loading.set(true);

    const healthSub = this.monitoringService.healthCheck().subscribe({
      next: (res) => this.health.set(res),
      error: (err) => console.error('❌ Health check error:', err),
    });
    this.subscriptions.push(healthSub);

    const metricsSub = this.monitoringService.getPerformanceMetrics().subscribe({
      next: (res) => {
        this.metrics.set(res);
        this.loading.set(false);
      },
      error: (err) => {
        console.error('❌ Metrics error:', err);
        this.loading.set(false);
      },
    });
    this.subscriptions.push(metricsSub);

    const scorersSub = this.scorersService.listScorers().subscribe({
      next: (res) => this.scorersCount.set(res.total_scorers),
      error: (err) => console.error('❌ Scorers error:', err),
    });
    this.subscriptions.push(scorersSub);
  }

  formatUptime(seconds?: number): string {
    if (!seconds) return 'N/A';
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    return `${hours}h ${minutes}m`;
  }

  getTotalExecutions(): number {
    const m = this.metrics();
    if (!m?.execution_metrics) return 0;
    
    const entries = Object.values(m.execution_metrics);
    if (entries.length === 0) return 0;
    
    return entries.reduce((sum: number, stats: any) => {
      return sum + (stats?.count || 0);
    }, 0);
  }

  getAverageExecutionTime(): string {
    const m = this.metrics();
    if (!m?.execution_metrics) return '0.00s';
    
    const allStats = Object.values(m.execution_metrics) as any[];
    if (allStats.length === 0) return '0.00s';
    
    const totalMean = allStats.reduce((sum, stats) => sum + (stats?.mean || 0), 0);
    const avgMean = totalMean / allStats.length;
    
    return `${avgMean.toFixed(2)}s`;
  }

  getTotalErrors(): number {
    const m = this.metrics();
    if (!m?.error_metrics) return 0;
    
    const errors = Object.values(m.error_metrics);
    if (errors.length === 0) return 0;
    
    return errors.reduce((sum: number, val) => sum + (val as number), 0);
  }

  getScorersMetrics(): any[] {
    const m = this.metrics();
    
    console.log('📊 Metrics complets:', m);
    console.log('📊 execution_metrics:', m?.execution_metrics);
    
    if (!m?.execution_metrics) return [];

    const entries = Object.entries(m.execution_metrics);
    console.log('📊 Entries:', entries);
    
    if (entries.length === 0) return [];

    const metrics = entries.map(([name, stats]: [string, any]) => {
      console.log(`📊 Processing: ${name}`, stats);
      
      const meanMs = (stats.mean * 1000);
      const minMs = (stats.min * 1000);
      const maxMs = (stats.max * 1000);
      
      return {
        name: name.replace('_execution', ''),
        mean: meanMs.toFixed(2),
        min: minMs.toFixed(2),
        max: maxMs.toFixed(2),
        count: stats.count,
        percentage: maxMs > 0 ? Math.min((meanMs / maxMs) * 100, 100) : 0,
      };
    });

    console.log('📊 Final metrics:', metrics);
    return metrics.sort((a, b) => parseFloat(b.mean) - parseFloat(a.mean));
  }
}