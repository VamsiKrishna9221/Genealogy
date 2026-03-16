import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { GenealogyService } from '../../core/services/genealogy.service';
import { CppData, CqaData } from '../../core/models/batch.model';

@Component({
  selector: 'app-batch-detail',
  templateUrl: './batch-detail.component.html',
  styleUrls: ['./batch-detail.component.scss']
})
export class BatchDetailComponent implements OnInit {
  batchNo = '';
  activeTab = 0;

  cppData: CppData | null = null;
  cqaData: CqaData | null = null;
  cppLoading = false;
  cqaLoading = false;
  cppError = false;
  cqaError = false;

  tabItems = [
    { label: 'CPP — Critical Process Parameters', icon: 'pi pi-cog' },
    { label: 'CQA — Critical Quality Attributes',  icon: 'pi pi-chart-bar' },
  ];

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private svc: GenealogyService
  ) {}

  ngOnInit() {
    this.batchNo = this.route.snapshot.paramMap.get('batchNo') ?? '';
    if (this.batchNo) {
      this.loadCpp();
      this.loadCqa();
    }
  }

  private loadCpp() {
    this.cppLoading = true;
    this.svc.getBatchCpp(this.batchNo).subscribe({
      next: d => { this.cppData = d; this.cppLoading = false; },
      error: () => { this.cppError = true; this.cppLoading = false; }
    });
  }

  private loadCqa() {
    this.cqaLoading = true;
    this.svc.getBatchCqa(this.batchNo).subscribe({
      next: d => { this.cqaData = d; this.cqaLoading = false; },
      error: () => { this.cqaError = true; this.cqaLoading = false; }
    });
  }

  goBack() { this.router.navigate(['/tree']); }

  /* ── CPP helpers ── */
  get cppRows(): { label: string; value: string | number }[] {
    if (!this.cppData) return [];
    const d = this.cppData;
    const rows: { label: string; value: string | number }[] = [];
    if (d.bmr_document_no)          rows.push({ label: 'BMR Document No',           value: d.bmr_document_no });
    if (d.final_impeller_load_kw != null) rows.push({ label: 'Final Impeller Load (kW)', value: d.final_impeller_load_kw });
    if (d.drying_time_min != null)  rows.push({ label: 'Drying Time (min)',           value: d.drying_time_min });
    if (d.lod_percent != null)      rows.push({ label: 'LOD (%)',                     value: d.lod_percent + '%' });
    if (d.hardness_avg != null)     rows.push({ label: 'Hardness Avg',                value: d.hardness_avg });
    if (d.speed_rpm != null)        rows.push({ label: 'Speed (RPM)',                 value: d.speed_rpm });
    if (d.pre_compression_force_kn != null) rows.push({ label: 'Pre-Compression Force (kN)', value: d.pre_compression_force_kn });
    if (d.main_compression_force_kn != null) rows.push({ label: 'Main Compression Force (kN)', value: d.main_compression_force_kn });
    if (d.yield_blending_pct != null)     rows.push({ label: 'Yield — Blending (%)',     value: d.yield_blending_pct + '%' });
    if (d.yield_compression_pct != null)  rows.push({ label: 'Yield — Compression (%)', value: d.yield_compression_pct + '%' });
    if (d.yield_inspection_pct != null)   rows.push({ label: 'Yield — Inspection (%)',  value: d.yield_inspection_pct + '%' });
    if (d.remarks)                  rows.push({ label: 'Remarks',                    value: d.remarks });
    return rows;
  }

  get cppTemperature() { return this.cppData?.product_temperature; }
  get cppWeight()      { return this.cppData?.uniformity_of_weight; }
  get cppHardness()    { return this.cppData?.hardness_readings ?? []; }

  /* ── CQA helpers ── */
  get cqaAssay()      { return this.cqaData?.assay; }
  get cqaBlend()      { return this.cqaData?.inprocess_blend; }
  get cqaDissolution(){ return this.cqaData?.dissolution; }
  get cqaImpurities() {
    const h = this.cqaData?.related_substances_hplc;
    if (!h) return [];
    return Object.entries(h).map(([k,v]) => ({ key: k, val: v as number }));
  }

  qcColor(v: number) {
    return v < 75 ? 'var(--fail)' : v < 88 ? 'var(--hold)' : 'var(--pass)';
  }
}
