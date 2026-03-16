import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  BatchSummary, DashboardData, GenealogyGraph, CppData, CqaData,
  ExpandNodeRequest, ExpandNodeResponse, TraceResult, GenealogyAnalytics
} from '../models/batch.model';
import { environment } from '../../../environments/environment';

const API_BASE = environment.apiBase;

@Injectable({ providedIn: 'root' })
export class GenealogyService {
  constructor(private http: HttpClient) {}

  getProducts(): Observable<string[]> {
    return this.http.get<string[]>(`${API_BASE}/products`);
  }

  getManufacturers(): Observable<string[]> {
    return this.http.get<string[]>(`${API_BASE}/manufacturers`);
  }

  getCategories(): Observable<string[]> {
    return this.http.get<string[]>(`${API_BASE}/categories`);
  }

  getBatches(productCode: string, startDate?: string, endDate?: string): Observable<BatchSummary[]> {
    let params = new HttpParams().set('product_code', productCode);
    if (startDate) params = params.set('start_date', startDate);
    if (endDate)   params = params.set('end_date', endDate);
    return this.http.get<BatchSummary[]>(`${API_BASE}/batches`, { params });
  }

  getGenealogy(batchNo: string): Observable<GenealogyGraph> {
    return this.http.get<GenealogyGraph>(`${API_BASE}/genealogy`, {
      params: new HttpParams().set('batch_no', batchNo)
    });
  }

  getFullTree(batchNo: string): Observable<GenealogyGraph> {
    return this.http.get<GenealogyGraph>(`${API_BASE}/genealogy/full-tree`, {
      params: new HttpParams().set('batch_no', batchNo)
    });
  }

  getRadialGenealogy(batchNo: string): Observable<GenealogyGraph> {
    return this.http.get<GenealogyGraph>(`${API_BASE}/genealogy/radial`, {
      params: new HttpParams().set('batch_no', batchNo)
    });
  }

  getDownstreamTree(batchNo: string): Observable<GenealogyGraph> {
    return this.http.get<GenealogyGraph>(`${API_BASE}/genealogy/downstream-tree`, {
      params: new HttpParams().set('batch_no', batchNo)
    });
  }

  expandNode(request: ExpandNodeRequest): Observable<ExpandNodeResponse> {
    return this.http.post<ExpandNodeResponse>(`${API_BASE}/expand-node`, request);
  }

  traceBackward(batchNo: string): Observable<TraceResult> {
    return this.http.post<TraceResult>(`${API_BASE}/trace-backward`, { batch_no: batchNo });
  }

  traceForward(batchNo: string): Observable<TraceResult> {
    return this.http.post<TraceResult>(`${API_BASE}/trace-forward`, { batch_no: batchNo });
  }

  getDashboard(productCode: string, page = 1, pageSize = 20): Observable<DashboardData> {
    const params = new HttpParams().set('page', page).set('page_size', pageSize);
    return this.http.get<DashboardData>(`${API_BASE}/dashboard/${productCode}`, { params });
  }

  getAnalytics(batchNo: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${API_BASE}/analytics/${batchNo}`);
  }

  getTestResults(batchNo: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${API_BASE}/test-results/${batchNo}`);
  }

  getGenealogyAnalytics(batchNo: string): Observable<GenealogyAnalytics> {
    return this.http.get<GenealogyAnalytics>(`${API_BASE}/genealogy-analytics/${batchNo}`);
  }

  getBatchCpp(batchNo: string): Observable<CppData> {
    return this.http.get<CppData>(`${API_BASE}/batch-cpp/${batchNo}`);
  }

  getBatchCqa(batchNo: string): Observable<CqaData> {
    return this.http.get<CqaData>(`${API_BASE}/batch-cqa/${batchNo}`);
  }
}
