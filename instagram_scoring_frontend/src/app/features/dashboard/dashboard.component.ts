import { Component, signal, OnInit, inject, ChangeDetectionStrategy} from '@angular/core';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser'; 
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MonitoringService } from '../../services/monitoring.service';
import { ScorersService } from '../../services/scorers.service';
import { DataService } from '../../services/data.service';

interface DashboardCard {
  title: string;
  value: string;
  change: string;
  trend: 'up' | 'down' | 'neutral';
  icon: SafeHtml;
  color: string;
}


@Component({
  selector: 'app-dashboard',
  imports: [CommonModule, RouterLink],
  template: `
    <div class="dashboard">
      <div class="dashboard-header">
        <h1 class="dashboard-title">Dashboard Instagram Scoring</h1>
        <p class="dashboard-subtitle">Vue d'ensemble des performances et statistiques</p>
      </div>

      <!-- Stats Cards -->
      <div class="stats-grid">
        @for (card of statsCards(); track card.title) {
          <div class="stat-card" [class]="'stat-card-' + card.color">
            <div class="stat-icon" [innerHTML]="card.icon"></div>
            <div class="stat-content">
              <p class="stat-label">{{ card.title }}</p>
              <h3 class="stat-value">{{ card.value }}</h3>
              <div class="stat-change" [class.positive]="card.trend === 'up'" [class.negative]="card.trend === 'down'">
                <span>{{ card.change }}</span>
              </div>
            </div>
          </div>
        }
      </div>

      <!-- Quick Actions -->
      <div class="quick-actions">
        <h2 class="section-title">Actions Rapides</h2>
        <div class="action-grid">
          <a routerLink="/scoring/individual" class="action-card">
            <div class="action-icon">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
              </svg>
            </div>
            <h3>Scoring Individuel</h3>
            <p>Calculer le score d'un utilisateur</p>
          </a>

          <a routerLink="/scoring/batch" class="action-card">
            <div class="action-icon">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
              </svg>
            </div>
            <h3>Scoring Batch</h3>
            <p>Calculer plusieurs scores</p>
          </a>

          <a routerLink="/synthesis" class="action-card">
            <div class="action-icon">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
            </div>
            <h3>Synthèse</h3>
            <p>Générer une synthèse</p>
          </a>

          <a routerLink="/monitoring" class="action-card">
            <div class="action-icon">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
            </div>
            <h3>Monitoring</h3>
            <p>Voir les métriques</p>
          </a>
        </div>
      </div>

      <!-- Recent Activity -->
      <div class="recent-activity">
        <h2 class="section-title">Activité Récente</h2>
        <div class="activity-list">
          @if (loading()) {
            <div class="loading">Chargement...</div>
          } @else {
            @for (activity of recentActivity(); track activity.id) {
              <div class="activity-item">
                <div class="activity-icon" [class]="'bg-' + activity.type">
                  <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                      d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <div class="activity-content">
                  <p class="activity-title">{{ activity.title }}</p>
                  <p class="activity-time">{{ activity.time }}</p>
                </div>
              </div>
            }
          }
        </div>
      </div>
    </div>
  `,
  styles: `
    .dashboard {
      @apply space-y-8;
    }

    .dashboard-header {
      @apply mb-8;
    }

    .dashboard-title {
      @apply text-3xl font-bold text-slate-800 mb-2;
    }

    .dashboard-subtitle {
      @apply text-slate-600;
    }

    .stats-grid {
      @apply grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6;
    }

    .stat-card {
      @apply bg-white rounded-xl p-6 shadow-md hover:shadow-lg transition-shadow duration-200
             flex items-start gap-4 border-l-4;
    }

    .stat-card-blue {
      @apply border-blue-500;
    }

    .stat-card-green {
      @apply border-green-500;
    }

    .stat-card-purple {
      @apply border-purple-500;
    }

    .stat-card-orange {
      @apply border-orange-500;
    }

    .stat-icon {
      @apply w-12 h-12 rounded-lg flex items-center justify-center text-white;
    }

    .stat-card-blue .stat-icon {
      @apply bg-gradient-to-br from-blue-500 to-blue-600;
    }

    .stat-card-green .stat-icon {
      @apply bg-gradient-to-br from-green-500 to-green-600;
    }

    .stat-card-purple .stat-icon {
      @apply bg-gradient-to-br from-purple-500 to-purple-600;
    }

    .stat-card-orange .stat-icon {
      @apply bg-gradient-to-br from-orange-500 to-orange-600;
    }

    .stat-content {
      @apply flex-1;
    }

    .stat-label {
      @apply text-sm text-slate-600 mb-1;
    }

    .stat-value {
      @apply text-2xl font-bold text-slate-800 mb-2;
    }

    .stat-change {
      @apply text-sm font-medium;
    }

    .stat-change.positive {
      @apply text-green-600;
    }

    .stat-change.negative {
      @apply text-red-600;
    }

    .section-title {
      @apply text-2xl font-bold text-slate-800 mb-6;
    }

    .action-grid {
      @apply grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6;
    }

    .action-card {
      @apply bg-white rounded-xl p-6 shadow-md hover:shadow-xl transition-all duration-200
             cursor-pointer border-2 border-transparent hover:border-blue-500
             flex flex-col items-center text-center;
    }

    .action-icon {
      @apply w-16 h-16 rounded-full bg-gradient-to-br from-blue-500 to-cyan-500
             flex items-center justify-center mb-4 text-white;
    }

    .action-icon svg {
      @apply w-8 h-8;
    }

    .action-card h3 {
      @apply text-lg font-semibold text-slate-800 mb-2;
    }

    .action-card p {
      @apply text-sm text-slate-600;
    }

    .recent-activity {
      @apply bg-white rounded-xl p-6 shadow-md;
    }

    .activity-list {
      @apply space-y-4;
    }

    .activity-item {
      @apply flex items-start gap-4 p-4 rounded-lg hover:bg-slate-50 transition-colors;
    }

    .activity-icon {
      @apply w-10 h-10 rounded-full flex items-center justify-center text-white;
    }

    .activity-icon.bg-success {
      @apply bg-green-500;
    }

    .activity-icon.bg-info {
      @apply bg-blue-500;
    }

    .activity-icon.bg-warning {
      @apply bg-orange-500;
    }

    .activity-icon svg {
      @apply w-5 h-5;
    }

    .activity-content {
      @apply flex-1;
    }

    .activity-title {
      @apply text-sm font-medium text-slate-800;
    }

    .activity-time {
      @apply text-xs text-slate-500 mt-1;
    }

    .loading {
      @apply text-center py-8 text-slate-600;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DashboardComponent implements OnInit {
  private monitoringService = inject(MonitoringService);
  private scorersService = inject(ScorersService);
  private dataService = inject(DataService);
  private sanitizer = inject(DomSanitizer);
  loading = signal(false);
  private createIcon(svg: string): SafeHtml {
    return this.sanitizer.bypassSecurityTrustHtml(svg);
  }
  statsCards = signal<DashboardCard[]>([
    {
      title: 'Total Utilisateurs',
      value: '0',
      change: '+0%',
      trend: 'neutral',
      icon: this.createIcon(`
        <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
            d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857
               M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857
               m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0
               2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
        </svg>
      `),
      color: 'blue',
    },
    {
      title: 'Scorers Actifs',
      value: '0',
      change: 'Tous actifs',
      trend: 'up',
      icon: this.createIcon(`
        <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
            d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
        </svg>
      `),
      color: 'green',
    },
    {
      title: 'Tâches en Cours',
      value: '0',
      change: 'En traitement',
      trend: 'neutral',
      icon: this.createIcon(`
        <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
            d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
      `),
      color: 'purple',
    },
    {
      title: 'Système',
      value: 'Healthy',
      change: 'Opérationnel',
      trend: 'up',
      icon: this.createIcon(`
        <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
            d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
      `),
      color: 'orange',
    },
  ]);

  recentActivity = signal([
    { id: 1, title: 'Scoring batch complété', time: 'Il y a 2 minutes', type: 'success' },
    { id: 2, title: 'Nouvelle synthèse générée', time: 'Il y a 15 minutes', type: 'info' },
    { id: 3, title: 'Cache optimisé', time: 'Il y a 1 heure', type: 'success' },
    { id: 4, title: 'Scorer rechargé', time: 'Il y a 3 heures', type: 'warning' },
  ]);

  ngOnInit() {
    this.loadDashboardData();
  }

  private loadDashboardData() {
    this.loading.set(true);

    this.scorersService.listScorers().subscribe({
      next: (response) => {
        const stats = this.statsCards();
        stats[1].value = response.total_scorers.toString();
        this.statsCards.set([...stats]);
      },
      error: (error) => console.error('Error loading scorers:', error),
    });

    this.monitoringService.healthCheck().subscribe({
      next: (response) => {
        const stats = this.statsCards();
        stats[3].value = response.status === 'healthy' ? 'Healthy' : 'Warning';
        stats[3].trend = response.status === 'healthy' ? 'up' : 'down';
        this.statsCards.set([...stats]);
        this.loading.set(false);
      },
      error: (error) => {
        console.error('Error loading health:', error);
        this.loading.set(false);
      },
    });
  }
}
