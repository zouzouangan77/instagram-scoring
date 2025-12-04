import { Routes } from '@angular/router';
import { AuthGuard } from './guards/auth.guard';
import { GuestGuard } from './guards/guest.guard';
import { AdminGuard } from './guards/admin.guard'; 

export const routes: Routes = [
  // Routes publiques (sans guard)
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

  // Redirection par défaut
  {
    path: '',
    redirectTo: '/dashboard',
    pathMatch: 'full',
  },

  // Routes protégées (avec authGuard)
  {
    path: 'dashboard',
    loadComponent: () =>
      import('./features/dashboard/dashboard.component').then((m) => m.DashboardComponent),
    canActivate: [AuthGuard],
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
    canActivate: [AuthGuard],
    title: 'Scoring Individuel - Instagram Scoring',
  },
  {
    path: 'scoring/batch',
    loadComponent: () =>
      import('./features/scoring/batch-scoring.component').then((m) => m.BatchScoringComponent),
    canActivate: [AuthGuard],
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
    canActivate: [AuthGuard],
    title: 'Synthèse Individuelle - Instagram Scoring',
  },
  {
    path: 'synthesis/batch',
    loadComponent: () =>
      import('./features/synthesis/batch-synthesis.component').then(
        (m) => m.BatchSynthesisComponent
      ),
    canActivate: [AuthGuard],
    title: 'Synthèse Batch - Instagram Scoring',
  },
  {
    path: 'monitoring',
    loadComponent: () =>
      import('./features/monitoring/monitoring.component').then((m) => m.MonitoringComponent),
    canActivate: [AuthGuard],
    title: 'Monitoring - Instagram Scoring',
  },
  {
    path: 'admin',
    loadComponent: () =>
      import('./features/admin/admin.component').then((m) => m.AdminComponent),
    canActivate: [AuthGuard,AdminGuard],
    title: 'Administration - Instagram Scoring',
  },

  // Route 404
  {
    path: '**',
    redirectTo: '/dashboard',
  },
];