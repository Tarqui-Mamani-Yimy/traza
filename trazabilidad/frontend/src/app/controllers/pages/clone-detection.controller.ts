import { Component, OnInit, inject, signal, computed } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { CloneDetectionService } from '../services/clone-detection.service';
import { AuthService } from '../services/auth.service';
import { CloneReview, CloneReviewDetail } from '../../models/clone-detection.model';

@Component({
  selector: 'app-clone-detection',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: '../../views/pages/clone-detection.view.html',
  styleUrls: ['../../views/pages/clone-detection.view.css']
})
export class CloneDetectionController implements OnInit {
  private cloneService = inject(CloneDetectionService);
  private authService = inject(AuthService);

  reviews = signal<CloneReview[]>([]);
  isLoading = signal<boolean>(false);
  isScanning = signal<boolean>(false);
  isSaving = signal<boolean>(false);
  selectedEstado = signal<string>('pendiente');
  detail = signal<CloneReviewDetail | null>(null);

  resolveResultado = signal<'clon_confirmado' | 'descartado'>('descartado');
  resolveObservacion = signal<string>('');

  errorMessage = signal<string>('');
  successMessage = signal<string>('');

  // Only SuperAdministrador / AdministradorEmpresa may scan and resolve (read-only for the rest).
  canManage = computed(() => {
    const roles = this.authService.currentUser()?.roles || [];
    return roles.includes('SuperAdministrador') || roles.includes('AdministradorEmpresa');
  });

  estados = [
    { value: '', label: '-- Todos los estados --' },
    { value: 'pendiente', label: 'Pendiente' },
    { value: 'clon_confirmado', label: 'Clon confirmado' },
    { value: 'descartado', label: 'Descartado' }
  ];

  ngOnInit(): void {
    this.loadReviews();
  }

  loadReviews(): void {
    this.isLoading.set(true);
    this.errorMessage.set('');
    this.cloneService.getReviews(this.selectedEstado()).subscribe({
      next: (res) => {
        this.reviews.set(res);
        this.isLoading.set(false);
      },
      error: (err) => {
        this.isLoading.set(false);
        this.errorMessage.set(err?.error?.detail || 'Error al cargar las revisiones.');
      }
    });
  }

  scanInventory(): void {
    this.isScanning.set(true);
    this.errorMessage.set('');
    this.cloneService.scan().subscribe({
      next: (res) => {
        this.isScanning.set(false);
        this.notify(
          `Inventario analizado: ${res.unidades_analizadas} unidades, ${res.revisiones_creadas} revisiones nuevas.`
        );
        this.loadReviews();
      },
      error: (err) => {
        this.isScanning.set(false);
        this.errorMessage.set(err?.error?.detail || 'Error al escanear el inventario.');
      }
    });
  }

  openDetail(review: CloneReview): void {
    this.errorMessage.set('');
    this.cloneService.getReview(review.idrevision).subscribe({
      next: (res) => {
        this.detail.set(res);
        this.resolveResultado.set('descartado');
        this.resolveObservacion.set('');
      },
      error: (err) => this.errorMessage.set(err?.error?.detail || 'Error al cargar el detalle.')
    });
  }

  closeDetail(): void {
    this.detail.set(null);
  }

  saveResolution(): void {
    const d = this.detail();
    if (!d) return;
    if (this.resolveObservacion().trim().length < 3) {
      this.errorMessage.set('La observación debe tener al menos 3 caracteres.');
      return;
    }
    this.isSaving.set(true);
    this.errorMessage.set('');
    this.cloneService
      .resolveReview(d.idrevision, {
        resultado: this.resolveResultado(),
        observacion: this.resolveObservacion().trim()
      })
      .subscribe({
        next: () => {
          this.isSaving.set(false);
          this.closeDetail();
          this.notify('Resultado de la revisión registrado correctamente.');
          this.loadReviews();
        },
        error: (err) => {
          this.isSaving.set(false);
          this.errorMessage.set(err?.error?.detail || 'Error al registrar el resultado.');
        }
      });
  }

  etiquetaIdentificador(tipo: string): string {
    switch (tipo) {
      case 'numeroserie':
        return 'Número de serie';
      case 'imei':
        return 'IMEI';
      case 'eid':
        return 'EID';
      default:
        return tipo;
    }
  }

  etiquetaEstado(estado: string): string {
    const found = this.estados.find((e) => e.value === estado);
    return found ? found.label : estado;
  }

  estadoClass(estado: string): string {
    switch (estado) {
      case 'clon_confirmado':
        return 'st-clon';
      case 'descartado':
        return 'st-descartado';
      default:
        return 'st-pendiente';
    }
  }

  gravedadClass(gravedad: string): string {
    switch (gravedad) {
      case 'critica':
        return 'sev-critica';
      case 'alta':
        return 'sev-alta';
      default:
        return 'sev-media';
    }
  }

  private notify(msg: string): void {
    this.successMessage.set(msg);
    setTimeout(() => this.successMessage.set(''), 5000);
  }
}
