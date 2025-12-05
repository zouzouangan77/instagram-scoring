import { Routes } from '@angular/router';
import { AuthGuard } from './guards/auth.guard';
import { GuestGuard } from './guards/guest.guard';
import { AdminGuard } from './guards/admin.guard';
import { MaintenanceGuard } from './guards/maintenance.guard';

export const routes: Routes = [
  // ===== ROUTES PUBLIQUES (accessibles même en maintenance) =====
  {
    path: 'maintenance',
    loadComponent: () =>
      import('./components/maintenance/maintenance.component').then((m) => m.MaintenanceComponent),
    title: 'Maintenance - Instagram Scoring',
  },
  {
    path: 'login',
    loadComponent: () =>
      import('./components/login/login.component').then((m) => m.LoginComponent),
    canActivate: [GuestGuard],
    title: 'Connexion - Instagram Scoring',
  },
  {
    path: 'register',
    loadComponent: () =>
      import('./components/register/register.component').then((m) => m.RegisterComponent),
    canActivate: [GuestGuard],
    title: 'Inscription - Instagram Scoring',
  },

  // ===== ROUTES PROTÉGÉES (bloquées en maintenance sauf admin) =====
  {
    path: 'dashboard',
    loadComponent: () =>
      import('./features/dashboard/dashboard.component').then((m) => m.DashboardComponent),
    canActivate: [MaintenanceGuard, AuthGuard], 
    title: 'Dashboard - Instagram Scoring',
  },
  {
    path: 'scoring',
    redirectTo: 'scoring/individual',
    pathMatch: 'full',
  },
  {
    path: 'scoring/individual',
    loadComponent: () =>
      import('./features/scoring/individual-scoring.component').then(
        (m) => m.IndividualScoringComponent
      ),
    canActivate: [MaintenanceGuard, AuthGuard],
    title: 'Scoring Individuel - Instagram Scoring',
  },
  {
    path: 'scoring/batch',
    loadComponent: () =>
      import('./features/scoring/batch-scoring.component').then((m) => m.BatchScoringComponent),
    canActivate: [MaintenanceGuard, AuthGuard],
    title: 'Scoring Batch - Instagram Scoring',
  },
  {
    path: 'synthesis',
    redirectTo: 'synthesis/individual',
    pathMatch: 'full',
  },
  {
    path: 'synthesis/individual',
    loadComponent: () =>
      import('./features/synthesis/individual-synthesis.component').then(
        (m) => m.IndividualSynthesisComponent
      ),
    canActivate: [MaintenanceGuard, AuthGuard],
    title: 'Synthèse Individuelle - Instagram Scoring',
  },
  {
    path: 'synthesis/batch',
    loadComponent: () =>
      import('./features/synthesis/batch-synthesis.component').then(
        (m) => m.BatchSynthesisComponent
      ),
    canActivate: [MaintenanceGuard, AuthGuard],
    title: 'Synthèse Batch - Instagram Scoring',
  },
  {
    path: 'systeme',
    redirectTo: 'systeme/monitoring',
    pathMatch: 'full',
  },
  {
    path: 'systeme/monitoring',
    loadComponent: () =>
      import('./features/monitoring/monitoring.component').then((m) => m.MonitoringComponent),
    canActivate: [MaintenanceGuard, AuthGuard, AdminGuard],
    title: 'Monitoring - Instagram Scoring',
  },
  {
    path: 'systeme/metric',
    loadComponent: () =>
      import('./features/monitoring/scorer-recent-metrics.component').then((m) => m.ScorerRecentMetricsComponent),
    canActivate: [MaintenanceGuard, AuthGuard, AdminGuard],
    title: 'Metriques - Instagram Scoring',
  },
  {
    path: 'systeme/redis',
    loadComponent: () =>
      import('./features/monitoring/app-redis-health.component').then((m) => m.RedisHealthComponent),
    canActivate: [MaintenanceGuard, AuthGuard, AdminGuard],
    title: 'Redis - Instagram Scoring',
  },
  
  // ===== ADMIN (pas de MaintenanceGuard) =====
  {
    path: 'admin',
    loadComponent: () =>
      import('./features/admin/admin.component').then((m) => m.AdminComponent),
    canActivate: [MaintenanceGuard, AuthGuard, AdminGuard], 
    title: 'Administration - Instagram Scoring',
  },

  // ===== REDIRECTIONS =====
  {
    path: '',
    redirectTo: '/dashboard',
    pathMatch: 'full',
  },
  {
    path: '**',
    redirectTo: '/dashboard',
  },
];