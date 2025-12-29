import { Component, OnInit } from '@angular/core';
import { FormBuilder, FormGroup, Validators, ReactiveFormsModule } from '@angular/forms';
import { Router, ActivatedRoute } from '@angular/router';
import { CommonModule } from '@angular/common';
import { AuthService, LoginRequest } from '../../services/auth.service';

@Component({
  selector: 'app-login',
  standalone: true, // ✅ Ajoutez standalone
  imports: [
    CommonModule,
    ReactiveFormsModule,
  ],
  templateUrl: './login.component.html',
  styleUrls: ['./login.component.css']
})
export class LoginComponent implements OnInit {
  loginForm!: FormGroup;
  loading = false;
  submitted = false;
  error: string | null = null;
  returnUrl: string | null = null;

  constructor(
    private formBuilder: FormBuilder,
    private route: ActivatedRoute,
    private router: Router,
    private authService: AuthService
  ) {}

  ngOnInit(): void {
    // ✅ VÉRIFIER SI DÉJÀ CONNECTÉ
    if (this.authService.isAuthenticated()) {
      this.router.navigate(['/dashboard']);
      return;
    }

    this.loginForm = this.formBuilder.group({
      email: ['', [Validators.required, Validators.email]],
      password: ['', [Validators.required, Validators.minLength(8)]]
    });

    this.returnUrl = this.route.snapshot.queryParams['returnUrl'] || '/dashboard';
  }

  get f() {
    return this.loginForm.controls;
  }

  onSubmit(): void {
    this.submitted = true;
    this.error = null;

    if (this.loginForm.invalid) {
      return;
    }

    this.loading = true;
    const request: LoginRequest = {
      email: this.f['email'].value,
      password: this.f['password'].value
    };

    

    this.authService.login(request).subscribe({
      next: (response) => {
        // ✅ ATTENDRE UN PEU PUIS REDIRIGER
        setTimeout(() => {
          this.router.navigate([this.returnUrl]).then(success => {
            
            if (!success) {
              // ✅ ATTENDRE UN PEU PUIS REDIRIGER
            }
          });
        }, 100);
      },
      error: (error) => {
        
        this.error = error.error?.detail || error.error?.message || 'Erreur de connexion';
        this.loading = false;
      }
    });
  }
}