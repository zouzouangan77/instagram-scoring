// src/app/interceptors/maintenance.interceptor.ts
import { HttpInterceptorFn, HttpErrorResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

export const maintenanceInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      // 🔥 Si on reçoit une 503 (maintenance), rediriger
      if (error.status === 503 && error.error?.error?.type === 'maintenance_mode') {
        console.log('🚧 Mode maintenance détecté, redirection...');
        router.navigate(['/maintenance']);
      }
      
      return throwError(() => error);
    })
  );
};