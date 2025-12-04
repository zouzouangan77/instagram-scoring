import { Component, signal ,ChangeDetectionStrategy} from '@angular/core';
import { CommonModule } from '@angular/common';
import { MonitoringService } from '../../services/monitoring.service';

@Component({
  selector: 'app-header',
  imports: [CommonModule],
  template: `
    <header class="header">
      <div class="header-content">
        <div class="header-left">
          <h2 class="page-title">{{ pageTitle() }}</h2>
        </div>

        <div class="header-right">
          <!-- Health Status -->
          <div class="health-status" [class]="'status-' + healthStatus()">
            <div class="status-dot"></div>
            <span class="status-text">{{ healthStatusText() }}</span>
          </div>

          <!-- Notifications -->
          <button class="icon-button" title="Notifications">
            <svg class="icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path
                stroke-linecap="round"
                stroke-linejoin="round"
                stroke-width="2"
                d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"
              />
            </svg>
          </button>

          <!-- User Menu -->
          <div class="user-menu">
            <div class="user-avatar">
              <svg class="icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"
                />
              </svg>
            </div>
          </div>
        </div>
      </div>
    </header>
  `,
  styles: `
    .header {
      @apply bg-white border-b border-slate-200 sticky top-0 z-10 shadow-sm;
    }

    .header-content {
      @apply flex items-center justify-between px-8 py-4;
    }

    .header-left {
      @apply flex items-center gap-4;
    }

    .page-title {
      @apply text-2xl font-bold text-slate-800;
    }

    .header-right {
      @apply flex items-center gap-4;
    }

    .health-status {
      @apply flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium;
    }

    .status-healthy {
      @apply bg-green-50 text-green-700;
    }

    .status-warning {
      @apply bg-yellow-50 text-yellow-700;
    }

    .status-error {
      @apply bg-red-50 text-red-700;
    }

    .status-dot {
      @apply w-2 h-2 rounded-full animate-pulse;
    }

    .status-healthy .status-dot {
      @apply bg-green-500;
    }

    .status-warning .status-dot {
      @apply bg-yellow-500;
    }

    .status-error .status-dot {
      @apply bg-red-500;
    }

    .status-text {
      @apply font-medium;
    }

    .icon-button {
      @apply p-2 rounded-lg hover:bg-slate-100 transition-colors relative;
    }

    .icon {
      @apply w-6 h-6 text-slate-600;
    }

    .user-menu {
      @apply flex items-center gap-3 cursor-pointer;
    }

    .user-avatar {
      @apply w-10 h-10 rounded-full bg-gradient-to-br from-blue-500 to-cyan-500
             flex items-center justify-center;
    }

    .user-avatar .icon {
      @apply text-white w-6 h-6;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HeaderComponent {
  pageTitle = signal('Dashboard');
  healthStatus = signal<'healthy' | 'warning' | 'error'>('healthy');
  healthStatusText = signal('System Healthy');

  constructor(private monitoringService: MonitoringService) {
    this.checkHealth();
    //setInterval(() => this.checkHealth(), 30000);
  }

  private checkHealth() {
    this.monitoringService.healthCheck().subscribe({
      next: (response) => {
        this.healthStatus.set(response.status);
        this.healthStatusText.set(
          response.status === 'healthy'
            ? 'System Healthy'
            : response.status === 'warning'
              ? 'System Warning'
              : 'System Error'
        );
      },
      error: () => {
        this.healthStatus.set('error');
        this.healthStatusText.set('Connection Error');
      },
    });
  }
}
