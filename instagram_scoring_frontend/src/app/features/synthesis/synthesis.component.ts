import { Component, signal, inject, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ScoringService } from '../../services/scoring.service';

@Component({
  selector: 'app-synthesis',
  imports: [CommonModule, FormsModule],
  template: `
    <div class="container">
      <h1 class="title">Synthèse d'Évangélisation</h1>
      <p class="subtitle">Générez et exportez des synthèses au format Excel</p>

      <div class="card">
        <div class="form">
          <div class="field">
            <label class="label">Ville Cible</label>
            <input type="text" [(ngModel)]="targetCity" class="input" placeholder="rouen">
          </div>

          <div class="field">
            <label class="label">Filtre de Priorité (optionnel)</label>
            <select [(ngModel)]="priorityFilter" class="input">
              <option [ngValue]="null">Tous</option>
              <option value="high">Haute</option>
              <option value="medium">Moyenne</option>
              <option value="low">Basse</option>
            </select>
          </div>

          <div class="field">
            <label class="label">Limite</label>
            <input type="number" [(ngModel)]="limit" class="input" placeholder="500">
          </div>

          <button class="btn-primary" (click)="exportExcel()" [disabled]="loading()">
            @if (loading()) {
              <svg class="spinner" viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              </svg>
              Génération en cours...
            } @else {
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
              </svg>
              Exporter en Excel
            }
          </button>
        </div>

        @if (taskId()) {
          <div class="status">
            <div class="status-header">
              <h3>Génération du Fichier</h3>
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
          </div>
        }
      </div>
    </div>
  `,
  styles: `
    .container { @apply space-y-6; }
    .title { @apply text-3xl font-bold text-slate-800; }
    .subtitle { @apply text-slate-600; }
    .card { @apply bg-white rounded-xl p-8 shadow-md; }
    .form { @apply space-y-6; }
    .field { @apply space-y-2; }
    .label { @apply block text-sm font-medium text-slate-700; }
    .input { @apply w-full px-4 py-3 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500; }
    .btn-primary {
      @apply bg-gradient-to-r from-green-600 to-emerald-600 text-white px-6 py-3 rounded-lg
             hover:from-green-700 hover:to-emerald-700 disabled:opacity-50
             flex items-center justify-center gap-2 font-medium w-full shadow-lg;
    }
    .spinner { @apply animate-spin h-5 w-5; }
    .status { @apply mt-6 p-6 bg-slate-50 rounded-lg space-y-4; }
    .status-header { @apply flex items-center justify-between; }
    .badge { @apply px-3 py-1 rounded-full text-sm font-medium; }
    .badge-PENDING { @apply bg-yellow-100 text-yellow-800; }
    .badge-STARTED { @apply bg-blue-100 text-blue-800; }
    .badge-SUCCESS { @apply bg-green-100 text-green-800; }
    .badge-FAILURE { @apply bg-red-100 text-red-800; }
    .btn-download {
      @apply bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700
             flex items-center justify-center gap-2 font-medium w-full;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SynthesisComponent {
  private scoringService = inject(ScoringService);

  loading = signal(false);
  taskId = signal<string | null>(null);
  taskStatus = signal<string>('PENDING');

  targetCity = 'rouen';
  priorityFilter: string | null = null;
  limit = 500;

  exportExcel() {
    this.loading.set(true);
    this.scoringService.exportSynthesisExcel(this.targetCity, this.priorityFilter, 'priority', this.limit).subscribe({
      next: (res) => {
        this.taskId.set(res.task_id);
        this.pollStatus(res.task_id);
      },
      error: () => this.loading.set(false),
    });
  }

  private pollStatus(taskId: string) {
    const interval = setInterval(() => {
      this.scoringService.getTaskStatus(taskId).subscribe({
        next: (status) => {
          this.taskStatus.set(status.status);
          if (status.status === 'SUCCESS' || status.status === 'FAILURE') {
            this.loading.set(false);
            clearInterval(interval);
          }
        },
      });
    }, 2000);
  }

  download() {
    const tid = this.taskId();
    if (!tid) return;

    this.scoringService.downloadTaskExcel(tid, this.priorityFilter).subscribe({
      next: (blob) => {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `synthesis-${this.targetCity}-${new Date().toISOString()}.xlsx`;
        a.click();
        window.URL.revokeObjectURL(url);
      },
    });
  }
}
