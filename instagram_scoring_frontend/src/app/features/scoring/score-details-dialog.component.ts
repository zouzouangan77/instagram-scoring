import { Component, signal, input, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-score-details-dialog',
  standalone: true,
  imports: [CommonModule],
  template: `
    @if (isOpen()) {
      <div class="dialog-overlay" (click)="close()">
        <div class="dialog-content" (click)="$event.stopPropagation()">
          <div class="dialog-header">
            <h2 class="dialog-title">Détails des scores - {{ result?.user_id }}</h2>
            <button class="close-btn" (click)="close()">
              <svg class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          <div class="dialog-body">
            @if (result?.scores) {
              <div class="scores-section">
                <h3 class="section-title">Scores détaillés</h3>
                <div class="scores-grid">
                  @for (score of getScoresArray(result!.scores); track score.name) {
                    <div class="score-card">
                      <div class="score-header">
                        <span class="score-label">{{ formatScoreName(score.name) }}</span>
                        <span class="score-badge" [class]="getScoreBadgeClass(score.value)">
                          {{ score.value*100 | number:'1.2-2' }}/100
                        </span>
                      </div>
                      <div class="score-bar-container">
                        <div class="score-bar" 
                             [style.width.%]="score.value * 100"
                             [class]="getScoreBarClass(score.value)">
                        </div>
                      </div>
                      <span class="score-description">{{ getScoreDescription(score.name) }}</span>
                    </div>
                  }
                </div>
              </div>

              <div class="metadata-section">
                <h3 class="section-title">Métadonnées</h3>
                <div class="metadata-grid">
                  @if (result?.profile_data) {
                    <div class="metadata-item">
                      <span class="metadata-label">Nom d'utilisateur:</span>
                      <span class="metadata-value">{{ result?.profile_data?.username || 'N/A' }}</span>
                    </div>
                    <div class="metadata-item">
                      <span class="metadata-label">Biographie:</span>
                      <span class="metadata-value">{{ result?.profile_data?.biography || 'N/A' }}</span>
                    </div>
                    <div class="metadata-item">
                      <span class="metadata-label">Followers:</span>
                      <span class="metadata-value">{{ result?.profile_data?.followers_count || 0 }}</span>
                    </div>
                    <div class="metadata-item">
                      <span class="metadata-label">Following:</span>
                      <span class="metadata-value">{{ result?.profile_data?.following_count || 0 }}</span>
                    </div>
                  }
                  @if (result?.created_at) {
                    <div class="metadata-item">
                      <span class="metadata-label">Calculé le:</span>
                      <span class="metadata-value">{{ result?.created_at | date:'medium' }}</span>
                    </div>
                  }
                </div>
              </div>

              <details class="json-section">
                <summary class="json-summary">Voir le JSON complet</summary>
                <pre class="json-code">{{ result | json }}</pre>
              </details>
            }
          </div>

          <div class="dialog-footer">
            <button class="btn-secondary" (click)="close()">Fermer</button>
          </div>
        </div>
      </div>
    }
  `,
  styles: `
    .dialog-overlay {
      @apply fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4;
      animation: fadeIn 0.2s ease-out;
    }

    .dialog-content {
      @apply bg-white rounded-xl shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col;
      animation: slideUp 0.3s ease-out;
    }

    .dialog-header {
      @apply flex items-center justify-between p-6 border-b border-slate-200;
    }

    .dialog-title {
      @apply text-2xl font-bold text-slate-900;
    }

    .close-btn {
      @apply p-2 hover:bg-slate-100 rounded-lg transition-colors;
    }

    .dialog-body {
      @apply p-6 overflow-y-auto space-y-6;
    }

    .dialog-footer {
      @apply p-6 border-t border-slate-200 flex justify-end gap-3;
    }

    .scores-section {
      @apply space-y-4;
    }

    .section-title {
      @apply text-lg font-semibold text-slate-800 mb-4;
    }

    .scores-grid {
      @apply grid grid-cols-1 md:grid-cols-2 gap-4;
    }

    .score-card {
      @apply bg-slate-50 rounded-lg p-4 space-y-3 border border-slate-200;
    }

    .score-header {
      @apply flex items-center justify-between;
    }

    .score-label {
      @apply font-medium text-slate-700;
    }

    .score-badge {
      @apply px-3 py-1 rounded-full text-sm font-bold;
    }

    .score-badge-low {
      @apply bg-red-100 text-red-800;
    }

    .score-badge-medium {
      @apply bg-yellow-100 text-yellow-800;
    }

    .score-badge-high {
      @apply bg-green-100 text-green-800;
    }

    .score-bar-container {
      @apply w-full h-3 bg-slate-200 rounded-full overflow-hidden;
    }

    .score-bar {
      @apply h-full transition-all duration-500 rounded-full;
    }

    .score-bar-low {
      @apply bg-gradient-to-r from-red-500 to-red-600;
    }

    .score-bar-medium {
      @apply bg-gradient-to-r from-yellow-500 to-yellow-600;
    }

    .score-bar-high {
      @apply bg-gradient-to-r from-green-500 to-green-600;
    }

    .score-description {
      @apply text-xs text-slate-600;
    }

    .metadata-section {
      @apply space-y-4;
    }

    .metadata-grid {
      @apply grid grid-cols-1 md:grid-cols-2 gap-3;
    }

    .metadata-item {
      @apply flex flex-col space-y-1;
    }

    .metadata-label {
      @apply text-xs font-medium text-slate-500 uppercase tracking-wide;
    }

    .metadata-value {
      @apply text-sm text-slate-900;
    }

    .json-section {
      @apply mt-4;
    }

    .json-summary {
      @apply cursor-pointer text-sm text-blue-600 hover:text-blue-800 font-medium;
    }

    .json-code {
      @apply mt-3 p-4 bg-slate-900 text-green-400 rounded-lg text-xs overflow-auto max-h-96;
    }

    .btn-secondary {
      @apply px-6 py-2 bg-slate-200 text-slate-700 rounded-lg hover:bg-slate-300 transition-colors font-medium;
    }

    @keyframes fadeIn {
      from { opacity: 0; }
      to { opacity: 1; }
    }

    @keyframes slideUp {
      from {
        opacity: 0;
        transform: translateY(20px);
      }
      to {
        opacity: 1;
        transform: translateY(0);
      }
    }
  `,
})
export class ScoreDetailsDialogComponent {
   @Input() result!: any;
  isOpen = signal(false);

  open() {
    this.isOpen.set(true);
  }

  close() {
    this.isOpen.set(false);
  }

  getScoresArray(scores: any): { name: string; value: number }[] {
    if (!scores) return [];
    return Object.entries(scores).map(([name, value]) => ({
      name,
      value: value as number,
    }));
  }

  formatScoreName(name: string): string {
    const names: Record<string, string> = {
      'sentiment': 'Sentiment',
      'religious_content': 'Contenu religieux',
      'engagement': 'Engagement',
      'authenticity': 'Authenticité',
      'receptivity': 'Réceptivité',
      'geographic_proximity': 'Proximité géographique',
      'demographic_affinity': 'Affinité démographique',
      'final_score': 'Score final',
    };
    return names[name] || name;
  }

  getScoreDescription(name: string): string {
    const descriptions: Record<string, string> = {
      'sentiment': 'Analyse du sentiment général des posts',
      'religious_content': 'Présence de contenu à caractère religieux',
      'engagement': 'Niveau d\'interaction avec la communauté',
      'authenticity': 'Authenticité du profil et du contenu',
      'receptivity': 'Ouverture aux messages spirituels',
      'geographic_proximity': 'Proximité géographique avec la cible',
      'demographic_affinity': 'Correspondance démographique',
      'final_score': 'Score global d\'évangélisation',
    };
    return descriptions[name] || '';
  }

  getScoreBadgeClass(value: number): string {
    if (value < 3) return 'score-badge-low';
    if (value < 7) return 'score-badge-medium';
    return 'score-badge-high';
  }

  getScoreBarClass(value: number): string {
    if (value < 3) return 'score-bar-low';
    if (value < 7) return 'score-bar-medium';
    return 'score-bar-high';
  }
}