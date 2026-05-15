import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import {
  BatchSummary,
  GenealogyGraph,
  Plant,
  TestResultSummary,
  VendorBatch,
} from '../../core/models/batch.model';
import { GenealogyService } from '../../core/services/genealogy.service';

@Injectable()
export class TraceabilityTreeFacade {
  constructor(private readonly service: GenealogyService) {}

  getPlants(): Observable<Plant[]> {
    return this.service.getPlants();
  }

  getProductNames(plantSk: number): Observable<Record<string, string>> {
    return this.service.getProductNames(plantSk);
  }

  getProductTypes(plantSk: number): Observable<Record<string, string>> {
    return this.service.getProductTypes(plantSk);
  }

  getProductTypesByDate(
    plantSk: number,
    startDate?: string,
    endDate?: string,
  ): Observable<Record<string, string>> {
    return this.service.getProductTypesByDate(plantSk, startDate, endDate);
  }

  getBatches(productCode: string, startDate?: string, endDate?: string): Observable<BatchSummary[]> {
    return this.service.getBatches(productCode, startDate, endDate);
  }

  getGenealogy(batchNo: string): Observable<GenealogyGraph> {
    return this.service.getGenealogy(batchNo);
  }

  getVendorBatches(vendorName: string): Observable<VendorBatch[]> {
    return this.service.getVendorBatches(vendorName);
  }

  getTestResults(batchNo: string): Observable<TestResultSummary> {
    return this.service.getTestResults(batchNo);
  }
}
