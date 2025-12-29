import { Component, signal,ChangeDetectionStrategy,inject,computed } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { CommonModule } from '@angular/common';
import { AuthService } from '../../services/auth.service';

interface NavItem {
  label: string;
  path: string;
  icon: string;
  children?: NavItem[];
}

@Component({
  selector: 'app-sidebar',

  imports: [CommonModule, RouterLink, RouterLinkActive],
  template: `
    <aside class="sidebar">
      <div class="sidebar-header">
        <div class="logo">
          <svg
            class="logo-icon"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"
            />
          </svg>
          <h1 class="logo-text">Instagram Scoring</h1>
        </div>
      </div>
       
      <nav class="nav-menu">
        @for (item of visibleNavItems(); track item.path) {
          <div class="nav-item-wrapper">
            <a
              [routerLink]="item.path"
              routerLinkActive="active"
              class="nav-item"
              [class.has-children]="item.children"
            >
              <svg class="nav-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  [attr.d]="item.icon"
                />
              </svg>
              <span class="nav-label">{{ item.label }}</span>
            </a>
            @if (item.children) {
              <div class="nav-children">
                @for (child of item.children; track child.path) {
                  <a
                    [routerLink]="child.path"
                    routerLinkActive="active"
                    class="nav-child"
                  >
                    {{ child.label }}
                  </a>
                }
              </div>
            }
          </div>
        }
      </nav>
    </aside>
  `,
  styles: `
    .sidebar {
      @apply flex flex-col h-screen bg-gradient-to-b from-slate-900 to-slate-800
             text-white w-64 shadow-2xl;
    }

    .sidebar-header {
      @apply p-6 border-b border-slate-700;
    }

    .logo {
      @apply flex items-center gap-3;
    }

    .logo-icon {
      @apply w-8 h-8 text-blue-400;
    }

    .logo-text {
      @apply text-xl font-bold bg-gradient-to-r from-blue-400 to-cyan-400
             bg-clip-text text-transparent;
    }

    .nav-menu {
      @apply flex-1 overflow-y-auto py-4 px-3;
    }

    .nav-item-wrapper {
      @apply mb-1;
    }

    .nav-item {
      @apply flex items-center gap-3 px-4 py-3 rounded-lg
             hover:bg-slate-700/50 transition-all duration-200
             text-slate-300 hover:text-white cursor-pointer;
    }

    .nav-item.active {
      @apply bg-gradient-to-r from-blue-600 to-cyan-600 text-white shadow-lg;
    }

    .nav-icon {
      @apply w-5 h-5;
    }

    .nav-label {
      @apply text-sm font-medium;
    }

    .nav-children {
      @apply ml-8 mt-1 space-y-1;
    }

    .nav-child {
      @apply block px-4 py-2 text-sm text-slate-400
             hover:text-white hover:bg-slate-700/30
             rounded-md transition-colors;
    }

    .nav-child.active {
      @apply text-blue-400 bg-slate-700/30;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SidebarComponent {

  private authService = inject(AuthService);
  isAdmin = computed(() => {
    const user = this.authService.getCurrentUser();
    return user?.roles?.includes('ADMIN') || false;
  });
  navItems = signal<NavItem[]>([
    {
      label: 'Dashboard',
      path: '/dashboard',
      icon: 'M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6',
    },
    {
      label: 'Scoring',
      path: '/scoring',
      icon: 'M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z',
      children: [
        { label: 'Individuel', path: '/scoring/individual', icon: '' },
        { label: 'Batch', path: '/scoring/batch', icon: '' },
      ],
    },
    {
      label: 'Synthèse',
      path: '/synthesis',
      icon: 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z',
      children: [
        { label: 'Individuel', path: '/synthesis/individual', icon: '' },
        { label: 'Batch', path: '/synthesis/batch', icon: '' },
      ],
    },
    {
      label: 'Planification des Tâches',
      path: '/scheduled-tasks',
      icon: 'M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z',
    },
    {
      label: 'Système',
      path: '/monitoring',
      icon: 'M9 3v2m6-2v2M9 19v2m6-2v2M5 9H3m2 6H3m18-6h-2m2 6h-2M7 19h10a2 2 0 002-2V7a2 2 0 00-2-2H7a2 2 0 00-2 2v10a2 2 0 002 2zM9 9h6v6H9V9z',
      children: [
        { label: 'Monitoring', path: '/systeme/monitoring', icon: '' },
        { label: 'Redis', path: '/systeme/redis', icon: '' },
      ],
    },
    {
      label: 'Administration',
      path: '/admin',
      icon: 'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z M15 12a3 3 0 11-6 0 3 3 0 016 0z',
    },
  ]);
  visibleNavItems = computed(() => {
    const isAdminUser = this.isAdmin();
    return this.navItems().filter(item => {
      // Si c'est l'item Administration, ne l'afficher que si admin
      if (item.path === '/admin' || item.path === '/monitoring') {
        return isAdminUser;
      }
      return true;
    });
  });
}
