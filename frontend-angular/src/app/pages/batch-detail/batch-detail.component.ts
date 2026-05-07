import { Component, OnInit } from '@angular/core';
import { Location } from '@angular/common';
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
  activeChart: 'temperature' | 'uow' | 'speed' | 'precomp' | 'maincomp' = 'temperature';
  activeCqaChart: 'dissolution' | 'assay' = 'dissolution';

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
    private location: Location,
    private svc: GenealogyService
  ) {}

  ngOnInit() {
    this.batchNo = this.route.snapshot.paramMap.get('batchNo') ?? '';
    if (this.batchNo) { this.loadCpp(); this.loadCqa(); }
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

  goBack() { this.location.back(); }

  /* ── CPP scalar rows ── */
  get cppRows(): { label: string; value: string | number }[] {
    if (!this.cppData) return [];
    const d = this.cppData;
    const rows: { label: string; value: string | number }[] = [];
    if (d.bmr_document_no)               rows.push({ label: 'BMR Document No',           value: d.bmr_document_no });
    if (d.final_impeller_load_kw != null) rows.push({ label: 'Impeller Load (±5 kW)',     value: d.final_impeller_load_kw + ' kW' });
    if (d.drying_time_min != null)        rows.push({ label: 'Drying Time',               value: d.drying_time_min + ' min' });
    if (d.lod_percent != null)            rows.push({ label: 'LOD (1.5–2.5% w/w)',        value: d.lod_percent + '%' });
    if (d.remarks)                        rows.push({ label: 'Remarks',                   value: d.remarks });
    return rows;
  }

  get cppTemperature() { return this.cppData?.product_temperature; }

  /* ── SVG chart coordinate system ──
     viewBox: "0 0 520 210"
     Plot:   x[65..500] = 435 wide, y[15..170] = 155 tall
     X-labels at y=183, axis title at y=200
  */
  private readonly X0 = 65; private readonly PW = 435;
  private readonly Y0 = 15; private readonly Y1 = 170; private readonly PH = 155;

  private _scalePoints(values: number[]): string {
    if (!values?.length) return '';
    const min = Math.min(...values), max = Math.max(...values), range = max - min || 1;
    const n = values.length;
    return values.map((v, i) => {
      const x = this.X0 + (i / Math.max(n - 1, 1)) * this.PW;
      const y = this.Y0 + (1 - (v - min) / range) * this.PH;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
  }

  private _areaPath(values: number[]): string {
    if (!values?.length) return '';
    const min = Math.min(...values), max = Math.max(...values), range = max - min || 1;
    const n = values.length;
    const pts = values.map((v, i) => ({
      x: this.X0 + (i / Math.max(n - 1, 1)) * this.PW,
      y: this.Y0 + (1 - (v - min) / range) * this.PH,
    }));
    const line = pts.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' L ');
    return `M ${line} L ${pts[pts.length - 1].x.toFixed(1)},${this.Y1} L ${this.X0},${this.Y1} Z`;
  }

  private _yTicks(values: number[]): { y: number; label: string }[] {
    if (!values?.length) return [];
    const min = Math.min(...values), max = Math.max(...values), range = max - min || 1;
    return [0, 0.25, 0.5, 0.75, 1].map(f => ({
      y: +(this.Y0 + (1 - f) * this.PH).toFixed(1),
      label: (min + f * range).toFixed(1),
    }));
  }

  private _xLabels(count: number): { x: number; label: string }[] {
    if (!count) return [];
    const step = count > 12 ? 3 : count > 8 ? 2 : 1;
    return Array.from({ length: count }, (_, i) => ({
      x: +(this.X0 + (i / Math.max(count - 1, 1)) * this.PW).toFixed(1),
      label: String(i + 1),
    })).filter((_, i, a) => i % step === 0 || i === a.length - 1);
  }

  private _bars(values: number[]): { x: number; y: number; barH: number; w: number; v: number; cx: number }[] {
    if (!values?.length) return [];
    const max = Math.max(...values) || 1, n = values.length;
    const gap = Math.max(2, Math.min(10, Math.floor(this.PW / n * 0.2)));
    const barW = (this.PW - gap * (n - 1)) / n;
    return values.map((v, i) => {
      const barH = (v / max) * this.PH, x = this.X0 + i * (barW + gap);
      return { x, y: this.Y1 - barH, barH, w: barW, v, cx: +(x + barW / 2).toFixed(1) };
    });
  }

  /* ── Per-chart computed getters ── */
  get tempLine()       { return this._scalePoints(this.cppData?.product_temperature?.readings ?? []); }
  get tempArea()       { return this._areaPath(this.cppData?.product_temperature?.readings ?? []); }
  get tempYTicks()     { return this._yTicks(this.cppData?.product_temperature?.readings ?? []); }
  get tempXLabels()    { return this._xLabels(this.cppData?.product_temperature?.readings?.length ?? 0); }

  get speedBars()      { return this._bars(this.cppData?.speed_rpm ?? []); }
  get speedYTicks()    { return this._yTicks(this.cppData?.speed_rpm ?? []); }

  get preCompBars()    { return this._bars(this.cppData?.pre_compression_force_kn ?? []); }
  get preCompYTicks()  { return this._yTicks(this.cppData?.pre_compression_force_kn ?? []); }

  get mainCompBars()   { return this._bars(this.cppData?.main_compression_force_kn ?? []); }
  get mainCompYTicks() { return this._yTicks(this.cppData?.main_compression_force_kn ?? []); }

  get uowChart(): { minLine: string; avgLine: string; maxLine: string; yTicks: { y: number; label: string }[]; xLabels: { x: number; label: string }[] } {
    const uow = this.cppData?.uniformity_of_weight;
    if (!uow) return { minLine: '', avgLine: '', maxLine: '', yTicks: [], xLabels: [] };
    const all = [...(uow.min_wt ?? []), ...(uow.avg_wt ?? []), ...(uow.max_wt ?? [])];
    if (!all.length) return { minLine: '', avgLine: '', maxLine: '', yTicks: [], xLabels: [] };
    const gMin = Math.min(...all), gMax = Math.max(...all), range = gMax - gMin || 1;
    const scale = (vals: number[]) => vals.map((v, i) => {
      const x = this.X0 + (i / Math.max(vals.length - 1, 1)) * this.PW;
      const y = this.Y0 + (1 - (v - gMin) / range) * this.PH;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
    return {
      minLine: scale(uow.min_wt ?? []),
      avgLine: scale(uow.avg_wt ?? []),
      maxLine: scale(uow.max_wt ?? []),
      yTicks: [0, 0.25, 0.5, 0.75, 1].map(f => ({
        y: +(this.Y0 + (1 - f) * this.PH).toFixed(1),
        label: (gMin + f * range).toFixed(1),
      })),
      xLabels: this._xLabels(uow.avg_wt?.length ?? 0),
    };
  }

  yieldColor(v: number) { return v < 90 ? 'var(--fail)' : v < 96 ? 'var(--hold)' : 'var(--pass)'; }

  /* ── CQA scalar rows (left panel table) ── */
  get cqaRows(): { label: string; value: string; color: string }[] {
    if (!this.cqaData) return [];
    const d = this.cqaData;
    const pct = (v: number) => ({ value: v + '%', color: this.qcColor(v) });
    const neutral = (v: number | string) => ({ value: v + '%', color: 'var(--text-bright)' });
    const rows: { label: string; value: string; color: string }[] = [];
    if (d.assay?.artemether_pct != null)                    rows.push({ label: 'Assay Artemether [95–105%]',    ...pct(d.assay.artemether_pct) });
    if (d.assay?.lumefantrine_pct != null)                  rows.push({ label: 'Assay Lumefantrine [95–105%]',  ...pct(d.assay.lumefantrine_pct) });
    if (d.lod_pct != null)                                  rows.push({ label: 'LOD [NMT 4%]',                  ...neutral(d.lod_pct) });
    if (d.inprocess_blend?.assay_artemether_pct != null)    rows.push({ label: 'Blend Artemether [95–105%]',    ...pct(d.inprocess_blend.assay_artemether_pct) });
    if (d.inprocess_blend?.assay_lumefantrine_pct != null)  rows.push({ label: 'Blend Lumefantrine [95–105%]',  ...pct(d.inprocess_blend.assay_lumefantrine_pct) });
    if (d.inprocess_blend?.lod_pct != null)                 rows.push({ label: 'Blend LOD [1.5–4%]',            ...neutral(d.inprocess_blend.lod_pct) });
    return rows;
  }

  get cqaImpurities(): { key: string; val: number | string | null }[] {
    const h = this.cqaData?.related_substances_hplc;
    if (!h) return [];
    const labels: Record<string, string> = {
      '2_7_dichloro_4_oxyranyl':  '2,7-Dichloro-4-Oxyranyl [NMT 0.2%]',
      '2_7_dichloro_9H_methanol': '2,7-Dichloro-9H-Methanol [NMT 0.2%]',
      'any_individual_impurity':  'Any Individual Impurity [NMT 0.2%]',
      'total_impurities':         'Total Impurities [NMT 1.0%]',
    };
    return Object.entries(h)
      .filter(([, v]) => v != null)
      .map(([k, v]) => ({ key: labels[k] ?? k, val: v as number }));
  }

  /* ── Dissolution grouped-bar chart ── */
  get dissolutionChart(): {
    groups: { labelX: number; label: string; bars: { x: number; y: number; h: number; w: number; v: number; color: string }[] }[];
    yTicks: { y: number; label: string }[];
  } {
    const d = this.cqaData?.dissolution;
    if (!d) return { groups: [], yTicks: [] };
    const raw = [
      { label: 'Art. 1hr',  min: d.artemether_1hr?.min,  avg: d.artemether_1hr?.avg,  max: d.artemether_1hr?.max  },
      { label: 'Art. 3hr',  min: d.artemether_3hr?.min,  avg: d.artemether_3hr?.avg,  max: d.artemether_3hr?.max  },
      { label: 'Lumef.',    min: d.lumefantrine?.min,     avg: d.lumefantrine?.avg,     max: d.lumefantrine?.max    },
    ].filter(g => g.avg != null) as { label: string; min: number; avg: number; max: number }[];
    if (!raw.length) return { groups: [], yTicks: [] };

    const allVals = raw.flatMap(g => [g.min, g.avg, g.max]);
    const gMax = Math.ceil(Math.max(...allVals) * 1.05);
    const gMin = 0;
    const range = gMax - gMin;

    const n = raw.length, outerGap = 30, innerGap = 3, bpg = 3;
    const groupW = (this.PW - outerGap * (n - 1)) / n;
    const barW   = (groupW - innerGap * (bpg - 1)) / bpg;
    const COLORS = ['var(--pass)', 'var(--accent)', 'var(--fail)'];

    const yTicks = [0, 0.25, 0.5, 0.75, 1].map(f => ({
      y: +(this.Y0 + (1 - f) * this.PH).toFixed(1),
      label: (gMin + f * range).toFixed(1),
    }));

    const groups = raw.map((g, gi) => {
      const groupX = this.X0 + gi * (groupW + outerGap);
      const vals   = [g.min, g.avg, g.max];
      const bars   = vals.map((v, bi) => {
        const x   = +(groupX + bi * (barW + innerGap)).toFixed(1);
        const barH = ((v - gMin) / range) * this.PH;
        return { x, y: +(this.Y1 - barH).toFixed(1), h: +barH.toFixed(1), w: +barW.toFixed(1), v, color: COLORS[bi] };
      });
      return { label: g.label, labelX: +(groupX + groupW / 2).toFixed(1), bars };
    });
    return { groups, yTicks };
  }

  /* ── Assay bar chart ── */
  get assayBars(): { x: number; y: number; barH: number; w: number; v: number; cx: number; label: string }[] {
    const d = this.cqaData;
    if (!d) return [];
    const items: { v: number; label: string }[] = [];
    if (d.inprocess_blend?.assay_artemether_pct != null)   items.push({ v: d.inprocess_blend.assay_artemether_pct,  label: 'Bl.Art.' });
    if (d.assay?.artemether_pct != null)                   items.push({ v: d.assay.artemether_pct,                  label: 'Fn.Art.' });
    if (d.inprocess_blend?.assay_lumefantrine_pct != null) items.push({ v: d.inprocess_blend.assay_lumefantrine_pct, label: 'Bl.Lum.' });
    if (d.assay?.lumefantrine_pct != null)                 items.push({ v: d.assay.lumefantrine_pct,                label: 'Fn.Lum.' });
    if (!items.length) return [];
    return this._bars(items.map(x => x.v)).map((b, i) => ({ ...b, label: items[i].label }));
  }

  get assayYTicks() {
    const d = this.cqaData;
    if (!d) return [];
    const vals: number[] = [
      d.inprocess_blend?.assay_artemether_pct,
      d.assay?.artemether_pct,
      d.inprocess_blend?.assay_lumefantrine_pct,
      d.assay?.lumefantrine_pct,
    ].filter((v): v is number => v != null);
    return this._yTicks(vals);
  }

  qcColor(v: number) { return v < 75 ? 'var(--fail)' : v < 88 ? 'var(--hold)' : 'var(--pass)'; }
}
