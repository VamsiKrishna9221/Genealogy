import { Component, OnInit } from '@angular/core';
import { Router } from '@angular/router';
import { GenealogyService } from '../../core/services/genealogy.service';
import { BatchTrendsData } from '../../core/models/batch.model';

@Component({
  selector: 'app-product-trends',
  templateUrl: './product-trends.component.html',
  styleUrls: ['./product-trends.component.scss']
})
export class ProductTrendsComponent implements OnInit {
  activeTab = 0;
  trendsData: BatchTrendsData | null = null;
  loading = true;
  error = false;

  tabItems = [
    { label: 'CPP — Critical Process Parameters', icon: 'pi pi-cog' },
    { label: 'CQA — Critical Quality Attributes', icon: 'pi pi-chart-bar' },
    { label: 'CMA — Artemether', icon: 'pi pi-chart-line' },
    { label: 'CMA — Lumefantrine', icon: 'pi pi-chart-line' },
  ];

  activeCppChart: string = 'yield';
  activeCqaChart: string = 'assay';
  activeCmaArtChart: string = 'assay';
  activeCmaLumChart: string = 'assay';

  constructor(private router: Router, private svc: GenealogyService) {}

  ngOnInit() {
    this.svc.getBatchTrends().subscribe({
      next: d => { this.trendsData = d; this.loading = false; },
      error: () => { this.error = true; this.loading = false; }
    });
  }

  goBack() { this.router.navigate(['/tree']); }

  /* ── SVG chart coordinate system ──
     viewBox: "0 0 820 220"
     Plot:   x[70..790] = 720 wide, y[15..175] = 160 tall
  */
  private readonly X0 = 70;
  private readonly PW = 720;
  private readonly Y0 = 15;
  private readonly Y1 = 175;
  private readonly PH = 160;

  private _clean(vals: (number | null)[]): number[] {
    return vals.filter((v): v is number => v != null);
  }

  scalePoints(values: (number | null)[]): string {
    const clean = values.map((v, i) => ({ v, i })).filter(x => x.v != null) as { v: number; i: number }[];
    if (!clean.length) return '';
    const allV = clean.map(x => x.v);
    const min = Math.min(...allV), max = Math.max(...allV), range = max - min || 1;
    const n = values.length;
    return clean.map(({ v, i }) => {
      const x = this.X0 + (i / Math.max(n - 1, 1)) * this.PW;
      const y = this.Y0 + (1 - (v - min) / range) * this.PH;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
  }

  areaPath(values: (number | null)[]): string {
    const clean = values.map((v, i) => ({ v, i })).filter(x => x.v != null) as { v: number; i: number }[];
    if (!clean.length) return '';
    const allV = clean.map(x => x.v);
    const min = Math.min(...allV), max = Math.max(...allV), range = max - min || 1;
    const n = values.length;
    const pts = clean.map(({ v, i }) => ({
      x: this.X0 + (i / Math.max(n - 1, 1)) * this.PW,
      y: this.Y0 + (1 - (v - min) / range) * this.PH,
    }));
    const line = pts.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' L ');
    return `M ${line} L ${pts[pts.length - 1].x.toFixed(1)},${this.Y1} L ${this.X0},${this.Y1} Z`;
  }

  yTicks(values: (number | null)[]): { y: number; label: string }[] {
    const clean = this._clean(values);
    if (!clean.length) return [];
    const min = Math.min(...clean), max = Math.max(...clean), range = max - min || 1;
    return [0, 0.25, 0.5, 0.75, 1].map(f => ({
      y: +(this.Y0 + (1 - f) * this.PH).toFixed(1),
      label: (min + f * range).toFixed(1),
    }));
  }

  xLabels(labels: string[]): { x: number; label: string }[] {
    const n = labels.length;
    if (!n) return [];
    const step = n > 20 ? 5 : n > 12 ? 3 : n > 8 ? 2 : 1;
    return labels.map((lbl, i) => ({
      x: +(this.X0 + (i / Math.max(n - 1, 1)) * this.PW).toFixed(1),
      label: lbl,
    })).filter((_, i, a) => i % step === 0 || i === a.length - 1);
  }

  /* spec limit line */
  specY(values: (number | null)[], specVal: number): number {
    const clean = this._clean(values);
    if (!clean.length) return -1;
    const min = Math.min(...clean), max = Math.max(...clean), range = max - min || 1;
    return +(this.Y0 + (1 - (specVal - min) / range) * this.PH).toFixed(1);
  }

  dots(values: (number | null)[], labels: string[]): { x: number; y: number; v: number; label: string }[] {
    const clean = values.map((v, i) => ({ v, i })).filter(x => x.v != null) as { v: number; i: number }[];
    if (!clean.length) return [];
    const allV = clean.map(x => x.v);
    const min = Math.min(...allV), max = Math.max(...allV), range = max - min || 1;
    const n = values.length;
    return clean.map(({ v, i }) => ({
      x: +(this.X0 + (i / Math.max(n - 1, 1)) * this.PW).toFixed(1),
      y: +(this.Y0 + (1 - (v - min) / range) * this.PH).toFixed(1),
      v,
      label: labels[i] ?? String(i + 1),
    }));
  }

  gradUrl(color: string): string {
    if (color === '#4fc3f7') return 'url(#gD10)';
    if (color === '#ef5350') return 'url(#gD90)';
    return 'url(#gAccent)';
  }

  /* multi-line chart (for D10/D50/D90 together) */
  multiLine(series: { values: (number | null)[]; color: string; label: string }[]): {
    points: string; color: string; label: string; area: string;
  }[] {
    const allVals = series.flatMap(s => this._clean(s.values));
    if (!allVals.length) return [];
    const min = Math.min(...allVals), max = Math.max(...allVals), range = max - min || 1;
    const n = series[0].values.length;
    return series.map(s => {
      const pts = s.values.map((v, i) => {
        if (v == null) return null;
        return {
          x: +(this.X0 + (i / Math.max(n - 1, 1)) * this.PW).toFixed(1),
          y: +(this.Y0 + (1 - (v - min) / range) * this.PH).toFixed(1),
        };
      }).filter((p): p is { x: number; y: number } => p != null);
      const pointsStr = pts.map(p => `${p.x},${p.y}`).join(' ');
      const lastPt = pts[pts.length - 1];
      const areaPath = pts.length ? `M ${pts.map(p => `${p.x},${p.y}`).join(' L ')} L ${lastPt.x},${this.Y1} L ${this.X0},${this.Y1} Z` : '';
      return { points: pointsStr, color: s.color, label: s.label, area: areaPath };
    });
  }
}
