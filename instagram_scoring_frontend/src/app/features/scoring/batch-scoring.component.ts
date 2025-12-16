import { Component, signal, inject, ChangeDetectionStrategy, viewChild, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ScoringService } from '../../services/scoring.service';
import { ScoreDetailsDialogComponent } from './score-details-dialog.component';

@Component({
  selector: 'app-batch-scoring',
  standalone: true,
  imports: [CommonModule, FormsModule, ScoreDetailsDialogComponent],
  template: `
    <div class="container">
      <h1 class="title">Scoring Batch</h1>
      <p class="subtitle">Calculez les scores de plusieurs utilisateurs en une fois</p>

      <div class="card">
        <div class="tabs">
          <button class="tab" [class.active]="mode() === 'manual'" (click)="mode.set('manual')">
            IDs Manuels
          </button>
          <button class="tab" [class.active]="mode() === 'db'" (click)="mode.set('db')">
            Depuis la DB
          </button>
        </div>

        <div class="city-selector">
          <label class="label">Ville cible</label>
          <select [(ngModel)]="selectedCity" class="select">
            @for (city of cities; track city.value) {
              <option [value]="city.value">{{ city.label }}</option>
            }
          </select>
          <p class="hint">La ville utilisée pour le calcul du score géographique</p>
        </div>
        

        @if (mode() === 'manual') {
          <div class="form">
            <label class="label">Liste d'IDs utilisateurs (un par ligne)</label>
            <textarea
              [(ngModel)]="userIds"
              class="textarea"
              placeholder="user1&#10;user2&#10;user3"
              rows="10"
            ></textarea>

            <button class="btn-primary" (click)="submitManual()" [disabled]="loading()">
              @if (loading()) {
                <svg class="spinner" viewBox="0 0 24 24">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                </svg>
                Traitement en cours...
              } @else {
                Lancer le Batch
              }
            </button>
          </div>
        } @else {
          <div class="form">
            <div class="grid">
              <div class="field">
                <label class="label">Limite</label>
                <input type="number" [(ngModel)]="limit" class="input" placeholder="500">
              </div>
              <div class="field">
                <label class="label">Offset</label>
                <input type="number" [(ngModel)]="offset" class="input" placeholder="0">
              </div>
            </div>

            <button class="btn-primary" (click)="submitDB()" [disabled]="loading()">
              @if (loading()) {
                <svg class="spinner" viewBox="0 0 24 24">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                </svg>
                Traitement en cours...
              } @else {
                Lancer le Batch depuis DB
              }
            </button>
          </div>
        }

        @if (taskId()) {
          <div class="status">
            <div class="status-header">
              <span class="status-label">Tâche ID:</span>
              <code class="status-code">{{ taskId() }}</code>
            </div>
            <div class="status-badge-container">
              <span class="status-label">Status:</span>
              <span class="badge" [class]="'badge-' + taskStatus()">{{ taskStatus() }}</span>
            </div>
            @if (chordId()) {
              <div class="status-header">
                <span class="status-label">Chord ID:</span>
                <code class="status-code">{{ chordId() }}</code>
              </div>
            }
            <div class="city-info">
              <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
              </svg>
              <span>Ville: {{ getCityLabel(selectedCity) }}</span>
            </div>
          </div>
        }

        @if (results() && results().length > 0) {
          <div class="results">
            
            <!-- Tableau des résultats -->
            <div class="table-container">
              <table class="results-table">
                <thead>
                  <tr>
                    <th class="th">ID Utilisateur</th>
                    <th class="th">Score Religieux</th>
                    <th class="th">Score Etudiant</th>
                    <th class="th">Score Influence</th>
                    <th class="th">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  @for (result of paginatedResults(); track result.user_id) {
                    <tr class="tr">
                      <td class="td">
                        <span class="user-id">{{ result.user_id }}</span>
                      </td>
                      <td class="td">
                        <span class="score-value">{{ result.scores?.religious | number:'1.1-1' }}</span>
                      </td>
                      <td class="td">
                        <span class="score-value">{{ result.scores?.student | number:'1.1-1' }}</span>
                      </td>
                      <td class="td">
                        <span class="score-value">{{ result.scores?.influence | number:'1.1-1' }}</span>
                      </td>
                      <td class="td">
                        <button class="btn-details" (click)="openDetails(result)">
                          <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                          </svg>
                          Détails
                        </button>
                      </td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>

            <!-- Pagination -->
            <div class="pagination">
              <button 
                class="pagination-btn" 
                [disabled]="currentPage() === 1"
                (click)="goToPage(currentPage() - 1)">
                <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
                </svg>
                Précédent
              </button>

              <div class="pagination-info">
                <span class="pagination-text">
                  Page {{ currentPage() }} sur {{ totalPages() }}
                </span>
                <select 
                  class="page-size-select" 
                  [(ngModel)]="pageSize"
                  (change)="onPageSizeChange()">
                  <option [value]="10">10 par page</option>
                  <option [value]="25">25 par page</option>
                  <option [value]="50">50 par page</option>
                  <option [value]="100">100 par page</option>
                </select>
              </div>

              <button 
                class="pagination-btn" 
                [disabled]="currentPage() === totalPages()"
                (click)="goToPage(currentPage() + 1)">
                Suivant
                <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
                </svg>
              </button>
            </div>
          </div>
        }

       <!-- Dans le template, remplace le bloc @if (error()) -->
        @if (error()) {
          <div class="error-detailed">
            <svg class="error-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <div class="error-content">
              <pre class="error-text">{{ error() }}</pre>
            </div>
          </div>
        }
      </div>
    </div>

    <!-- Dialogue de détails -->
    <app-score-details-dialog [result]="selectedResult()" />
  `,
  styles: `
    .container { @apply space-y-6 p-6; }
    .title { @apply text-3xl font-bold text-slate-800; }
    .subtitle { @apply text-slate-600; }
    .card { @apply bg-white rounded-xl p-6 shadow-md; }
    .tabs { @apply flex gap-2 mb-6 border-b; }
    .tab { @apply px-4 py-2 text-slate-600 hover:text-blue-600 border-b-2 border-transparent transition-colors; }
    .tab.active { @apply text-blue-600 border-blue-600 font-medium; }
    .form { @apply space-y-4; }
    .label { @apply block text-sm font-medium text-slate-700 mb-2; }
    .textarea, .input { @apply w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500 transition-colors; }
    .grid { @apply  grid-cols-2 gap-4; }
    .field { @apply space-y-2; }
    .btn-primary { 
      @apply bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700 disabled:opacity-50 
             w-full font-medium flex items-center justify-center gap-2 transition-colors;
    }
    .spinner { 
      @apply animate-spin h-5 w-5;
      fill: none;
      stroke: currentColor;
      stroke-width: 4;
      stroke-dasharray: 50;
      stroke-dashoffset: 25;
    }
    .city-selector { @apply mb-6 p-4 bg-slate-50 rounded-lg border border-slate-200; }
    .select { @apply w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500; }
    .hint { @apply text-xs text-slate-500 mt-1; }
    .city-info { @apply flex items-center gap-2 text-sm text-blue-700 bg-blue-50 px-3 py-2 rounded-lg w-fit; }
    .status { @apply mt-6 p-4 bg-slate-50 rounded-lg space-y-3; }
    .status-header { @apply flex items-center gap-2; }
    .status-badge-container { @apply flex items-center gap-2; }
    .status-label { @apply text-sm font-medium text-slate-700; }
    .status-code { @apply text-xs font-mono text-slate-600 bg-slate-200 px-2 py-1 rounded; }
    .badge { @apply inline-block px-3 py-1 rounded-full text-sm font-medium; }
    .badge-PENDING { @apply bg-yellow-100 text-yellow-800; }
    .badge-STARTED { @apply bg-blue-100 text-blue-800; }
    .badge-SUCCESS { @apply bg-green-100 text-green-800; }
    .badge-FAILURE { @apply bg-red-100 text-red-800; }
    
    .results { @apply mt-6 space-y-4; }
    .results-header { @apply flex items-center justify-between mb-4; }
    .results-title { @apply text-xl font-bold text-slate-800; }
    .results-actions { @apply flex gap-2; }
    
    .btn-export {
      @apply flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg 
             hover:bg-green-700 transition-colors font-medium;
    }

    .table-container { @apply overflow-x-auto rounded-lg border border-slate-200; }
    .results-table { @apply w-full; }
    .th { @apply px-6 py-3 bg-slate-50 text-left text-xs font-medium text-slate-700 uppercase tracking-wider; }
    .tr { @apply border-b border-slate-200 hover:bg-slate-50 transition-colors; }
    .td { @apply px-6 py-4 whitespace-nowrap; }
    
    .user-id { @apply font-mono text-sm text-slate-900 font-medium; }
    
    .score-cell { @apply flex flex-col gap-1; }
    .score-badge { @apply inline-block px-3 py-1 rounded-full text-sm font-bold w-fit; }
    .score-badge-low { @apply bg-red-100 text-red-800; }
    .score-badge-medium { @apply bg-yellow-100 text-yellow-800; }
    .score-badge-high { @apply bg-green-100 text-green-800; }
    
    .mini-bar { @apply w-full h-1.5 bg-slate-200 rounded-full overflow-hidden; }
    .mini-bar-fill { @apply h-full transition-all duration-500; }
    .score-bar-low { @apply bg-red-500; }
    .score-bar-medium { @apply bg-yellow-500; }
    .score-bar-high { @apply bg-green-500; }
    
    .score-value { @apply text-sm text-slate-700 font-medium; }
    
    .btn-details {
      @apply flex items-center gap-1 px-3 py-2 text-blue-600 hover:bg-blue-50 
             rounded-lg transition-colors font-medium text-sm;
    }

    .pagination { @apply flex items-center justify-between mt-4 pt-4 border-t border-slate-200; }
    .pagination-btn {
      @apply flex items-center gap-2 px-4 py-2 bg-white border border-slate-300 rounded-lg
             hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed transition-colors font-medium;
    }
    .pagination-info { @apply flex items-center gap-4; }
    .pagination-text { @apply text-sm text-slate-700 font-medium; }
    .page-size-select {
      @apply px-3 py-1 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500;
    }
    
    .error-icon { @apply w-6 h-6 text-red-600 flex-shrink-0; }
    .error-detailed { 
      @apply mt-4 p-4 bg-red-50 border border-red-200 rounded-lg flex items-start gap-3; 
    }
    .error-content { @apply flex-1; }
    .error-text { 
      @apply text-sm text-red-800 whitespace-pre-line font-mono; 
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BatchScoringComponent {
  
  private scoringService = inject(ScoringService);
  @ViewChild(ScoreDetailsDialogComponent) detailsDialog!: ScoreDetailsDialogComponent;

  mode = signal<'manual' | 'db'>('manual');
  loading = signal(false);
  taskId = signal<string | null>(null);
  chordId = signal<string | null>(null);
  taskStatus = signal<string>('PENDING');
  results = signal<any[]>([]);
  error = signal<string | null>(null);

  // Pagination
  currentPage = signal(1);
  pageSize = 25;
  
  selectedResult = signal<any>(null);

  selectedCity = 'rouen';

  userIds = '';
  limit = 500;
  offset = 0;

  cities = [
    { value: 'rouen', label: 'Rouen' },
    { value: 'toulouse', label: 'Toulouse' },
    { value: 'le_havre', label: 'Le Havre' },
  ];

  private pollingInterval: any;

 
  // Computed values
  totalPages = () => Math.ceil(this.results().length / this.pageSize);
  
  paginatedResults = () => {
    const start = (this.currentPage() - 1) * this.pageSize;
    const end = start + this.pageSize;
    return this.results().slice(start, end);
  };


  submitManual() {
    const ids = this.userIds.split('\n').filter((id) => id.trim());
    if (ids.length === 0) {
      this.error.set('Veuillez saisir au moins un ID utilisateur');
      return;
    }

    this.loading.set(true);
    this.error.set(null);
    this.results.set([]);
    this.taskId.set(null);
    this.chordId.set(null);
    this.currentPage.set(1);

    this.scoringService
      .calculateBatchScores({
        users_input: ids.map((id) => ({ user_id: id.trim(), fetch_posts: true })),
      }, this.selectedCity)
      .subscribe({
        next: (res) => {
          this.taskId.set(res.task_id);
          
          // ✅ CORRECTION : Vérifier que batch_config existe
          if (res.batch_config?.failed_users && res.batch_config.failed_users.length > 0) {
            const failedList = res.batch_config.failed_users
              .map((f: any) => `  • ${f.user_id}: ${f.error}`)
              .join('\n');
            
            
            
            this.error.set(
              `⚠️ Avertissement: ${res.batch_config.failed_users.length} utilisateur(s) ignoré(s)\n\n` +
              failedList +
              `\n\n✅ ${res.batch_config.total_users} utilisateur(s) traité(s) avec succès`
            );
          }
          
          this.pollStatus(res.task_id);
        },
        error: (err) => {
          // ✅ CORRECTION : Gérer structure error.error.detail
          if (err.status === 400) {
            const errorDetail = err.error?.detail || err.error?.error?.message;
            
            if (errorDetail && typeof errorDetail === 'object') {
              // Cas 1: NO_VALID_USERS avec failed_users
              if (errorDetail.error_code === 'NO_VALID_USERS' && errorDetail.failed_users) {
                const failedList = errorDetail.failed_users
                  .map((f: any) => `  • ${f.user_id}: ${f.error}`)
                  .join('\n');
                
                this.error.set(
                  `❌ Aucun utilisateur valide\n\n` +
                  `${errorDetail.total_attempted} utilisateur(s) tenté(s), ${errorDetail.total_failed} échec(s)\n\n` +
                  `Détails des échecs:\n${failedList}\n\n` +
                  `💡 Vérifiez que les noms d'utilisateurs sont corrects`
                );
              } 
              // Cas 2: USER_NOT_FOUND
              else if (errorDetail.error_code === 'USER_NOT_FOUND') {
                this.error.set(
                  `⚠️ Utilisateur introuvable\n\n${errorDetail.message}\n\n💡 ${errorDetail.suggestion}`
                );
              } 
              // Cas 3: Autre erreur structurée
              else {
                this.error.set(errorDetail.message || JSON.stringify(errorDetail));
              }
            } else {
              // Cas 4: Erreur simple (string)
              this.error.set(errorDetail || 'Erreur inconnue');
            }
          } 
          // 404 et autres erreurs
          else if (err.status === 404) {
            const errorDetail = err.error?.detail;
            if (errorDetail && typeof errorDetail === 'object' && errorDetail.error_code === 'USER_NOT_FOUND') {
              this.error.set(
                `⚠️ Utilisateur introuvable\n\n${errorDetail.message}\n\n💡 ${errorDetail.suggestion}`
              );
            } else {
              this.error.set('Utilisateur non trouvé');
            }
          } 
          else {
            // Erreur générique
            const errorMsg = 
              err?.error?.detail?.message ||
              err?.error?.detail ||
              err?.error?.message ||
              err?.message ||
              'Erreur inconnue';
            this.error.set('Erreur: ' + errorMsg);
          }
          
          this.loading.set(false);
        },
      });
  }



  submitDB() {
    this.loading.set(true);
    this.error.set(null);
    this.results.set([]);
    this.taskId.set(null);
    this.currentPage.set(1);

    this.scoringService
      .calculateBatchScoresFromDB({
        limit: this.limit,
        offset: this.offset,
      }, this.selectedCity)
      .subscribe({
        next: (res) => {
        
          this.taskId.set(res.task_id);
          this.pollStatus(res.task_id);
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

  private pollStatus(taskId: string) {
    let pollCount = 0;
    const maxPolls = 200;

    this.pollingInterval = setInterval(() => {
      pollCount++;
      
      if (pollCount > maxPolls) {
        this.error.set('Timeout: La tâche prend trop de temps');
        this.loading.set(false);
        clearInterval(this.pollingInterval);
        return;
      }

      this.scoringService.getTaskStatus(taskId).subscribe({
        next: (status: any) => {
          
          this.taskStatus.set(status.status);

          if (status.status === 'SUCCESS') {
            
            if (status.chord_status === 'SUCCESS' && status.result?.results) {
              
              if (status.batch_info?.chord_id) {
                this.chordId.set(status.batch_info.chord_id);
              }
              this.results.set(status.result.results);
              this.loading.set(false);
              clearInterval(this.pollingInterval);
              return;
            }
            
            if (status.result?.batches && Array.isArray(status.result.batches) && status.result.batches.length > 0) {
              
              const firstBatch = status.result.batches[0];
              if (firstBatch.chord_id) {
              
                this.chordId.set(firstBatch.chord_id);
                clearInterval(this.pollingInterval);
                this.pollChordStatus(firstBatch.chord_id);
                return;
              }
            }
            
            if (status.batch_info?.chord_id && status.chord_status !== 'SUCCESS') {
              
              this.chordId.set(status.batch_info.chord_id);
              clearInterval(this.pollingInterval);
              this.pollChordStatus(status.batch_info.chord_id);
              return;
            }
            
            if (Array.isArray(status.result)) {
              
              this.results.set(status.result);
            } else if (status.result?.results && Array.isArray(status.result.results)) {
             
              this.results.set(status.result.results);
            } else if (status.result?.scores) {
             
              this.results.set([status.result]);
            } else {
              
              // Format inattendu
            }
            
            this.loading.set(false);
            clearInterval(this.pollingInterval);
          } else if (status.status === 'FAILURE') {
            this.error.set('Échec: ' + (status.error || 'Erreur inconnue'));
            this.loading.set(false);
            clearInterval(this.pollingInterval);
          }
        },
        error: (err) => {
          this.error.set('Erreur polling: ' + (err?.message || err));
          this.loading.set(false);
          clearInterval(this.pollingInterval);
        },
      });
    }, 3000);
  }

  private pollChordStatus(chordId: string) {
    let pollCount = 0;
    const maxPolls = 200;

    const chordInterval = setInterval(() => {
      pollCount++;
      
      if (pollCount > maxPolls) {
        this.error.set('Timeout: Le chord prend trop de temps');
        this.loading.set(false);
        clearInterval(chordInterval);
        return;
      }

      this.scoringService.getTaskStatus(chordId).subscribe({
        next: (chordStatus: any) => {
        
          this.taskStatus.set(chordStatus.status);
          
          if (chordStatus.status === 'SUCCESS') {
            
            
            if (chordStatus.result?.results && Array.isArray(chordStatus.result.results)) {
         
              this.results.set(chordStatus.result.results);
            } else if (Array.isArray(chordStatus.result)) {
             
              this.results.set(chordStatus.result);
            } else {
             
              this.error.set('Format de résultat chord inattendu');
            }
            
            this.loading.set(false);
            clearInterval(chordInterval);
          } else if (chordStatus.status === 'FAILURE') {
            this.error.set('Échec du chord: ' + (chordStatus.error || 'Erreur inconnue'));
            this.loading.set(false);
            clearInterval(chordInterval);
          }
        },
        error: (err) => {
          this.error.set('Erreur chord polling: ' + (err?.message || err));
          this.loading.set(false);
          clearInterval(chordInterval);
        },
      });
    }, 3000);
  }

  goToPage(page: number) {
    if (page >= 1 && page <= this.totalPages()) {
      this.currentPage.set(page);
    }
  }

  onPageSizeChange() {
    this.currentPage.set(1);
  }

  openDetails(result: any) {
    this.selectedResult.set(result);
    // Utiliser setTimeout pour s'assurer que le signal est mis à jour avant d'ouvrir le dialogue
    setTimeout(() => {
      this.detailsDialog.open();
    }, 0);
  }
   

  getCityLabel(value: string): string {
    return this.cities.find(c => c.value === value)?.label || 'Rouen';
  } 


  private generateCSV(): string {
    const headers = ['User ID', 'Score Final', 'Sentiment', 'Contenu Religieux', 'Engagement', 'Authenticité', 'Réceptivité'];
    const rows = this.results().map(result => [
      result.user_id,
      result.scores?.final_score?.toFixed(2) || '',
      result.scores?.sentiment?.toFixed(2) || '',
      result.scores?.religious_content?.toFixed(2) || '',
      result.scores?.engagement?.toFixed(2) || '',
      result.scores?.authenticity?.toFixed(2) || '',
      result.scores?.receptivity?.toFixed(2) || '',
    ]);

    return [
      headers.join(','),
      ...rows.map(row => row.join(','))
    ].join('\n');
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

  ngOnDestroy() {
    if (this.pollingInterval) {
      clearInterval(this.pollingInterval);
    }
  }
}