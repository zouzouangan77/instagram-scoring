import { Component, signal, ChangeDetectionStrategy, inject, HostListener } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MonitoringService } from '../../services/monitoring.service';
import { AuthService, User } from '../../services/auth.service';
import { Observable, Subject } from 'rxjs';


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

          <!-- User Menu with Dropdown -->
          <div class="user-menu-container">
            <button 
              class="user-menu"
              (click)="toggleUserMenu()"
              title="Menu utilisateur">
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
              @if (currentUser()) {
                <div class="user-info">
                  <span class="user-name">{{ currentUser()?.firstname +' '+ currentUser()?.firstname  }}</span>
                  <span class="user-role">{{ currentUser()?.roles }}</span>
                </div>
              }
              <svg class="chevron-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
              </svg>
            </button>

            <!-- Dropdown Menu -->
            @if (showUserMenu()) {
              <div class="dropdown-menu" [class.show]="showUserMenu()">
                <div class="dropdown-header">
                  <div class="dropdown-user-info">
                    <span class="dropdown-username">{{ currentUser()?.firstname +' '+ currentUser()?.firstname  }}</span>
                    <span class="dropdown-email">{{ currentUser()?.email }}</span>
                  </div>
                </div>
                
                <div class="dropdown-divider"></div>
                
                <button class="dropdown-item" (click)="logout()">
                  <svg class="dropdown-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path
                      stroke-linecap="round"
                      stroke-linejoin="round"
                      stroke-width="2"
                      d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"
                    />
                  </svg>
                  <span>Déconnexion</span>
                </button>
              </div>
            }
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

    /* User Menu Styles */
    .user-menu-container {
      @apply relative;
    }

    .user-menu {
      @apply flex items-center gap-3 cursor-pointer px-3 py-2 rounded-lg
             hover:bg-slate-50 transition-colors;
    }

    .user-avatar {
      @apply w-10 h-10 rounded-full bg-gradient-to-br from-blue-500 to-cyan-500
             flex items-center justify-center flex-shrink-0;
    }

    .user-avatar .icon {
      @apply text-white w-6 h-6;
    }

    .user-info {
      @apply flex flex-col items-start;
    }

    .user-name {
      @apply text-sm font-semibold text-slate-800;
    }

    .user-role {
      @apply text-xs text-slate-500 capitalize;
    }

    .chevron-icon {
      @apply w-4 h-4 text-slate-400 transition-transform;
    }

    .dropdown-menu {
      @apply absolute right-0 mt-2 w-64 bg-white rounded-lg shadow-lg border border-slate-200
          py-2 z-50 opacity-0 translate-y-2 transition-all duration-200 ease-out;
    }

:host ::ng-deep .dropdown-menu.show {
  @apply opacity-100 translate-y-0;
}

    .dropdown-header {
      @apply px-4 py-3;
    }

    .dropdown-user-info {
      @apply flex flex-col;
    }

    .dropdown-username {
      @apply text-sm font-semibold text-slate-800;
    }

    .dropdown-email {
      @apply text-xs text-slate-500 mt-0.5;
    }

    .dropdown-divider {
      @apply border-t border-slate-200 my-2;
    }

    .dropdown-item {
      @apply w-full flex items-center gap-3 px-4 py-2.5 text-sm text-slate-700
             hover:bg-slate-50 transition-colors cursor-pointer;
    }

    .dropdown-item:hover {
      @apply text-red-600;
    }

    .dropdown-icon {
      @apply w-5 h-5;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HeaderComponent {
  private monitoringService = inject(MonitoringService);
  private authService = inject(AuthService);
   private destroy$ = new Subject<void>();

  pageTitle = signal('Dashboard');
  healthStatus = signal<'healthy' | 'warning' | 'error'>('healthy');
  healthStatusText = signal('System Healthy');
  showUserMenu = signal(false);
  currentUser = signal<User | null>(this.authService.getCurrentUser());


  constructor() {
    this.checkHealth();
    
    // S'abonner aux changements d'utilisateur
  }

  ngOnDestroy() {
    this.destroy$.next();
    this.destroy$.complete();
  }

  toggleUserMenu() {
    this.showUserMenu.update(show => !show);
  }

  @HostListener('document:click', ['$event'])
  onClickOutside(event: Event) {
    const clickedInside = (event.target as HTMLElement).closest('.user-menu-container');
    if (!clickedInside) {
      this.showUserMenu.set(false);
    }
  }


  logout() {
    this.showUserMenu.set(false);
    this.authService.logout();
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