import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    redirectTo: '/dashboard',
    pathMatch: 'full',
  },
  {
    path: 'dashboard',
    loadComponent: () =>
      import('./features/dashboard/dashboard.component').then((m) => m.DashboardComponent),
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
    title: 'Scoring Individuel - Instagram Scoring',
  },
  {
    path: 'scoring/batch',
    loadComponent: () =>
      import('./features/scoring/batch-scoring.component').then((m) => m.BatchScoringComponent),
    title: 'Scoring Batch - Instagram Scoring',
  },
  {
    path: 'synthesis',
    redirectTo: 'synthesis/individual',
    pathMatch: 'full',
  },
  {
    path: 'synthesis/individual',  // ✅ Corrigé
    loadComponent: () =>
      import('./features/synthesis/individual-synthesis.component').then(
        (m) => m.IndividualSynthesisComponent
      ),
    title: 'Synthèse Individuelle - Instagram Scoring',
  },
  {
    path: 'synthesis/batch',  // ✅ Corrigé
    loadComponent: () =>
      import('./features/synthesis/batch-synthesis.component').then(
        (m) => m.BatchSynthesisComponent
      ),
    title: 'Synthèse Batch - Instagram Scoring',
  },
  {
    path: 'monitoring',
    loadComponent: () =>
      import('./features/monitoring/monitoring.component').then((m) => m.MonitoringComponent),
    title: 'Monitoring - Instagram Scoring',
  },
  {
    path: 'admin',
    loadComponent: () =>
      import('./features/admin/admin.component').then((m) => m.AdminComponent),
    title: 'Administration - Instagram Scoring',
  },
];