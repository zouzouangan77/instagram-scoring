import { Component, signal, inject, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormBuilder, FormGroup, Validators } from '@angular/forms';
import { ScoringService } from '../../services/scoring.service';

@Component({
  selector: 'app-individual-scoring',
  imports: [CommonModule, FormsModule, ReactiveFormsModule],
  template: `
    <div class="scoring-container">
      <div class="page-header">
        <h1 class="page-title">Scoring Individuel</h1>
        <p class="page-subtitle">Calculez le score d'un utilisateur Instagram, les resultats sont sur 100</p>
      </div>

      <div class="form-card">
        <form [formGroup]="scoringForm" (ngSubmit)="onSubmit()">
          <div class="form-group">
            <label class="form-label">User ID Instagram</label>
            <input
              type="text"
              formControlName="userId"
              class="form-input"
              placeholder="Ex: john_doe"
            >
            @if (scoringForm.get('userId')?.invalid && scoringForm.get('userId')?.touched) {
              <p class="form-error">L'ID utilisateur est requis</p>
            }
          </div>

          <div class="form-group">
            <label class="form-label">Ville cible</label>
            <select formControlName="targetCity" class="form-select">
              @for (city of cities; track city.value) {
                <option [value]="city.value">{{ city.label }}</option>
              }
            </select>
            <p class="form-hint">La ville utilisée pour le calcul du score géographique</p>
          </div>

          <div class="form-group">
            <label class="checkbox-label">
              <input type="checkbox" formControlName="fetchPosts" class="checkbox-input">
              <span>Récupérer automatiquement les posts depuis la base de données</span>
            </label>
          </div>

          <div class="form-actions">
            <button type="submit" class="btn-primary" [disabled]="loading() || scoringForm.invalid">
              @if (loading()) {
                <svg class="spinner" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                Calcul en cours...
              } @else {
                <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                </svg>
                Calculer le Score
              }
            </button>
          </div>
        </form>
      </div>

      @if (taskId()) {
        <div class="status-card">
          <div class="status-header">
            <h3>Statut de la Tâche</h3>
            <span class="task-id">ID: {{ taskId() }}</span>
          </div>
          <div class="status-content">
            <div class="status-badge" [class]="'status-' + taskStatus()">
              {{ taskStatus() }}
            </div>
            @if (progress()) {
              <div class="progress-bar">
                <div class="progress-fill" [style.width.%]="progress()"></div>
              </div>
            }
          </div>
        </div>
      }

      <div class="city-badge">
        <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
        </svg>
        <span>Ville cible: {{ selectedCity() }}</span>
      </div>

      @if (result()) {
        <div class="result-card">
          <h2 class="result-title">Résultats du Scoring</h2>
          <div class="scores-grid">
            @for (score of getScoresArray(); track score.name) {
              <div class="score-item">
                <div class="score-header">
                  <span class="score-name">{{ score.name }}</span>
                  <span class="score-value">{{ score.value * 100 | number:'1.2-2' }}</span>
                </div>
                <div class="score-bar">
                  <div class="score-fill" [style.width.%]="score.value * 100" [class]="getScoreColor(score.value)"></div>
                </div>
              </div>
            }
          </div>
        </div>
      }

      @if (error()) {
        <div class="error-card">
          <svg class="error-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <div class="error-content">
            <h3 class="error-title">Erreur</h3>
            <div class="error-message" [innerHTML]="formatErrorMessage(error())"></div>
          </div>
        </div>
      }
    </div>
  `,
  styles: `
    .scoring-container { @apply space-y-6; }
    .page-header { @apply mb-6; }
    .page-title { @apply text-3xl font-bold text-slate-800; }
    .page-subtitle { @apply text-slate-600 mt-2; }

    .form-card { @apply bg-white rounded-xl p-8 shadow-md; }
    .form-group { @apply mb-6; }
    .form-label { @apply block text-sm font-medium text-slate-700 mb-2; }
    .form-input {
      @apply w-full px-4 py-3 border border-slate-300 rounded-lg
             focus:ring-2 focus:ring-blue-500 focus:border-transparent
             transition-colors;
    }
    .form-error { @apply text-sm text-red-600 mt-1; }
    .form-input, .form-select {  
      @apply w-full px-4 py-3 border border-slate-300 rounded-lg
            focus:ring-2 focus:ring-blue-500 focus:border-transparent
            transition-colors;
    }
    .form-hint { @apply text-xs text-slate-500 mt-1; }  

    .checkbox-label { @apply flex items-center gap-3 cursor-pointer; }
    .checkbox-input { @apply w-5 h-5 text-blue-600 border-slate-300 rounded focus:ring-2 focus:ring-blue-500; }

    .form-actions { @apply flex gap-4 mt-8; }
    .btn-primary {
      @apply bg-gradient-to-r from-blue-600 to-cyan-600 text-white px-8 py-3 rounded-lg
             hover:from-blue-700 hover:to-cyan-700 disabled:opacity-50 disabled:cursor-not-allowed
             transition-all shadow-lg hover:shadow-xl flex items-center gap-2 font-medium;
    }

    .spinner { @apply animate-spin h-5 w-5; }

    .status-card { @apply bg-white rounded-xl p-6 shadow-md; }
    .status-header { @apply flex items-center justify-between mb-4; }
    .task-id { @apply text-sm text-slate-500 font-mono; }
    .status-content { @apply space-y-4; }
    .status-badge { @apply inline-block px-4 py-2 rounded-full text-sm font-medium; }
    .status-PENDING { @apply bg-yellow-100 text-yellow-800; }
    .status-STARTED { @apply bg-blue-100 text-blue-800; }
    .status-SUCCESS { @apply bg-green-100 text-green-800; }
    .status-FAILURE { @apply bg-red-100 text-red-800; }

    .progress-bar { @apply w-full h-2 bg-slate-200 rounded-full overflow-hidden; }
    .progress-fill { @apply h-full bg-blue-600 transition-all duration-300; }

    .result-card { @apply bg-white rounded-xl p-8 shadow-md; }
    .result-title { @apply text-2xl font-bold text-slate-800 mb-6; }
    .city-badge { 
      @apply flex items-center gap-2 px-4 py-2 bg-blue-50 text-blue-700 rounded-lg mb-6 w-fit font-medium;
    }
    .scores-grid { @apply grid grid-cols-1 md:grid-cols-2 gap-6; }
    .score-item { @apply p-4 bg-slate-50 rounded-lg; }
    .score-header { @apply flex items-center justify-between mb-2; }
    .score-name { @apply text-sm font-medium text-slate-700; }
    .score-value { @apply text-xl font-bold text-slate-900; }
    .score-bar { @apply w-full h-3 bg-slate-200 rounded-full overflow-hidden; }
    .score-fill { @apply h-full transition-all duration-500; }
    .score-low { @apply bg-red-500; }
    .score-medium { @apply bg-yellow-500; }
    .score-high { @apply bg-green-500; }

    .error-card { @apply bg-red-50 border border-red-200 rounded-xl p-6 flex items-start gap-4; }
    .error-icon { @apply w-6 h-6 text-red-600 flex-shrink-0; }
    .error-content { @apply flex-1; }
    .error-title { @apply font-semibold text-red-800 mb-1; }
    .error-message { @apply text-sm text-red-700 whitespace-pre-line; }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class IndividualScoringComponent {
  private fb = inject(FormBuilder);
  private scoringService = inject(ScoringService);
  selectedCity = signal<string>('Rouen');
  loading = signal(false);
  taskId = signal<string | null>(null);
  taskStatus = signal<string>('PENDING');
  progress = signal<number | null>(null);
  result = signal<any>(null);
  error = signal<string | null>(null);

  cities = [
    { value: 'rouen', label: 'Rouen' },
    { value: 'toulouse', label: 'Toulouse' },
    { value: 'le_havre', label: 'Le Havre' },
  ];

  scoringForm: FormGroup;
  private pollingInterval: any;

  constructor() {
    this.scoringForm = this.fb.group({
      userId: ['', Validators.required],
      fetchPosts: [true],
      targetCity: ['rouen'], 
    });
  }

  onSubmit() {
    if (this.scoringForm.valid) {
      this.loading.set(true);
      this.error.set(null);
      this.result.set(null);

      const { userId, fetchPosts, targetCity } = this.scoringForm.value;
      const selectedCityObj = this.cities.find(c => c.value === targetCity);
      this.selectedCity.set(selectedCityObj?.label || 'Rouen');

      this.scoringService.calculateScores({
      user_input: { user_id: userId, fetch_posts: fetchPosts },
      }, targetCity).subscribe({
        next: (response) => {
          this.taskId.set(response.task_id);
          this.pollTaskStatus(response.task_id);
        },
        error: (error) => {
            if (error.status === 404 && error.error?.error?.message?.error_code === 'USER_NOT_FOUND') {
            const errorData = error.error.error.message;
            this.error.set(
              `⚠️ Utilisateur introuvable\n\n${errorData.message}\n\n💡 ${errorData.suggestion}`
            );
          } else {
            // Erreur générique - essayer plusieurs chemins possibles
            const errorMsg = 
              error?.error?.error?.message?.message ||  // Structure wrappée
              error?.error?.message ||                   // Structure simple
              error?.error?.detail ||                    // FastAPI classique
              error?.message ||                          // Erreur HTTP Angular
              'Erreur inconnue';
            this.error.set('Erreur lors du lancement du calcul: ' + errorMsg);
          }
          
          this.loading.set(false);
        },
      });
    }
  }

  private pollTaskStatus(taskId: string) {
    this.pollingInterval = setInterval(() => {
      this.scoringService.getTaskStatus(taskId).subscribe({
        next: (status) => {
          this.taskStatus.set(status.status);

          if (status.progress !== undefined) {
            this.progress.set(status.progress);
          }

          if (status.status === 'SUCCESS') {
            this.result.set(status.result);
            this.loading.set(false);
            clearInterval(this.pollingInterval);
          } else if (status.status === 'FAILURE') {
            this.error.set(status.error || 'Le calcul a échoué');
            this.loading.set(false);
            clearInterval(this.pollingInterval);
          }
        },
        error: (error) => {
          this.error.set('Erreur lors de la vérification du statut: ' + error.message);
          this.loading.set(false);
          clearInterval(this.pollingInterval);
        },
      });
    }, 2000);
  }

  getScoresArray(): { name: string; value: number }[] {
    const res = this.result();
    if (!res || !res.scores) return [];

    return Object.entries(res.scores).map(([name, value]) => ({
      name,
      value: value as number,
    }));
  }

  getScoreColor(value: number): string {
    if (value < 3) return 'score-low';
    if (value < 7) return 'score-medium';
    return 'score-high';
  }

  formatErrorMessage(message: string | null): string {
  // Convertir les \n en <br> pour l'affichage HTML
    if (!message) return '';
    return message.replace(/\n/g, '<br>');
  }

  ngOnDestroy() {
    if (this.pollingInterval) {
      clearInterval(this.pollingInterval);
    }
  }
}
