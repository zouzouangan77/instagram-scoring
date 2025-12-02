import { Component, signal, inject, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ScoringService } from '../../services/scoring.service';

@Component({
  selector: 'app-batch-scoring',
  imports: [CommonModule, FormsModule],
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
              {{ loading() ? 'Traitement...' : 'Lancer le Batch' }}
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
              {{ loading() ? 'Traitement...' : 'Lancer le Batch depuis DB' }}
            </button>
          </div>
        }

        @if (taskId()) {
          <div class="status">
            <p>Tâche ID: <code>{{ taskId() }}</code></p>
            <p>Status: <span [class]="'badge-' + taskStatus()">{{ taskStatus() }}</span></p>
          </div>
        }
      </div>
    </div>
  `,
  styles: `
    .container { @apply space-y-6; }
    .title { @apply text-3xl font-bold text-slate-800; }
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
    .btn-primary { @apply bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700 disabled:opacity-50 w-full font-medium; }
    .status { @apply mt-4 p-4 bg-slate-50 rounded-lg space-y-2; }
    .badge-PENDING { @apply text-yellow-600; }
    .badge-SUCCESS { @apply text-green-600; }
    .badge-FAILURE { @apply text-red-600; }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BatchScoringComponent {
  private scoringService = inject(ScoringService);

  mode = signal<'manual' | 'db'>('manual');
  loading = signal(false);
  taskId = signal<string | null>(null);
  taskStatus = signal<string>('PENDING');

  userIds = '';
  limit = 500;
  offset = 0;

  submitManual() {
    const ids = this.userIds.split('\n').filter((id) => id.trim());
    if (ids.length === 0) return;

    this.loading.set(true);
    this.scoringService
      .calculateBatchScores({
        users_input: ids.map((id) => ({ user_id: id, fetch_posts: true })),
      })
      .subscribe({
        next: (res) => {
          this.taskId.set(res.task_id);
          this.pollStatus(res.task_id);
        },
        error: () => this.loading.set(false),
      });
  }

  submitDB() {
    this.loading.set(true);
    this.scoringService
      .calculateBatchScoresFromDB({
        limit: this.limit,
        offset: this.offset,
      })
      .subscribe({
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
    }, 3000);
  }
}
