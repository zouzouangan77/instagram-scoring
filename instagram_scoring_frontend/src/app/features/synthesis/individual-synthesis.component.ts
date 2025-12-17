import { Component, signal, inject, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormBuilder, FormGroup, Validators } from '@angular/forms';
import { ScoringService } from '../../services/scoring.service';
import { IndividualSynthesisRequest, UserDataInput } from '../../models/api.models';

@Component({
  selector: 'app-individual-synthesis',
  imports: [CommonModule, FormsModule, ReactiveFormsModule],
  template: `
    <div class="scoring-container">
      <div class="page-header">
        <h2 class="page-title">Synthèse Individuelle</h2>
        <p class="page-subtitle">Générer une synthèse d'évangélisation pour un utilisateur</p>
      </div>

      <div class="form-card">
        <form [formGroup]="synthesisForm" (ngSubmit)="onSubmit()">
          <div class="form-group">
            <label class="form-label">User ID Instagram</label>
            <input type="text" formControlName="userId" class="form-input" placeholder="08sammgouan">
            @if (synthesisForm.get('userId')?.invalid && synthesisForm.get('userId')?.touched) {
              <p class="form-error">L'ID utilisateur est requis</p>
            }
          </div>

          <div class="form-group">
            <label class="form-label">Ville cible</label>
            <select formControlName="targetCity" class="form-input">
              <option value="rouen">Rouen</option>
              <option value="le_havre">Le Havre</option>
              <option value="toulouse">Toulouse</option>
            </select>
          </div>

          <div class="form-actions">
            <button type="submit" class="btn-primary" [disabled]="loading() || synthesisForm.invalid">
              @if (loading()) {
                <svg class="spinner" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                Calcul en cours...
              } @else {
                Lancer la Synthèse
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
            <div class="status-badge" [class]="'status-' + taskStatus()">{{ taskStatus() }}</div>
          </div>
        </div>
      }

      @if (result()) {
        <div class="result-card">
          <div class="result-header">
            <div>
              <h3 class="result-title">{{ result().username || result().user_id }}</h3>
              <p class="result-subtitle">{{ result().user_id }}</p>
            </div>
            <span class="profile-badge">{{ result().profile_type }}</span>
          </div>

          <!-- Score Global -->
          <div class="overall-score">
            <span class="overall-label">Score Global</span>
            <span class="overall-value">{{ (result().overall_score * 100) | number:'1.0-0' }}%</span>
          </div>

          <!-- ✅ AJOUTER : Affichage de la ville cible -->
          <div class="city-badge">
            <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            <span>Ville cible: {{ selectedCity() }}</span>
          </div>

          <!-- Métriques principales -->
          <div class="metrics-grid">
            <!-- Réceptivité -->
            @if (result().receptivity) {
              <div class="metric-card">
                <div class="metric-header">
                  <span class="metric-icon">🙏</span>
                  <span class="metric-name">Réceptivité</span>
                </div>
                <div class="metric-score" [class]="'level-' + getLevelClass(result().receptivity.level)">
                  {{ result().receptivity.level }}
                </div>
                <div class="metric-value">{{ (result().receptivity.score * 100) | number:'1.0-0' }}%</div>
                <p class="metric-comment">{{ result().receptivity.comment }}</p>
              </div>
            }

            <!-- Statut Étudiant -->
            @if (result().student) {
              <div class="metric-card">
                <div class="metric-header">
                  <span class="metric-icon">🎓</span>
                  <span class="metric-name">Statut Étudiant</span>
                </div>
                <div class="metric-score" [class]="'level-' + getLevelClass(result().student.level)">
                  {{ result().student.level }}
                </div>
                <div class="metric-value">{{ (result().student.score * 100) | number:'1.0-0' }}%</div>
                <p class="metric-comment">{{ result().student.comment }}</p>
              </div>
            }

            <!-- Influence -->
            @if (result().influence) {
              <div class="metric-card">
                <div class="metric-header">
                  <span class="metric-icon">📊</span>
                  <span class="metric-name">Influence</span>
                </div>
                <div class="metric-score" [class]="'level-' + getLevelClass(result().influence.level)">
                  {{ result().influence.level }}
                </div>
                <div class="metric-value">{{ result().influence.followers_count }} followers</div>
                <p class="metric-comment">{{ result().influence.comment }}</p>
              </div>
            }

            <!-- Activité -->
            @if (result().activity) {
              <div class="metric-card">
                <div class="metric-header">
                  <span class="metric-icon">📱</span>
                  <span class="metric-name">Activité</span>
                </div>
                <div class="metric-score" [class]="'level-' + getLevelClass(result().activity.level)">
                  {{ result().activity.level }}
                </div>
                <div class="metric-value">{{ result().activity.posts_per_week | number:'1.1-1' }} posts/sem</div>
                <p class="metric-comment">{{ result().activity.comment }}</p>
              </div>
            }

            <!-- Localisation -->
            @if (result().location) {
              <div class="metric-card">
                <div class="metric-header">
                  <span class="metric-icon">📍</span>
                  <span class="metric-name">Position {{ result().location.target_city }}</span>
                </div>
                <div class="metric-score" [class]="'level-' + getLevelClass(result().location.level)">
                  {{ result().location.level }}
                </div>
                <div class="metric-value">{{ (result().location.score * 100) | number:'1.0-0' }}%</div>
                <p class="metric-comment">{{ result().location.comment }}</p>
              </div>
            }

            <!-- Autorité -->
            @if (result().authority) {
              <div class="metric-card">
                <div class="metric-header">
                  <span class="metric-icon">✓</span>
                  <span class="metric-name">Autorité</span>
                </div>
                <div class="metric-score" [class]="'level-' + getLevelClass(result().authority.level)">
                  {{ result().authority.level }}
                </div>
                <div class="metric-value">{{ (result().authority.score * 100) | number:'1.0-0' }}%</div>
                <p class="metric-comment">{{ result().authority.comment }}</p>
              </div>
            }
          </div>

          <!-- Recommandation -->
          @if (result().recommendation) {
            <div class="recommendation-card">
              <div class="recommendation-header">
                <h4 class="recommendation-title">📋 Recommandation</h4>
                <span class="priority-badge" [class]="'priority-' + result().recommendation.priority">
                  Priorité {{ result().recommendation.priority }}
                </span>
              </div>

              <div class="recommendation-content">
                <div class="recommendation-item">
                  <span class="recommendation-label">Approche:</span>
                  <span class="recommendation-value">{{ result().recommendation.approach }}</span>
                </div>

                <div class="recommendation-item">
                  <span class="recommendation-label">Timeline:</span>
                  <span class="recommendation-value">{{ result().recommendation.timeline }}</span>
                </div>

                @if (result().recommendation.channels?.length) {
                  <div class="recommendation-item">
                    <span class="recommendation-label">Canaux:</span>
                    <div class="channels-list">
                      @for (channel of result().recommendation.channels; track channel) {
                        <span class="channel-tag">{{ channel }}</span>
                      }
                    </div>
                  </div>
                }

                <div class="recommendation-item">
                  <span class="recommendation-label">Ton du message:</span>
                  <span class="recommendation-value">{{ result().recommendation.message_tone }}</span>
                </div>

                @if (result().recommendation.specific_actions?.length) {
                  <div class="recommendation-actions">
                    <span class="recommendation-label">Actions spécifiques:</span>
                    <ul class="actions-list">
                      @for (action of result().recommendation.specific_actions; track action) {
                        <li>{{ action }}</li>
                      }
                    </ul>
                  </div>
                }

                <div class="recommendation-item">
                  <span class="recommendation-label">Suivi:</span>
                  <span class="recommendation-value">{{ result().recommendation.follow_up }}</span>
                </div>

                @if (result().recommendation.comment) {
                  <div class="recommendation-comment">
                    {{ result().recommendation.comment }}
                  </div>
                }
              </div>
            </div>
          }

          <!-- JSON détaillé (accordéon) -->
          <details class="json-details">
            <summary class="json-summary">Voir JSON complet</summary>
            <pre class="json-content">{{ result() | json }}</pre>
          </details>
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
    .page-title { @apply text-2xl font-bold text-slate-800; }
    .page-subtitle { @apply text-slate-600 mt-1; }

    .form-card { @apply bg-white rounded-xl p-6 shadow-md; }
    .form-group { @apply mb-4; }
    .form-label { @apply block text-sm font-medium text-slate-700 mb-2; }
    .form-input { @apply w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500; }
    .form-error { @apply text-sm text-red-600 mt-1; }
    .form-actions { @apply mt-6; }
    .btn-primary {
      @apply bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700 disabled:opacity-50
             w-full font-medium flex items-center justify-center gap-2;
    }
    .spinner { @apply animate-spin h-5 w-5; }
    .overall-value { @apply text-3xl font-bold text-blue-600; }

    
    .city-badge { 
      @apply flex items-center gap-2 px-4 py-2 bg-blue-50 text-blue-700 rounded-lg w-fit font-medium;
    }

    .status-card { @apply bg-white rounded-xl p-6 shadow-md; }
    .status-header { @apply flex items-center justify-between mb-4; }
    .task-id { @apply text-sm text-slate-500 font-mono; }
    .status-content { @apply space-y-4; }
    .status-badge { @apply inline-block px-4 py-2 rounded-full text-sm font-medium; }
    .status-PENDING { @apply bg-yellow-100 text-yellow-800; }
    .status-STARTED { @apply bg-blue-100 text-blue-800; }
    .status-SUCCESS { @apply bg-green-100 text-green-800; }
    .status-FAILURE { @apply bg-red-100 text-red-800; }

    .result-card { @apply bg-white rounded-xl p-8 shadow-md space-y-6; }
    .result-header { @apply flex items-start justify-between; }
    .result-title { @apply text-2xl font-bold text-slate-900; }
    .result-subtitle { @apply text-sm text-slate-500; }
    .profile-badge { @apply px-3 py-1 bg-purple-100 text-purple-800 rounded-full text-sm font-medium; }

    .overall-score {
      @apply bg-gradient-to-r from-blue-50 to-cyan-50 rounded-lg p-4
             flex items-center justify-between;
    }
    .overall-label { @apply text-slate-700 font-medium; }
    .overall-value { @apply text-3xl font-bold text-blue-600; }

    .metrics-grid { @apply grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4; }
    .metric-card { @apply bg-slate-50 rounded-lg p-4 space-y-2; }
    .metric-header { @apply flex items-center gap-2; }
    .metric-icon { @apply text-2xl; }
    .metric-name { @apply font-semibold text-slate-800; }
    .metric-score { @apply inline-block px-3 py-1 rounded-full text-sm font-medium; }
    .level-high, .level-élevée, .level-haute { @apply bg-green-100 text-green-800; }
    .level-medium, .level-moyenne, .level-moyen { @apply bg-yellow-100 text-yellow-800; }
    .level-low, .level-faible, .level-basse { @apply bg-red-100 text-red-800; }
    .level-distant { @apply bg-slate-100 text-slate-800; }
    .level-non-étudiant { @apply bg-slate-100 text-slate-600; }
    .metric-value { @apply text-sm text-slate-600 font-medium; }
    .metric-comment { @apply text-sm text-slate-600; }

    .recommendation-card { @apply bg-gradient-to-br from-green-50 to-emerald-50 rounded-lg p-6 space-y-4; }
    .recommendation-header { @apply flex items-center justify-between; }
    .recommendation-title { @apply text-lg font-bold text-slate-900; }
    .priority-badge { @apply px-3 py-1 rounded-full text-sm font-medium; }
    .priority-ÉLEVÉE, .priority-HIGH, .priority-HAUTE { @apply bg-green-600 text-white; }
    .priority-MOYENNE, .priority-MEDIUM { @apply bg-yellow-500 text-white; }
    .priority-FAIBLE, .priority-LOW, .priority-BASSE { @apply bg-red-500 text-white; }

    .recommendation-content { @apply space-y-3; }
    .recommendation-item { @apply flex flex-col gap-1; }
    .recommendation-label { @apply text-sm font-medium text-slate-700; }
    .recommendation-value { @apply text-sm text-slate-900; }

    .channels-list { @apply flex flex-wrap gap-2 mt-1; }
    .channel-tag { @apply px-2 py-1 bg-blue-100 text-blue-800 rounded text-xs font-medium; }

    .recommendation-actions { @apply flex flex-col gap-1; }
    .actions-list { @apply list-disc list-inside text-sm text-slate-700 space-y-1 ml-2; }

    .recommendation-comment {
      @apply mt-4 p-3 bg-white rounded-lg text-sm text-slate-700
             border-l-4 border-green-500;
    }

    .json-details { @apply mt-4; }
    .json-summary {
      @apply cursor-pointer text-sm text-blue-600 hover:text-blue-800
             font-medium;
    }
    .json-content {
      @apply mt-2 p-4 bg-slate-900 text-green-400 rounded-lg text-xs
             overflow-auto max-h-96;
    }

    .error-card {
      @apply bg-red-50 border border-red-200 rounded-xl p-6
             flex items-start gap-4;
    }
    .error-icon { @apply w-6 h-6 text-red-600 flex-shrink-0; }
    .error-title { @apply font-semibold text-red-800 mb-1; }
    .error-message { @apply text-sm text-red-700; }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class IndividualSynthesisComponent {
  private fb = inject(FormBuilder);
  private scoringService = inject(ScoringService);

  loading = signal(false);
  taskId = signal<string | null>(null);
  taskStatus = signal<string>('PENDING');
  result = signal<any>(null);
  error = signal<string | null>(null);
  selectedCity = signal<string>('Rouen');

  synthesisForm: FormGroup;
  private pollingInterval: any;

  cities = [
    { value: 'rouen', label: 'Rouen' },
    { value: 'toulouse', label: 'Toulouse' },
    { value: 'le_havre', label: 'Le Havre' },
  ];

  constructor() {
    this.synthesisForm = this.fb.group({
      userId: ['', Validators.required],
      targetCity: ['rouen', Validators.required],
    });
  }

 onSubmit() {
    if (!this.synthesisForm.valid) return;

    this.loading.set(true);
    this.error.set(null);
    this.result.set(null);

    const { userId, targetCity } = this.synthesisForm.value;

    const selectedCityObj = this.cities.find(c => c.value === targetCity);
    this.selectedCity.set(selectedCityObj?.label || 'Rouen');

    // FastAPI expects UserDataInput fields at root level
    const userInput: UserDataInput = {
      user_id: userId.trim(),
      fetch_posts: true,
      user_data: null,
      posts: null,
      metadata: {}
    };


    this.scoringService.generateEvangelizationSynthesis(userInput, targetCity).subscribe({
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
          this.error.set('Erreur lors du lancement de la synthèse: ' + errorMsg);
        }
        
        this.loading.set(false);
      },
    });
  }

  private pollTaskStatus(taskId: string) {
    this.pollingInterval = setInterval(() => {
      this.scoringService.getTaskStatus(taskId).subscribe({
        next: (status) => {
          this.taskStatus.set(status.status);

          if (status.status === 'SUCCESS') {
            this.result.set(status.result);
            this.loading.set(false);
            clearInterval(this.pollingInterval);
          } else if (status.status === 'FAILURE') {
            this.error.set(status.error || 'La synthèse a échoué');
            this.loading.set(false);
            clearInterval(this.pollingInterval);
          }
        },
        error: (err) => {
          this.error.set('Erreur lors de la vérification du statut: ' + (err?.message || err));
          this.loading.set(false);
          clearInterval(this.pollingInterval);
        },
      });
    }, 2000);
  }

  getLevelClass(level: string): string {
    const normalized = level.toLowerCase().trim();
    if (normalized.includes('élevé') || normalized.includes('haute') || normalized.includes('high')) {
      return 'high';
    }
    if (normalized.includes('moyen') || normalized.includes('medium')) {
      return 'medium';
    }
    if (normalized.includes('faible') || normalized.includes('low') || normalized.includes('basse')) {
      return 'low';
    }
    return normalized.replace(/[^a-z0-9]/g, '-');
  }
  
  formatErrorMessage(message: string | null): string {
  // Convertir les \n en <br> pour l'affichage HTML
    if (!message) return '';
    return message.replace(/\n/g, '<br>');
  }

  ngOnDestroy() {
    if (this.pollingInterval) clearInterval(this.pollingInterval);
  }
}