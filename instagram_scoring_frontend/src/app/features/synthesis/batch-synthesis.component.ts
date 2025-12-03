import { Component, signal, inject, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ScoringService } from '../../services/scoring.service';
import { UserDataInput } from '../../models/api.models';

@Component({
  selector: 'app-batch-synthesis',
  imports: [CommonModule, FormsModule],
  template: `
    <div class="container">
      <h2 class="title">Synthèse Batch</h2>
      <p class="subtitle">Générez des synthèses d'évangélisation pour plusieurs utilisateurs</p>

      <div class="card">
        <div class="tabs">
          <button class="tab" [class.active]="mode() === 'manual'" (click)="mode.set('manual')">
            IDs Manuels
          </button>
          <button class="tab" [class.active]="mode() === 'db'" (click)="mode.set('db')">
            Depuis la DB
          </button>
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

            <div class="field">
              <label class="label">Ville cible</label>
              <select [(ngModel)]="targetCity" class="input">
                <option value="rouen">Rouen</option>
                <option value="le_havre">Le Havre</option>
                <option value="toulouse">Toulouse</option>
              </select>
            </div>

            <button class="btn-primary" (click)="submitManual()" [disabled]="loading()">
              @if (loading()) {
                <svg class="spinner" viewBox="0 0 24 24">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                </svg>
                Génération en cours...
              } @else {
                <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                </svg>
                Générer et Exporter en Excel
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

            <div class="field">
              <label class="label">Ville cible</label>
              <select [(ngModel)]="targetCity" class="input">
                <option value="rouen">Rouen</option>
                <option value="le_havre">Le Havre</option>
                <option value="toulouse">Toulouse</option>
              </select>
            </div>

            <button class="btn-primary" (click)="submitDB()" [disabled]="loading()">
              @if (loading()) {
                <svg class="spinner" viewBox="0 0 24 24">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                </svg>
                Génération en cours...
              } @else {
                <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                </svg>
                Générer et Exporter en Excel
              }
            </button>
          </div>
        }

        @if (taskId()) {
          <div class="status">
            <div class="status-header">
              <div>
                <h3 class="status-title">Génération du Fichier</h3>
                <p class="status-task-id">Tâche ID: <code>{{ taskId() }}</code></p>
                @if (chordId()) {
                  <p class="status-chord-id">Chord ID: <code>{{ chordId() }}</code></p>
                }
              </div>
              <span class="badge" [class]="'badge-' + taskStatus()">{{ taskStatus() }}</span>
            </div>

            @if (taskStatus() === 'SUCCESS') {
              <button class="btn-download" (click)="download()">
                <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                </svg>
                Télécharger le Fichier Excel
              </button>
            }

            @if (taskStatus() === 'FAILURE' && error()) {
              <div class="error">
                <svg class="error-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <span>{{ error() }}</span>
              </div>
            }
          </div>
        }

        @if (error() && !taskId()) {
          <div class="error">
            <svg class="error-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <span>{{ error() }}</span>
          </div>
        }
      </div>
    </div>
  `,
  styles: `
    .container { @apply space-y-6; }
    .title { @apply text-2xl font-bold text-slate-800; }
    .subtitle { @apply text-slate-600; }
    .card { @apply bg-white rounded-xl p-6 shadow-md; }
    .tabs { @apply flex gap-2 mb-6 border-b; }
    .tab { @apply px-4 py-2 text-slate-600 hover:text-blue-600 border-b-2 border-transparent; }
    .tab.active { @apply text-blue-600 border-blue-600 font-medium; }
    .form { @apply space-y-4; }
    .label { @apply block text-sm font-medium text-slate-700 mb-2; }
    .textarea, .input { @apply w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500; }
    .grid { @apply grid-cols-2 gap-4; }
    .field { @apply space-y-2; }
    .btn-primary { 
      @apply bg-gradient-to-r from-green-600 to-emerald-600 text-white px-6 py-3 rounded-lg 
             hover:from-green-700 hover:to-emerald-700 disabled:opacity-50 
             flex items-center justify-center gap-2 font-medium w-full shadow-lg;
    }
    .spinner { 
      @apply animate-spin h-5 w-5;
      fill: none;
      stroke: currentColor;
      stroke-width: 4;
      stroke-dasharray: 50;
      stroke-dashoffset: 25;
    }
    .status { @apply mt-6 p-6 bg-slate-50 rounded-lg space-y-4; }
    .status-header { @apply flex items-start justify-between gap-4; }
    .status-title { @apply font-semibold text-slate-800 text-lg; }
    .status-task-id { @apply text-xs text-slate-600 mt-1; }
    .status-chord-id { @apply text-xs text-slate-500 mt-0.5; }
    .badge { @apply px-3 py-1 rounded-full text-sm font-medium whitespace-nowrap; }
    .badge-PENDING { @apply bg-yellow-100 text-yellow-800; }
    .badge-STARTED { @apply bg-blue-100 text-blue-800; }
    .badge-SUCCESS { @apply bg-green-100 text-green-800; }
    .badge-FAILURE { @apply bg-red-100 text-red-800; }
    .btn-download {
      @apply bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700
             flex items-center justify-center gap-2 font-medium w-full;
    }
    .error { @apply mt-4 p-4 bg-red-50 border border-red-200 rounded-lg flex items-center gap-2 text-red-800; }
    .error-icon { @apply w-5 h-5 flex-shrink-0; }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BatchSynthesisComponent {
  private scoringService = inject(ScoringService);

  mode = signal<'manual' | 'db'>('manual');
  loading = signal(false);
  taskId = signal<string | null>(null);
  chordId = signal<string | null>(null);
  taskStatus = signal<string>('PENDING');
  error = signal<string | null>(null);

  userIds = '';
  targetCity = 'rouen';
  limit = 500;
  offset = 0;

  private pollingInterval: any;

  submitManual() {
    const ids = this.userIds.split('\n').filter((id) => id.trim());
    if (ids.length === 0) {
      this.error.set('Veuillez saisir au moins un ID utilisateur');
      return;
    }

    if (!this.targetCity || !this.targetCity.trim()) {
      this.error.set('Veuillez saisir une ville cible');
      return;
    }

    this.loading.set(true);
    this.error.set(null);
    this.taskId.set(null);
    this.chordId.set(null);
    this.taskStatus.set('PENDING');

    const users_input: UserDataInput[] = ids.map((id) => ({
      user_id: id.trim(),
      fetch_posts: true,
      user_data: null,
      posts: null,
      metadata: {}
    }));

    console.log('Sending batch synthesis:', { users_input, target_city: this.targetCity });

    this.scoringService.generateBatchSynthesis({
      users_input,
      target_city: this.targetCity
    }).subscribe({
      next: (res) => {
        console.log('Batch synthesis response:', res);
        this.taskId.set(res.task_id);
        this.pollStatus(res.task_id);
      },
      error: (err) => {
        console.error('Batch synthesis error:', err);
        const errorMsg = err?.error?.message || err?.message || 'Erreur inconnue';
        this.error.set('Erreur: ' + errorMsg);
        this.loading.set(false);
      },
    });
  }

  submitDB() {
    if (!this.targetCity || !this.targetCity.trim()) {
      this.error.set('Veuillez saisir une ville cible');
      return;
    }

    this.loading.set(true);
    this.error.set(null);
    this.taskId.set(null);
    this.chordId.set(null);
    this.taskStatus.set('PENDING');

    console.log('Sending DB batch synthesis:', { 
      limit: this.limit, 
      offset: this.offset, 
      target_city: this.targetCity 
    });

    this.scoringService.generateBatchSynthesisFromDB({
      limit: this.limit,
      offset: this.offset,
      batch_size: 50,
      fetch_posts: true
    }, this.targetCity).subscribe({
      next: (res) => {
        console.log('DB batch synthesis response:', res);
        this.taskId.set(res.task_id);
        this.pollStatus(res.task_id);
      },
      error: (err) => {
        console.error('DB batch synthesis error:', err);
        const errorMsg = err?.error?.message || err?.message || 'Erreur inconnue';
        this.error.set('Erreur: ' + errorMsg);
        this.loading.set(false);
      },
    });
  }

  private pollStatus(taskId: string) {
    let pollCount = 0;
    const maxPolls = 200; // 200 * 3s = 10 minutes max

    this.pollingInterval = setInterval(() => {
      pollCount++;
      
      if (pollCount > maxPolls) {
        this.error.set('Timeout: La tâche prend trop de temps');
        this.loading.set(false);
        clearInterval(this.pollingInterval);
        return;
      }

      this.scoringService.getTaskStatus(taskId).subscribe({
        next: (status) => {
          console.log('Task status:', status);
          this.taskStatus.set(status.status);

          if (status.status === 'SUCCESS') {
            // Vérifier s'il y a un chord_id
            if (status.result && status.result.chord_id) {
              console.log('Chord detected:', status.result.chord_id);
              this.chordId.set(status.result.chord_id);
              this.pollChordStatus(status.result.chord_id);
            } else {
              // Succès direct sans chord
              this.loading.set(false);
              clearInterval(this.pollingInterval);
            }
          } else if (status.status === 'FAILURE') {
            this.error.set('Échec: ' + (status.error || 'Erreur inconnue'));
            this.loading.set(false);
            clearInterval(this.pollingInterval);
          }
        },
        error: (err) => {
          console.error('Polling error:', err);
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
        clearInterval(this.pollingInterval);
        clearInterval(chordInterval);
        return;
      }

      this.scoringService.getTaskStatus(chordId).subscribe({
        next: (chordStatus) => {
          console.log('Chord status:', chordStatus);
          this.taskStatus.set(chordStatus.status);
          
          if (chordStatus.status === 'SUCCESS') {
            this.loading.set(false);
            clearInterval(this.pollingInterval);
            clearInterval(chordInterval);
          } else if (chordStatus.status === 'FAILURE') {
            this.error.set('Échec du chord: ' + (chordStatus.error || 'Erreur inconnue'));
            this.loading.set(false);
            clearInterval(this.pollingInterval);
            clearInterval(chordInterval);
          }
        },
        error: (err) => {
          console.error('Chord polling error:', err);
          this.error.set('Erreur chord polling: ' + (err?.message || err));
          this.loading.set(false);
          clearInterval(this.pollingInterval);
          clearInterval(chordInterval);
        },
      });
    }, 3000);
  }

  download() {
    const tid = this.taskId();
    if (!tid) return;

    this.scoringService.downloadTaskExcel(tid, null).subscribe({
      next: (blob) => {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        const mode = this.mode() === 'manual' ? 'manual' : 'db';
        a.download = `batch-synthesis-${mode}-${this.targetCity}-${new Date().toISOString()}.xlsx`;
        a.click();
        window.URL.revokeObjectURL(url);
      },
      error: (err) => {
        console.error('Download error:', err);
        this.error.set('Erreur lors du téléchargement: ' + (err?.message || 'Erreur inconnue'));
      }
    });
  }

  ngOnDestroy() {
    if (this.pollingInterval) {
      clearInterval(this.pollingInterval);
    }
  }
}