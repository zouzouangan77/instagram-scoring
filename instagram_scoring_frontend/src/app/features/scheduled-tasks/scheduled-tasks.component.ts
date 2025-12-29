import { Component, signal, inject, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { SchedulerService } from '../../services/scheduler.service';
import { ExecutionHistory, ScheduleConfig, ScheduleCreateRequest, ScheduleUpdateRequest } from '../../models/api.models';

@Component({
  selector: 'app-scheduled-tasks',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="container">
      <div class="header">
        <div>
          <h2 class="title">Tâches Planifiées</h2>
          <p class="subtitle">Automatisez vos synthèses d'évangélisation</p>
        </div>
        <button class="btn-create" (click)="showCreateForm()">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
          </svg>
          Nouvelle Planification
        </button>
      </div>

      <!-- Formulaire de création -->
      @if (creatingSchedule()) {
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Créer une nouvelle planification</h3>
            <button class="btn-close" (click)="cancelCreate()">✕</button>
          </div>

          <div class="form">
            <!-- Informations générales -->
            <div class="form-section">
              <h4 class="section-title">Informations générales</h4>
              
              <div class="field">
                <label class="label">Nom de la planification *</label>
                <input type="text" [(ngModel)]="newSchedule.name" class="input" placeholder="Ex: Synthèse quotidienne Rouen">
              </div>

              <div class="field">
                <label class="label">Description</label>
                <textarea [(ngModel)]="newSchedule.description" class="textarea" rows="2" placeholder="Description optionnelle..."></textarea>
              </div>
            </div>

            <!-- Configuration de la tâche -->
            <div class="form-section">
              <h4 class="section-title">Configuration de la tâche</h4>

              <div class="field">
                <label class="label">Type de tâche *</label>
                <select [(ngModel)]="newSchedule.task_type" class="input">
                  <option value="batch-from-db">Batch depuis la base de données</option>
                  <option value="batch-synthesis">Batch avec liste d'utilisateurs</option>
                </select>
              </div>

              <div class="field">
                <label class="label">Ville cible *</label>
                <select [(ngModel)]="newSchedule.target_city" class="input">
                  <option value="rouen">Rouen</option>
                  <option value="le_havre">Le Havre</option>
                  <option value="toulouse">Toulouse</option>
                </select>
              </div>

              @if (newSchedule.task_type === 'batch-from-db') {
                <div class="grid-2">
                  <div class="field">
                    <label class="label">Limite</label>
                    <input type="number" [(ngModel)]="newSchedule.limit" class="input" placeholder="500">
                  </div>
                  <div class="field">
                    <label class="label">Taille de batch</label>
                    <input type="number" [(ngModel)]="newSchedule.batch_size" class="input" placeholder="50">
                  </div>
                </div>
              } @else {
                <div class="field">
                  <label class="label">IDs Utilisateurs (un par ligne) *</label>
                  <textarea [(ngModel)]="userIdsText" class="textarea" rows="5" placeholder="user1&#10;user2&#10;user3"></textarea>
                </div>
              }
            </div>

            <!-- Planification -->
            <div class="form-section">
              <h4 class="section-title">Planification</h4>

              <div class="field">
                <label class="label">Fréquence *</label>
                <select [(ngModel)]="newSchedule.schedule_type" (ngModelChange)="onScheduleTypeChange()" class="input">
                  <option value="once">Une fois</option>
                  <option value="daily">Quotidien</option>
                  <option value="weekly">Hebdomadaire</option>
                  <option value="monthly">Mensuel</option>
                </select>
              </div>

              @if (newSchedule.schedule_type === 'once') {
                <div class="field">
                  <label class="label">Date d'exécution *</label>
                  <input type="date" [(ngModel)]="newSchedule.schedule_date" class="input">
                </div>
              }

              <div class="field">
                <label class="label">Heure d'exécution *</label>
                <input type="time" [(ngModel)]="newSchedule.schedule_time" class="input">
              </div>

              @if (newSchedule.schedule_type === 'weekly') {
                <div class="field">
                  <label class="label">Jours de la semaine *</label>
                  <div class="days-selector">
                    @for (day of weekDays; track day.value) {
                      <label class="day-checkbox">
                        <input type="checkbox" [checked]="isDaySelected(day.value)" (change)="toggleDay(day.value)">
                        <span>{{ day.label }}</span>
                      </label>
                    }
                  </div>
                </div>
              }
            </div>

            @if (createError()) {
              <div class="error">
                <svg class="error-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <span>{{ createError() }}</span>
              </div>
            }

            <div class="form-actions">
              <button class="btn-secondary" (click)="cancelCreate()">Annuler</button>
              <button class="btn-primary" (click)="submitCreate()" [disabled]="creating()">
                @if (creating()) {
                  <svg class="spinner" viewBox="0 0 24 24">
                    <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  </svg>
                  Création...
                } @else {
                  Créer la planification
                }
              </button>
            </div>
          </div>
        </div>
      }

      <!-- Formulaire d'édition -->
      @if (editingSchedule()) {
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Modifier la planification</h3>
            <button class="btn-close" (click)="cancelEdit()">✕</button>
          </div>

          <div class="form">
            <!-- Informations générales -->
            <div class="form-section">
              <h4 class="section-title">Informations générales</h4>
              
              <div class="field">
                <label class="label">Nom de la planification *</label>
                <input type="text" [(ngModel)]="editScheduleData.name" class="input" placeholder="Ex: Synthèse quotidienne Rouen">
              </div>

              <div class="field">
                <label class="label">Description</label>
                <textarea [(ngModel)]="editScheduleData.description" class="textarea" rows="2" placeholder="Description optionnelle..."></textarea>
              </div>
            </div>

            <!-- Configuration de la tâche -->
            <div class="form-section">
              <h4 class="section-title">Configuration de la tâche</h4>

              <div class="field">
                <label class="label">Type de tâche *</label>
                <select [(ngModel)]="editScheduleData.task_type" class="input" disabled>
                  <option value="batch-from-db">Batch depuis la base de données</option>
                  <option value="batch-synthesis">Batch avec liste d'utilisateurs</option>
                </select>
                <p class="help-text">⚠️ Le type de tâche ne peut pas être modifié</p>
              </div>

              <div class="field">
                <label class="label">Ville cible *</label>
                <select [(ngModel)]="editScheduleData.target_city" class="input">
                  <option value="rouen">Rouen</option>
                  <option value="le_havre">Le Havre</option>
                  <option value="toulouse">Toulouse</option>
                </select>
              </div>

              @if (editScheduleData.task_type === 'batch-from-db') {
                <div class="grid-2">
                  <div class="field">
                    <label class="label">Limite</label>
                    <input type="number" [(ngModel)]="editScheduleData.limit" class="input" placeholder="500">
                  </div>
                  <div class="field">
                    <label class="label">Taille de batch</label>
                    <input type="number" [(ngModel)]="editScheduleData.batch_size" class="input" placeholder="50">
                  </div>
                </div>
              } @else {
                <div class="field">
                  <label class="label">IDs Utilisateurs (un par ligne) *</label>
                  <textarea [(ngModel)]="editUserIdsText" class="textarea" rows="5" placeholder="user1&#10;user2&#10;user3"></textarea>
                </div>
              }
            </div>

            <!-- Planification -->
            <div class="form-section">
              <h4 class="section-title">Planification</h4>

              <div class="field">
                <label class="label">Fréquence *</label>
                <select [(ngModel)]="editScheduleData.schedule_type" (ngModelChange)="onEditScheduleTypeChange()" class="input">
                  <option value="once">Une fois</option>
                  <option value="daily">Quotidien</option>
                  <option value="weekly">Hebdomadaire</option>
                  <option value="monthly">Mensuel</option>
                </select>
              </div>

              @if (editScheduleData.schedule_type === 'once') {
                <div class="field">
                  <label class="label">Date d'exécution *</label>
                  <input type="date" [(ngModel)]="editScheduleData.schedule_date" class="input">
                </div>
              }

              <div class="field">
                <label class="label">Heure d'exécution *</label>
                <input type="time" [(ngModel)]="editScheduleData.schedule_time" class="input">
              </div>

              @if (editScheduleData.schedule_type === 'weekly') {
                <div class="field">
                  <label class="label">Jours de la semaine *</label>
                  <div class="days-selector">
                    @for (day of weekDays; track day.value) {
                      <label class="day-checkbox">
                        <input type="checkbox" [checked]="isEditDaySelected(day.value)" (change)="toggleEditDay(day.value)">
                        <span>{{ day.label }}</span>
                      </label>
                    }
                  </div>
                </div>
              }
            </div>

            @if (editError()) {
              <div class="error">
                <svg class="error-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <span>{{ editError() }}</span>
              </div>
            }

            <div class="form-actions">
              <button class="btn-secondary" (click)="cancelEdit()">Annuler</button>
              <button class="btn-primary" (click)="submitEdit()" [disabled]="editing()">
                @if (editing()) {
                  <svg class="spinner" viewBox="0 0 24 24">
                    <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  </svg>
                  Modification...
                } @else {
                  Enregistrer les modifications
                }
              </button>
            </div>
          </div>
        </div>
      }

      <!-- Liste des planifications -->
      <div class="schedules-grid">
        @if (loading()) {
          <div class="loading">Chargement...</div>
        } @else if (schedules().length === 0) {
          <div class="empty-state">
            <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="empty-icon">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <h3 class="empty-title">Aucune planification</h3>
            <p class="empty-text">Créez votre première tâche planifiée pour automatiser vos synthèses</p>
          </div>
        } @else {
          @for (schedule of schedules(); track schedule.schedule_id) {
            <div class="schedule-card" [class.disabled]="!schedule.enabled">
              <div class="schedule-header">
                <div>
                  <h3 class="schedule-name">{{ schedule.name }}</h3>
                  @if (schedule.description) {
                    <p class="schedule-desc">{{ schedule.description }}</p>
                  }
                </div>
                <div class="schedule-status">
                  <span class="badge" [class]="schedule.enabled ? 'badge-active' : 'badge-inactive'">
                    {{ schedule.enabled ? 'Actif' : 'Inactif' }}
                  </span>
                </div>
              </div>

              <div class="schedule-info">
                <div class="info-item">
                  <svg class="info-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                  </svg>
                  <span>{{ getTaskTypeLabel(schedule.task_type) }}</span>
                </div>

                <div class="info-item">
                  <svg class="info-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                  </svg>
                  <span>{{ getCityLabel(schedule.target_city) }}</span>
                </div>

                <div class="info-item">
                  <svg class="info-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span>{{ getScheduleLabel(schedule) }}</span>
                </div>
              </div>

              @if (schedule.next_run && schedule.enabled) {
                <div class="next-run">
                  <strong>Prochaine exécution :</strong> {{ formatDateTime(schedule.next_run) }}
                </div>
              }

              @if (schedule.last_run) {
                <div class="last-run">
                  <strong>Dernière exécution :</strong> {{ formatDateTime(schedule.last_run) }}
                </div>
              }

              <div class="schedule-actions">
                <button class="btn-icon" (click)="toggleSchedule(schedule)" title="Activer/Désactiver">
                  @if (schedule.enabled) {
                    <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 9v6m4-6v6m7-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                  } @else {
                    <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                  }
                </button>

                <button class="btn-icon" (click)="editSchedule(schedule)" title="Modifier">
                  <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                  </svg>
                </button>

                <button class="btn-icon" (click)="viewHistory(schedule)" title="Voir l'historique">
                  <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </button>

                <button class="btn-icon btn-delete" (click)="confirmDelete(schedule)" title="Supprimer">
                  <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                </button>
              </div>

               @if (historyVisible(schedule.schedule_id)) {
                <div class="history-section">
                  <h4 class="history-title">Historique des exécutions</h4>
                  
                  @if (loadingHistory()) {
                    <div class="history-loading">Chargement...</div>
                  } @else if (history().length === 0) {
                    <div class="history-empty">Aucune exécution trouvée</div>
                  } @else {
                    <div class="history-list">
                      @for (exec of history(); track exec.execution_id) {
                        <div class="history-item">
                          <div class="history-header">
                            <span class="history-date">{{ formatDateTime(exec.started_at) }}</span>
                            <span class="badge" [class]="'badge-' + exec.status.toLowerCase()">
                              {{ exec.status }}
                            </span>
                          </div>
                          
                          @if (exec.task_id) {
                            <div class="history-task-id">
                              <code>{{ exec.task_id }}</code>
                              
                              @if (exec.status === 'SUCCESS' && exec.result_summary?.filename) {
                                <button 
                                  class="btn-download-small" 
                                  (click)="downloadExecutionViaHttp(exec)"
                                  [disabled]="downloadingTask() === exec.task_id">
                                  @if (downloadingTask() === exec.task_id) {
                                    <svg class="spinner-small" viewBox="0 0 24 24">
                                      <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                                    </svg>
                                  } @else {
                                    <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-4 h-4">
                                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                                            d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                                    </svg>
                                  }
                                  {{ exec.result_summary.filename }}
                                </button>
                              }
                            </div>
                          }

                          @if (exec.result_summary) {
                            <div class="history-summary">
                              <span>✅ {{ exec.result_summary.successful || 0 }} réussis</span>
                              <span>❌ {{ exec.result_summary.failed || 0 }} échecs</span>
                            </div>
                          }

                          @if (exec.error) {
                            <div class="history-error">❌ {{ exec.error }}</div>
                          }
                        </div>
                      }
                    </div>
                  }
                </div>
                }
            </div>
          }
        }
      </div>
    </div>
  `,
  styles: `
    .container { @apply p-6 space-y-6; }
    .header { @apply flex items-center justify-between mb-8; }
    .title { @apply text-3xl font-bold text-slate-800; }
    .subtitle { @apply text-slate-600 mt-1; }
    .btn-create { 
      @apply bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700
             flex items-center gap-2 font-medium shadow-lg transition-all;
    }
    .btn-close { @apply text-slate-400 hover:text-slate-600 text-2xl font-light; }

    .card { @apply bg-white rounded-xl shadow-lg p-6 mb-6; }
    .card-header { @apply flex items-center justify-between mb-6 pb-4 border-b; }
    .card-title { @apply text-xl font-bold text-slate-800; }

    .form { @apply space-y-6; }
    .form-section { @apply space-y-4; }
    .section-title { @apply text-lg font-semibold text-slate-700 mb-3; }
    .field { @apply space-y-2; }
    .label { @apply block text-sm font-medium text-slate-700; }
    .input, .textarea { 
      @apply w-full px-4 py-2 border border-slate-300 rounded-lg 
             focus:ring-2 focus:ring-blue-500 focus:border-transparent;
    }
    .grid-2 { @apply grid grid-cols-2 gap-4; }

    .days-selector { @apply flex flex-wrap gap-2; }
    .day-checkbox { 
      @apply flex items-center gap-2 px-4 py-2 border border-slate-300 rounded-lg
             cursor-pointer hover:bg-slate-50 transition-colors;
    }
    .day-checkbox input { @apply cursor-pointer; }

    .form-actions { @apply flex gap-3 justify-end pt-4 border-t; }
    .btn-primary { 
      @apply bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700
             disabled:opacity-50 flex items-center gap-2 font-medium;
    }
    .btn-secondary { 
      @apply bg-slate-100 text-slate-700 px-6 py-3 rounded-lg hover:bg-slate-200
             font-medium;
    }

    .spinner { 
      @apply animate-spin h-5 w-5;
      fill: none;
      stroke: currentColor;
      stroke-width: 4;
      stroke-dasharray: 50;
      stroke-dashoffset: 25;
    }

    .error { 
      @apply flex items-center gap-2 p-4 bg-red-50 border border-red-200 
             rounded-lg text-red-800;
    }
    .help-text { 
      @apply text-xs text-slate-500 mt-1; 
    }
    .error-icon { @apply w-5 h-5 flex-shrink-0; }

    .schedules-grid { @apply grid gap-4; }
    .loading { @apply text-center py-12 text-slate-600; }

    .empty-state { @apply text-center py-12; }
    .empty-icon { @apply w-16 h-16 mx-auto text-slate-300 mb-4; }
    .empty-title { @apply text-xl font-semibold text-slate-700 mb-2; }
    .empty-text { @apply text-slate-500; }

    .schedule-card { 
      @apply bg-white rounded-xl shadow-md p-6 border-l-4 border-blue-500
             hover:shadow-lg transition-all;
    }
    .schedule-card.disabled { @apply border-slate-300 opacity-75; }

    .schedule-header { @apply flex items-start justify-between mb-4; }
    .schedule-name { @apply text-lg font-bold text-slate-800; }
    .schedule-desc { @apply text-sm text-slate-600 mt-1; }
    .schedule-status { @apply flex-shrink-0; }

    .badge { @apply px-3 py-1 rounded-full text-sm font-medium; }
    .badge-active { @apply bg-green-100 text-green-800; }
    .badge-inactive { @apply bg-slate-100 text-slate-600; }

    .schedule-info { @apply flex flex-wrap gap-4 mb-4; }
    .info-item { @apply flex items-center gap-2 text-sm text-slate-600; }
    .info-icon { @apply w-4 h-4; }

    .next-run, .last-run { @apply text-sm text-slate-600 mb-2; }

    .schedule-actions { @apply flex gap-2 pt-4 border-t; }
    .btn-icon { 
      @apply p-2 rounded-lg hover:bg-slate-100 transition-colors text-slate-600;
    }
    .btn-icon svg { @apply w-5 h-5; }
    .btn-delete { @apply hover:bg-red-50 hover:text-red-600; }

    /* ✅ NOUVEAU : Styles historique */
    .history-section { 
      @apply mt-4 pt-4 border-t border-slate-200 space-y-3;
    }
    .history-title { 
      @apply text-sm font-semibold text-slate-700 mb-3;
    }
    .history-loading, .history-empty { 
      @apply text-center py-4 text-slate-500 text-sm;
    }
    .history-list { 
      @apply space-y-2;
    }
    .history-item { 
      @apply bg-slate-50 rounded-lg p-3 space-y-2;
    }
    .history-header { 
      @apply flex items-center justify-between;
    }
    .history-date { 
      @apply text-xs text-slate-600 font-mono;
    }
    .history-task-id { 
      @apply text-xs text-slate-500 font-mono flex items-center gap-2 flex-wrap;
    }
    .history-error { 
      @apply text-xs text-red-600;
    }
    .btn-download-small {
      @apply bg-blue-500 text-white px-3 py-1 rounded text-xs
             hover:bg-blue-600 disabled:opacity-50
             flex items-center gap-1 transition-colors;
    }
    .spinner-small {
      @apply animate-spin h-3 w-3;
      fill: none;
      stroke: currentColor;
      stroke-width: 4;
      stroke-dasharray: 50;
      stroke-dashoffset: 25;
    }
    .history-summary { 
      @apply flex gap-3 text-xs mt-2; 
    }
    .history-summary span { 
      @apply px-2 py-1 bg-slate-100 rounded; 
    }
    .badge-success { @apply bg-green-100 text-green-800; }
    .badge-failure { @apply bg-red-100 text-red-800; }
    .badge-started { @apply bg-blue-100 text-blue-800; }
    .badge-timeout { @apply bg-orange-100 text-orange-800; }
  `,
})
export class ScheduledTasksComponent implements OnInit, OnDestroy {
  private schedulerService = inject(SchedulerService);

  schedules = signal<ScheduleConfig[]>([]);
  loading = signal(true);
  creatingSchedule = signal(false);
  creating = signal(false);
  createError = signal<string | null>(null);

  editingSchedule = signal(false);
  editing = signal(false);
  editError = signal<string | null>(null);
  currentEditId = signal<string | null>(null);

  // Formulaire
  newSchedule: ScheduleCreateRequest = this.getEmptySchedule();
  editScheduleData: ScheduleCreateRequest = this.getEmptySchedule(); 
  userIdsText = '';
  editUserIdsText = ''; 

  history = signal<ExecutionHistory[]>([]);
  loadingHistory = signal(false);
  visibleHistoryId = signal<string | null>(null);
  downloadingTask = signal<string | null>(null);

  weekDays = [
    { value: 0, label: 'Lun' },
    { value: 1, label: 'Mar' },
    { value: 2, label: 'Mer' },
    { value: 3, label: 'Jeu' },
    { value: 4, label: 'Ven' },
    { value: 5, label: 'Sam' },
    { value: 6, label: 'Dim' },
  ];

  private refreshInterval: any;

  ngOnInit() {
    this.loadSchedules();
    this.refreshInterval = setInterval(() => this.loadSchedules(), 30000);
  }

  ngOnDestroy() {
    if (this.refreshInterval) {
      clearInterval(this.refreshInterval);
    }
  }

  loadSchedules() {
    this.schedulerService.listSchedules().subscribe({
      next: (data) => {
        this.schedules.set(data);
        this.loading.set(false);
      },
      error: (err) => {
        console.error('Erreur chargement planifications:', err);
        this.loading.set(false);
      }
    });
  }

  showCreateForm() {
    this.creatingSchedule.set(true);
    this.newSchedule = this.getEmptySchedule();
    this.userIdsText = '';
    this.createError.set(null);
  }

  cancelCreate() {
    this.creatingSchedule.set(false);
    this.createError.set(null);
  }

  submitCreate() {
    this.createError.set(null);

    // Validation
    if (!this.newSchedule.name?.trim()) {
      this.createError.set('Le nom est requis');
      return;
    }

    if (!this.newSchedule.schedule_time) {
      this.createError.set('L\'heure est requise');
      return;
    }

    if (this.newSchedule.schedule_type === 'once' && !this.newSchedule.schedule_date) {
      this.createError.set('La date est requise pour une exécution unique');
      return;
    }

    if (this.newSchedule.schedule_type === 'weekly' && (!this.newSchedule.schedule_days || this.newSchedule.schedule_days.length === 0)) {
      this.createError.set('Sélectionnez au moins un jour de la semaine');
      return;
    }

    // Convertir l'heure locale en UTC
    const utcTime = this.convertLocalTimeToUTC(
      this.newSchedule.schedule_time,
      this.newSchedule.schedule_date
    );
    
    console.log(`🕐 Conversion création: ${this.newSchedule.schedule_time} (local) → ${utcTime} (UTC)`);
    
    // Préparer user_ids si batch-synthesis
    if (this.newSchedule.task_type === 'batch-synthesis') {
      const ids = this.userIdsText.split('\n')
        .map(id => id.trim())
        .filter(id => id.length > 0);
      
      if (ids.length === 0) {
        this.createError.set('Au moins un ID utilisateur est requis');
        return;
      }

      this.newSchedule.user_ids = ids;
    }

    const requestData: ScheduleCreateRequest = {
      ...this.newSchedule,
      schedule_time: utcTime
    };

    this.creating.set(true);

    this.schedulerService.createSchedule(requestData).subscribe({
      next: (schedule) => {
        console.log('✅ Planification créée:', schedule);
        this.creating.set(false);
        this.creatingSchedule.set(false);
        this.loadSchedules();
      },
      error: (err) => {
        this.creating.set(false);
        this.createError.set(err?.error?.detail || 'Erreur lors de la création');
      }
    });
  }

  toggleSchedule(schedule: ScheduleConfig) {
    this.schedulerService.toggleSchedule(schedule.schedule_id).subscribe({
      next: () => this.loadSchedules(),
      error: (err) => console.error('Erreur toggle:', err)
    });
  }

  editSchedule(schedule: ScheduleConfig) {
    this.creatingSchedule.set(false);
    this.currentEditId.set(schedule.schedule_id);
    
    // Convertir l'heure UTC en locale pour affichage
    const localTime = this.convertUTCTimeToLocal(
      schedule.schedule_time,
      schedule.schedule_date
    );
    
    console.log(`🕐 Affichage édition: ${schedule.schedule_time} (UTC) → ${localTime} (local)`);
    
    this.editScheduleData = {
      name: schedule.name,
      description: schedule.description || '',
      task_type: schedule.task_type as 'batch-synthesis' | 'batch-from-db',
      target_city: schedule.target_city,
      limit: schedule.limit || 500,
      offset: schedule.offset || 0,
      batch_size: schedule.batch_size || 50,
      user_ids: schedule.user_ids || undefined,
      schedule_type: schedule.schedule_type as 'once' | 'daily' | 'weekly' | 'monthly',
      schedule_time: localTime,
      schedule_days: schedule.schedule_days || undefined,
      schedule_date: schedule.schedule_date || undefined
    };
    
    if (schedule.task_type === 'batch-synthesis' && schedule.user_ids) {
      this.editUserIdsText = schedule.user_ids.join('\n');
    } else {
      this.editUserIdsText = '';
    }
    
    this.editingSchedule.set(true);
    this.editError.set(null);
  }

  confirmDelete(schedule: ScheduleConfig) {
    if (confirm(`Supprimer la planification "${schedule.name}" ?`)) {
      this.schedulerService.deleteSchedule(schedule.schedule_id).subscribe({
        next: () => this.loadSchedules(),
        error: (err) => console.error('Erreur suppression:', err)
      });
    }
  }

  onScheduleTypeChange() {
    if (this.newSchedule.schedule_type !== 'once') {
      this.newSchedule.schedule_date = undefined;
    }
    if (this.newSchedule.schedule_type !== 'weekly') {
      this.newSchedule.schedule_days = undefined;
    }
  }

  isDaySelected(day: number): boolean {
    return this.newSchedule.schedule_days?.includes(day) || false;
  }

  toggleDay(day: number) {
    if (!this.newSchedule.schedule_days) {
      this.newSchedule.schedule_days = [];
    }

    const index = this.newSchedule.schedule_days.indexOf(day);
    if (index > -1) {
      this.newSchedule.schedule_days.splice(index, 1);
    } else {
      this.newSchedule.schedule_days.push(day);
    }
  }

  getTaskTypeLabel(type: string): string {
    return type === 'batch-from-db' ? 'Batch DB' : 'Batch Manuel';
  }

  getCityLabel(city: string): string {
    const cities: Record<string, string> = {
      'rouen': 'Rouen',
      'le_havre': 'Le Havre',
      'toulouse': 'Toulouse'
    };
    return cities[city] || city;
  }

  getScheduleLabel(schedule: ScheduleConfig): string {
    const localTime = this.convertUTCTimeToLocal(
      schedule.schedule_time,
      schedule.schedule_date
    );
    
    if (schedule.schedule_type === 'once') {
      return `Une fois le ${schedule.schedule_date} à ${localTime}`;
    } else if (schedule.schedule_type === 'daily') {
      return `Tous les jours à ${localTime}`;
    } else if (schedule.schedule_type === 'weekly') {
      const days = schedule.schedule_days?.map(d => this.weekDays[d].label).join(', ');
      return `${days} à ${localTime}`;
    } else if (schedule.schedule_type === 'monthly') {
      return `Mensuel à ${localTime}`;
    }
    
    return 'Non configuré';
  }

  formatDateTime(isoString: string): string {
    const date = new Date(isoString);
    return date.toLocaleString('fr-FR', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  }

  private getEmptySchedule(): ScheduleCreateRequest {
    return {
      name: '',
      description: '',
      task_type: 'batch-from-db',
      target_city: 'rouen',
      limit: 500,
      batch_size: 50,
      schedule_type: 'daily',
      schedule_time: '09:00'
    };
  }

  cancelEdit() {
    this.editingSchedule.set(false);
    this.editError.set(null);
    this.currentEditId.set(null);
  }

  submitEdit() {
    this.editError.set(null);

    const scheduleId = this.currentEditId();
    if (!scheduleId) {
      this.editError.set('ID de planification manquant');
      return;
    }

    // Validation
    if (!this.editScheduleData.name?.trim()) {
      this.editError.set('Le nom est requis');
      return;
    }

    if (!this.editScheduleData.schedule_time) {
      this.editError.set('L\'heure est requise');
      return;
    }

    if (this.editScheduleData.schedule_type === 'once' && !this.editScheduleData.schedule_date) {
      this.editError.set('La date est requise pour une exécution unique');
      return;
    }

    if (this.editScheduleData.schedule_type === 'weekly' && (!this.editScheduleData.schedule_days || this.editScheduleData.schedule_days.length === 0)) {
      this.editError.set('Sélectionnez au moins un jour de la semaine');
      return;
    }

    // Convertir l'heure locale en UTC
    const utcTime = this.convertLocalTimeToUTC(
      this.editScheduleData.schedule_time,
      this.editScheduleData.schedule_date
    );
    
    console.log(`🕐 Conversion édition: ${this.editScheduleData.schedule_time} (local) → ${utcTime} (UTC)`);

    // Préparer user_ids si batch-synthesis
    if (this.editScheduleData.task_type === 'batch-synthesis') {
      const ids = this.editUserIdsText.split('\n')
        .map(id => id.trim())
        .filter(id => id.length > 0);
      
      if (ids.length === 0) {
        this.editError.set('Au moins un ID utilisateur est requis');
        return;
      }

      this.editScheduleData.user_ids = ids;
    }

    this.editing.set(true);

    const updateRequest: ScheduleUpdateRequest = {
      name: this.editScheduleData.name,
      description: this.editScheduleData.description,
      target_city: this.editScheduleData.target_city,
      limit: this.editScheduleData.limit,
      offset: this.editScheduleData.offset,
      batch_size: this.editScheduleData.batch_size,
      user_ids: this.editScheduleData.user_ids,
      schedule_type: this.editScheduleData.schedule_type,
      schedule_time: utcTime,
      schedule_days: this.editScheduleData.schedule_days,
      schedule_date: this.editScheduleData.schedule_date
    };

    this.schedulerService.updateSchedule(scheduleId, updateRequest).subscribe({
      next: (schedule) => {
        console.log('✅ Planification modifiée:', schedule);
        this.editing.set(false);
        this.editingSchedule.set(false);
        this.currentEditId.set(null);
        this.loadSchedules();
      },
      error: (err) => {
        console.error('❌ Erreur modification:', err);
        this.editing.set(false);
        const errorMsg = err?.error?.detail || err?.error?.message || err?.message || 'Erreur lors de la modification';
        this.editError.set(errorMsg);
      }
    });
  }

  onEditScheduleTypeChange() {
    if (this.editScheduleData.schedule_type !== 'once') {
      this.editScheduleData.schedule_date = undefined;
    }
    if (this.editScheduleData.schedule_type !== 'weekly') {
      this.editScheduleData.schedule_days = undefined;
    }
  }

  isEditDaySelected(day: number): boolean {
    return this.editScheduleData.schedule_days?.includes(day) || false;
  }

  toggleEditDay(day: number) {
    if (!this.editScheduleData.schedule_days) {
      this.editScheduleData.schedule_days = [];
    }

    const index = this.editScheduleData.schedule_days.indexOf(day);
    if (index > -1) {
      this.editScheduleData.schedule_days.splice(index, 1);
    } else {
      this.editScheduleData.schedule_days.push(day);
    }
  }

  /**
   * ✅ CORRIGÉ : Convertit une heure locale en UTC en tenant compte de la date
   * @param localTime - Heure locale (HH:MM)
   * @param scheduleDate - Date de planification (YYYY-MM-DD) optionnelle
   */
  private convertLocalTimeToUTC(localTime: string, scheduleDate?: string): string {
    const [hours, minutes] = localTime.split(':').map(Number);
    
    // Utiliser la date de planification si disponible, sinon aujourd'hui
    const date = scheduleDate ? new Date(scheduleDate + 'T00:00:00') : new Date();
    date.setHours(hours, minutes, 0, 0);
    
    const utcHours = date.getUTCHours();
    const utcMinutes = date.getUTCMinutes();
    
    return `${String(utcHours).padStart(2, '0')}:${String(utcMinutes).padStart(2, '0')}`;
  }

  /**
   * ✅ CORRIGÉ : Convertit une heure UTC en locale en tenant compte de la date
   * @param utcTime - Heure UTC (HH:MM)
   * @param scheduleDate - Date de planification (YYYY-MM-DD) optionnelle
   */
  private convertUTCTimeToLocal(utcTime: string, scheduleDate?: string): string {
    const [hours, minutes] = utcTime.split(':').map(Number);
    
    // Utiliser la date de planification si disponible, sinon aujourd'hui
    const date = scheduleDate ? new Date(scheduleDate + 'T00:00:00Z') : new Date();
    date.setUTCHours(hours, minutes, 0, 0);
    
    const localHours = date.getHours();
    const localMinutes = date.getMinutes();
    
    return `${String(localHours).padStart(2, '0')}:${String(localMinutes).padStart(2, '0')}`;
  }

 /**
   * Afficher/masquer l'historique d'une planification
   */
  viewHistory(schedule: ScheduleConfig) {
    const currentlyVisible = this.visibleHistoryId();
    
    if (currentlyVisible === schedule.schedule_id) {
      this.visibleHistoryId.set(null);
      this.history.set([]);
    } else {
      this.visibleHistoryId.set(schedule.schedule_id);
      
      // ✅ AJOUT : Attendre 500ms que l'historique soit écrit dans Redis
      setTimeout(() => {
        this.loadHistory(schedule.schedule_id);
      }, 2000);
    }
  }

  /**
   * Charge l'historique des exécutions d'une planification
   */
  loadHistory(scheduleId: string) {
    this.loadingHistory.set(true);
    
    console.log(`📜 Chargement historique pour schedule_id: ${scheduleId}`);
    
    this.schedulerService.getExecutionHistory(scheduleId, 20).subscribe({
      next: (data) => {
        console.log(`✅ Historique reçu: ${data.length} entrées`, data);
        
        // Log détaillé de chaque entrée
        data.forEach((exec, idx) => {
          const filename = exec.result_summary?.filename || 'N/A';
          console.log(`  [${idx}] ${exec.execution_id} - ${exec.status} - filename: ${filename}`);
        });
        
        this.history.set(data);
        this.loadingHistory.set(false);
      },
      error: (err) => {
        console.error('❌ Erreur chargement historique:', err);
        console.error('   Status:', err.status);
        console.error('   Message:', err.message);
        console.error('   Full error:', err);
        
        this.loadingHistory.set(false);
        this.history.set([]);
        
        // Afficher une alerte à l'utilisateur
        alert(`Erreur de chargement de l'historique: ${err.message || 'Erreur inconnue'}`);
      }
    });
  }

  /**
   * Télécharger le fichier Excel d'une exécution terminée
   * Utilise result_summary.filename de l'historique d'exécution
   */
  downloadExecution(execution: ExecutionHistory) {
    console.log(`📥 Tentative téléchargement:`, execution);
    
    this.downloadingTask.set(execution.task_id);
    
    // ✅ Vérifier result_summary
    if (!execution.result_summary) {
      console.error('❌ Pas de result_summary:', execution);
      alert('Erreur : Aucun résultat disponible pour cette exécution');
      this.downloadingTask.set(null);
      return;
    }
    
    // ✅ Extraire le filename
    const filename = execution.result_summary.filename;
    console.log(`📂 Filename extrait: ${filename}`);
    
    if (!filename) {
      console.error('❌ Pas de filename dans result_summary:', execution.result_summary);
      alert('Erreur : Nom de fichier non disponible dans l\'historique');
      this.downloadingTask.set(null);
      return;
    }
    
    try {
      // ✅ Construire l'URL complète
      const url = this.schedulerService.getOutputFileUrl(filename);
      console.log(`🔗 URL de téléchargement: ${url}`);
      
      // ✅ Méthode 1 : Utiliser window.open (plus fiable)
      // Ouvre dans un nouvel onglet, puis se ferme automatiquement
      window.open(url, '_blank');
      
      // Alternative : Méthode 2 avec <a> tag
      /*
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.target = '_blank';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      */
      
      console.log(`✅ Téléchargement lancé: ${filename}`);
      
      // Reset après un court délai
      setTimeout(() => {
        this.downloadingTask.set(null);
      }, 1000);
      
    } catch (error) {
      console.error('❌ Erreur lors du téléchargement:', error);
      alert(`Erreur de téléchargement: ${error}`);
      this.downloadingTask.set(null);
    }
  }

  /**
 * ✅ NOUVELLE MÉTHODE : Téléchargement via HTTP
 * Alternative si window.open ne fonctionne pas
 */
  downloadExecutionViaHttp(execution: ExecutionHistory) {
   console.log(`📥 Téléchargement sécurisé:`, execution);
    
    this.downloadingTask.set(execution.task_id);
    
    const filename = execution.result_summary?.filename;
    
    if (!filename) {
      console.error('❌ Pas de filename');
      alert('Nom de fichier non disponible');
      this.downloadingTask.set(null);
      return;
    }
    
    console.log(`📂 Téléchargement de: ${filename}`);
    
    // ✅ Utiliser le service qui inclut automatiquement le token JWT via l'intercepteur
    this.schedulerService.downloadOutputFile(filename).subscribe({
      next: (blob) => {
        console.log(`✅ Fichier reçu: ${blob.size} bytes`);
        
        // Créer un blob URL et déclencher le téléchargement
        const blobUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = blobUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        
        // Nettoyage après un court délai
        setTimeout(() => {
          document.body.removeChild(a);
          URL.revokeObjectURL(blobUrl);
        }, 100);
        
        console.log('✅ Téléchargement terminé');
        this.downloadingTask.set(null);
      },
      error: (err) => {
        console.error('❌ Erreur téléchargement:', err);
        
        if (err.status === 401) {
          alert('Session expirée. Veuillez vous reconnecter.');
        } else if (err.status === 404) {
          alert(`Fichier introuvable: ${filename}`);
        } else if (err.status === 403) {
          alert('Accès refusé. Vérifiez vos permissions.');
        } else {
          alert(`Erreur de téléchargement: ${err.status} ${err.statusText || 'Erreur inconnue'}`);
        }
        
        this.downloadingTask.set(null);
      }
    });
  }

  /**
 * ✅ MÉTHODE DE DEBUG : Vérifier les clés Redis
 */
  debugRedisKeys() {
    console.log('🔍 Debug Redis...');
    
    // Appel à l'endpoint de debug
    this.schedulerService['http'].get(
      `${this.schedulerService['baseUrl']}/scheduled-tasks/debug/redis-keys`
    ).subscribe({
      next: (data: any) => {
        console.log('✅ Clés Redis trouvées:', data);
        console.table(data.keys);
        
        if (data.samples && data.samples.length > 0) {
          console.log('📊 Exemples de données:');
          data.samples.forEach((sample: any, idx: number) => {
            console.log(`  [${idx}] ${sample.key}:`, sample.data);
          });
        }
      },
      error: (err) => {
        console.error('❌ Erreur debug Redis:', err);
      }
    });
  }

  

  /**
   * Vérifie si l'historique est visible pour une planification
   */
  historyVisible(scheduleId: string): boolean {
    return this.visibleHistoryId() === scheduleId;
  }
}