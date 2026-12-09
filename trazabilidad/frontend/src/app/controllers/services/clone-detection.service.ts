import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  CloneReview,
  CloneReviewDetail,
  CloneScanResponse,
  ResolveCloneReviewRequest
} from '../../models/clone-detection.model';
import { environment } from '../../../environments/environment';

@Injectable({
  providedIn: 'root'
})
export class CloneDetectionService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/clone-detection`;

  scan(): Observable<CloneScanResponse> {
    return this.http.post<CloneScanResponse>(`${this.apiUrl}/scan`, {});
  }

  checkUnit(idunidad: number): Observable<CloneScanResponse> {
    return this.http.post<CloneScanResponse>(`${this.apiUrl}/units/${idunidad}/check`, {});
  }

  getReviews(estado: string = ''): Observable<CloneReview[]> {
    let params = new HttpParams();
    if (estado) params = params.set('estado', estado);
    return this.http.get<CloneReview[]>(`${this.apiUrl}/reviews`, { params });
  }

  getReview(idrevision: number): Observable<CloneReviewDetail> {
    return this.http.get<CloneReviewDetail>(`${this.apiUrl}/reviews/${idrevision}`);
  }

  resolveReview(idrevision: number, data: ResolveCloneReviewRequest): Observable<CloneReview> {
    return this.http.patch<CloneReview>(`${this.apiUrl}/reviews/${idrevision}`, data);
  }
}
