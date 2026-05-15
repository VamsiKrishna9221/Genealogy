import { Injectable } from '@angular/core';

export interface ChartDot {
  x: number;
  y: number;
  v: number;
  label: string;
}

export interface MultiLineSeries {
  points: string;
  color: string;
  label: string;
  area: string;
}

@Injectable()
export class ProductTrendsChartService {
  private readonly x0 = 70;
  private readonly plotWidth = 720;
  private readonly y0 = 15;
  private readonly y1 = 175;
  private readonly plotHeight = 160;

  scalePoints(values: (number | null)[]): string {
    const clean = values.map((v, i) => ({ v, i })).filter(x => x.v != null) as { v: number; i: number }[];
    if (!clean.length) return '';
    const allV = clean.map(x => x.v);
    const min = Math.min(...allV);
    const max = Math.max(...allV);
    const range = max - min || 1;
    const n = values.length;
    return clean.map(({ v, i }) => {
      const x = this.x0 + (i / Math.max(n - 1, 1)) * this.plotWidth;
      const y = this.y0 + (1 - (v - min) / range) * this.plotHeight;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
  }

  areaPath(values: (number | null)[]): string {
    const clean = values.map((v, i) => ({ v, i })).filter(x => x.v != null) as { v: number; i: number }[];
    if (!clean.length) return '';
    const allV = clean.map(x => x.v);
    const min = Math.min(...allV);
    const max = Math.max(...allV);
    const range = max - min || 1;
    const n = values.length;
    const pts = clean.map(({ v, i }) => ({
      x: this.x0 + (i / Math.max(n - 1, 1)) * this.plotWidth,
      y: this.y0 + (1 - (v - min) / range) * this.plotHeight,
    }));
    const line = pts.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' L ');
    return `M ${line} L ${pts[pts.length - 1].x.toFixed(1)},${this.y1} L ${this.x0},${this.y1} Z`;
  }

  yTicks(values: (number | null)[]): { y: number; label: string }[] {
    const clean = this.clean(values);
    if (!clean.length) return [];
    const min = Math.min(...clean);
    const max = Math.max(...clean);
    const range = max - min || 1;
    return [0, 0.25, 0.5, 0.75, 1].map(f => ({
      y: +(this.y0 + (1 - f) * this.plotHeight).toFixed(1),
      label: (min + f * range).toFixed(1),
    }));
  }

  xLabels(labels: string[]): { x: number; label: string }[] {
    const n = labels.length;
    if (!n) return [];
    const step = n > 20 ? 5 : n > 12 ? 3 : n > 8 ? 2 : 1;
    return labels.map((lbl, i) => ({
      x: +(this.x0 + (i / Math.max(n - 1, 1)) * this.plotWidth).toFixed(1),
      label: lbl,
    })).filter((_, i, a) => i % step === 0 || i === a.length - 1);
  }

  specY(values: (number | null)[], specVal: number): number {
    const clean = this.clean(values);
    if (!clean.length) return -1;
    const min = Math.min(...clean);
    const max = Math.max(...clean);
    const range = max - min || 1;
    return +(this.y0 + (1 - (specVal - min) / range) * this.plotHeight).toFixed(1);
  }

  dots(values: (number | null)[], labels: string[]): ChartDot[] {
    const clean = values.map((v, i) => ({ v, i })).filter(x => x.v != null) as { v: number; i: number }[];
    if (!clean.length) return [];
    const allV = clean.map(x => x.v);
    const min = Math.min(...allV);
    const max = Math.max(...allV);
    const range = max - min || 1;
    const n = values.length;
    return clean.map(({ v, i }) => ({
      x: +(this.x0 + (i / Math.max(n - 1, 1)) * this.plotWidth).toFixed(1),
      y: +(this.y0 + (1 - (v - min) / range) * this.plotHeight).toFixed(1),
      v,
      label: labels[i] ?? String(i + 1),
    }));
  }

  gradUrl(color: string): string {
    if (color === '#4fc3f7') return 'url(#gD10)';
    if (color === '#ef5350') return 'url(#gD90)';
    return 'url(#gAccent)';
  }

  multiLine(series: { values: (number | null)[]; color: string; label: string }[]): MultiLineSeries[] {
    const allVals = series.flatMap(s => this.clean(s.values));
    if (!allVals.length) return [];
    const min = Math.min(...allVals);
    const max = Math.max(...allVals);
    const range = max - min || 1;
    const n = series[0].values.length;
    return series.map(s => {
      const pts = s.values.map((v, i) => {
        if (v == null) return null;
        return {
          x: +(this.x0 + (i / Math.max(n - 1, 1)) * this.plotWidth).toFixed(1),
          y: +(this.y0 + (1 - (v - min) / range) * this.plotHeight).toFixed(1),
        };
      }).filter((p): p is { x: number; y: number } => p != null);
      const pointsStr = pts.map(p => `${p.x},${p.y}`).join(' ');
      const lastPt = pts[pts.length - 1];
      const areaPath = pts.length
        ? `M ${pts.map(p => `${p.x},${p.y}`).join(' L ')} L ${lastPt.x},${this.y1} L ${this.x0},${this.y1} Z`
        : '';
      return { points: pointsStr, color: s.color, label: s.label, area: areaPath };
    });
  }

  private clean(vals: (number | null)[]): number[] {
    return vals.filter((v): v is number => v != null);
  }
}
