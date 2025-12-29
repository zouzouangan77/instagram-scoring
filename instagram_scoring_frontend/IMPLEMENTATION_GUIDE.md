# Instagram Scoring Frontend - Guide d'Implémentation

## ✅ Ce qui a été généré

### 1. Models et Types TypeScript
- ✅ `src/app/models/api.models.ts` - Tous les types TypeScript générés depuis l'OpenAPI

### 2. Services API
- ✅ `src/app/services/api-base.service.ts` - Service de base pour les appels API
- ✅ `src/app/services/scoring.service.ts` - Service pour les opérations de scoring
- ✅ `src/app/services/scorers.service.ts` - Service pour la gestion des scorers
- ✅ `src/app/services/monitoring.service.ts` - Service pour le monitoring
- ✅ `src/app/services/admin.service.ts` - Service pour l'administration
- ✅ `src/app/services/data.service.ts` - Service pour l'accès aux données

### 3. Layout et Navigation
- ✅ `src/app/shared/layout/sidebar.component.ts` - Barre latérale de navigation
- ✅ `src/app/shared/layout/header.component.ts` - En-tête avec status système
- ✅ `src/app/app.ts` - Composant principal de l'application
- ✅ `src/app/app.html` - Template principal
- ✅ `src/app/app.css` - Styles du layout principal
- ✅ `src/app/app.routes.ts` - Configuration des routes
- ✅ `src/app/app.config.ts` - Configuration de l'application

### 4. Composants Features
- ✅ `src/app/features/dashboard/dashboard.component.ts` - Dashboard principal

## 📋 Composants à Créer

Pour compléter l'interface, vous devez créer les composants suivants :

### 1. Scoring Individuel (`src/app/features/scoring/individual-scoring.component.ts`)

```typescript
import { Component, signal, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormBuilder, FormGroup, Validators } from '@angular/forms';
import { ScoringService } from '../../services/scoring.service';
import { DataService } from '../../services/data.service';

@Component({
  selector: 'app-individual-scoring',
  imports: [CommonModule, FormsModule, ReactiveFormsModule],
  template: `
    <div class="scoring-container">
      <h1 class="page-title">Scoring Individuel</h1>

      <div class="form-card">
        <form [formGroup]="scoringForm" (ngSubmit)="onSubmit()">
          <div class="form-group">
            <label>User ID</label>
            <input type="text" formControlName="userId" class="form-input" placeholder="Entrez l'ID utilisateur">
          </div>

          <div class="form-group">
            <label>
              <input type="checkbox" formControlName="fetchPosts">
              Récupérer les posts automatiquement
            </label>
          </div>

          <button type="submit" class="btn-primary" [disabled]="loading()">
            {{ loading() ? 'Calcul en cours...' : 'Calculer le Score' }}
          </button>
        </form>
      </div>

      @if (result()) {
        <div class="result-card">
          <h2>Résultats</h2>
          <pre>{{ result() | json }}</pre>
        </div>
      }
    </div>
  `,
  styles: [`
    .scoring-container { @apply space-y-6; }
    .page-title { @apply text-3xl font-bold text-slate-800 mb-6; }
    .form-card { @apply bg-white rounded-xl p-6 shadow-md; }
    .form-group { @apply mb-4; }
    .form-group label { @apply block text-sm font-medium text-slate-700 mb-2; }
    .form-input { @apply w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent; }
    .btn-primary { @apply bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed; }
    .result-card { @apply bg-white rounded-xl p-6 shadow-md; }
  `],
  changeDetection: 0,
})
export class IndividualScoringComponent {
  private fb = inject(FormBuilder);
  private scoringService = inject(ScoringService);

  loading = signal(false);
  result = signal<any>(null);

  scoringForm: FormGroup;

  constructor() {
    this.scoringForm = this.fb.group({
      userId: ['', Validators.required],
      fetchPosts: [true],
    });
  }

  onSubmit() {
    if (this.scoringForm.valid) {
      this.loading.set(true);
      const { userId, fetchPosts } = this.scoringForm.value;

      this.scoringService.calculateScores({
        user_input: { user_id: userId, fetch_posts: fetchPosts },
      }).subscribe({
        next: (response) => {
          this.pollTaskStatus(response.task_id);
        },
        error: (error) => {
          console.error('Error:', error);
          this.loading.set(false);
        },
      });
    }
  }

  private pollTaskStatus(taskId: string) {
    const interval = setInterval(() => {
      this.scoringService.getTaskStatus(taskId).subscribe({
        next: (status) => {
          if (status.status === 'SUCCESS') {
            this.result.set(status.result);
            this.loading.set(false);
            clearInterval(interval);
          } else if (status.status === 'FAILURE') {
            this.loading.set(false);
            clearInterval(interval);
          }
        },
      });
    }, 2000);
  }
}
```

### 2. Scoring Batch (`src/app/features/scoring/batch-scoring.component.ts`)

Similaire à individual-scoring mais avec un formulaire pour plusieurs utilisateurs.

### 3. Synthèse (`src/app/features/synthesis/synthesis.component.ts`)

Composant pour générer et télécharger les synthèses d'évangélisation en Excel.

### 4. Monitoring (`src/app/features/monitoring/monitoring.component.ts`)

Dashboard de monitoring avec graphiques Chart.js pour visualiser les métriques.

### 5. Admin (`src/app/features/admin/admin.component.ts`)

Interface d'administration pour gérer le cache et la configuration.

## 🎨 Styles TailwindCSS

L'application utilise Tailwind CSS pour le styling. Tous les composants sont stylés avec des classes utility Tailwind.

### Classes communes utilisées:
- **Cards**: `bg-white rounded-xl p-6 shadow-md`
- **Boutons primaires**: `bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700`
- **Inputs**: `w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500`
- **Grilles**: `grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6`

## 📊 Intégration Chart.js

Pour ajouter des graphiques dans le monitoring:

```typescript
import { Chart, registerables } from 'chart.js';
Chart.register(...registerables);

// Dans le composant
private createChart(data: any) {
  new Chart('myChart', {
    type: 'line',
    data: {
      labels: data.labels,
      datasets: [{
        label: 'Métriques',
        data: data.values,
        borderColor: 'rgb(59, 130, 246)',
        tension: 0.1
      }]
    }
  });
}
```

## 🚀 Commandes de Démarrage

```bash
# Installer les dépendances
npm install

# Démarrer le serveur de développement
npm start

# Builder pour la production
npm run build
```

## 🔧 Configuration de l'API

L'URL de base de l'API est configurée dans `src/app/services/api-base.service.ts`:

```typescript
protected baseUrl = 'http://localhost:8000/api/instagram_scoring';
```

Modifiez cette valeur selon votre environnement.

## 📝 Prochaines Étapes

1. Créer les composants manquants listés ci-dessus
2. Ajouter les graphiques Chart.js dans le monitoring
3. Implémenter la gestion des erreurs et les notifications
4. Ajouter des loaders et des états de chargement
5. Implémenter la pagination pour les listes
6. Ajouter des tests unitaires
7. Optimiser les performances avec OnPush change detection

## 🎯 Fonctionnalités Implémentées

- ✅ Architecture modulaire avec lazy loading
- ✅ Services API complets pour tous les endpoints
- ✅ Layout responsive avec sidebar et header
- ✅ Dashboard avec statistiques en temps réel
- ✅ Système de navigation
- ✅ Types TypeScript complets
- ✅ Styling professionnel avec TailwindCSS
- ✅ Change Detection optimisée (OnPush)
- ✅ Signals Angular pour la réactivité

## 📚 Documentation API

Tous les endpoints disponibles sont documentés dans les services. Référez-vous aux fichiers de services pour voir les méthodes disponibles et leurs paramètres.

## 🤝 Support

Pour toute question ou problème, vérifiez:
1. La console du navigateur pour les erreurs
2. Les logs du serveur API
3. La connexion réseau vers l'API
