import { Component, OnInit, OnDestroy } from '@angular/core';
import { Router } from '@angular/router';
import { GenealogyService } from '../../core/services/genealogy.service';
import { BatchSummary, Plant } from '../../core/models/batch.model';
import { DashboardModuleCard, DashboardTypeCard } from './dashboard.types';

interface TypeCard {
  id: string;         // SAP param_value e.g. "FERT"
  label: string;      // same as id — shown as the chip / card title
  fullLabel: string;  // human label derived from param_name e.g. "Finished Good"
  paramName: string;  // category key for CSS/colours e.g. "FG"
  icon: string;
  color: string;
  bgColor: string;
  count: number;
}

type DatePreset = 'quarterly' | 'halfyearly' | 'annual' | 'custom';

const FIXED_DATE_RANGES: Record<Exclude<DatePreset, 'custom'>, { start: string; end: string }> = {
  quarterly:  { start: '2025-10-01', end: '2025-12-31' },
  halfyearly: { start: '2025-06-01', end: '2025-12-31' },
  annual:     { start: '2025-01-01', end: '2025-12-31' },
};

const CUSTOM_YEARS = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025];

/** Style look-up keyed by param_name (FG/SFG/RM/PM/CB) */
const PARAM_NAME_STYLE: Record<string, { icon: string; color: string; bgColor: string; fullLabel: string }> = {
  FG:  { icon: 'pi-check-circle', color: '#0b8043', bgColor: 'rgba(11,128,67,0.1)',   fullLabel: 'Finished Good'  },
  SFG: { icon: 'pi-circle-fill',  color: '#ff8f00', bgColor: 'rgba(255,143,0,0.1)',   fullLabel: 'Semi-Finished'  },
  RM:  { icon: 'pi-box',          color: '#d32f2f', bgColor: 'rgba(211,47,47,0.1)',   fullLabel: 'Raw Material'   },
  PM:  { icon: 'pi-tag',          color: '#6a1b9a', bgColor: 'rgba(106,27,154,0.1)',  fullLabel: 'Pack Material'  },
  CB:  { icon: 'pi-cog',          color: '#0277bd', bgColor: 'rgba(2,119,189,0.1)',   fullLabel: 'Custom Blend'   },
};

@Component({
  selector: 'app-dashboard',
  templateUrl: './dashboard.component.html',
  styleUrls: ['./dashboard.component.scss']
})
export class DashboardComponent implements OnInit, OnDestroy {
  /* ── clock ── */
  clock = '--:--:--';
  private clockTimer!: ReturnType<typeof setInterval>;

  /* ── stats ── */
  totalProducts = 0;
  productNames: Record<string, string> = {};

  /* ── module cards ── */
  readonly cards: DashboardModuleCard[] = [
    {
      id: 'products',
      icon: 'pi-flask',
      title: 'Products',
      description: 'Browse all registered product IDs across the supply chain. View codes, classifications, and linked batch records.',
      countLabel: 'Records',
      colorClass: 'card-products',
    },
    {
      id: 'genealogy',
      icon: 'pi-sitemap',
      title: 'Genealogy',
      description: 'Visualize the full batch genealogy tree — raw materials through semi-finished to finished goods — with QC overlays.',
      countLabel: 'Tree View',
      colorClass: 'card-genealogy',
    },
    {
      id: 'vendor-intelligence',
      icon: 'pi-chart-line',
      title: 'Vendor Intelligence',
      description: 'Review client and vendor article signals from the PostgreSQL raw_articles intelligence feed.',
      countLabel: 'PostgreSQL',
      colorClass: 'card-genealogy',
    },
  ];

  /* ── multi-panel state ── */
  panelLevel = 0; // 0=closed, 1=type cards, 2=product list, 3=batch list

  /* ── Plant filter ── */
  plants: Plant[] = [];
  selectedPlantSk: number = 3;

  /* ── Level 1: type cards ── */
  typeCards: DashboardTypeCard[] = [];
  productsLoading = false;
  private productsByType: Record<string, string[]> = {};

  /* ── Level 2: product list ── */
  selectedType: DashboardTypeCard | null = null;
  displayedProducts: string[] = [];
  productSearch = '';

  /* ── Date filter ── */
  datePreset: DatePreset = 'annual';
  customYears = CUSTOM_YEARS;
  selectedYear: number | null = null;
  customFrom = '';
  customTo   = '';

  /* ── Level 3: batch list ── */
  selectedProduct: string | null = null;
  productBatches: BatchSummary[] = [];
  batchesLoading = false;
  batchesError = false;

  private readonly STAGE_COLORS: Record<string, string> = {
    FG: '#0b8043', SF: '#ff8f00', SFG: '#ff8f00', PM: '#6a1b9a', RM: '#d32f2f', CB: '#0277bd'
  };

  constructor(private svc: GenealogyService, private router: Router) {}

  ngOnInit() {
    this.tickClock();
    this.clockTimer = setInterval(() => this.tickClock(), 1000);

    // Load plants first, then default to plant 3
    this.svc.getPlants().subscribe({
      next: plants => {
        this.plants = plants;
        this.loadProductsForPlant(this.selectedPlantSk);
      },
      error: () => this.loadProductsForPlant(this.selectedPlantSk)
    });

    this.svc.getProductNames(this.selectedPlantSk).subscribe({
      next: names => this.productNames = names
    });
  }

  ngOnDestroy() {
    clearInterval(this.clockTimer);
  }

  private tickClock() {
    const n = new Date();
    this.clock = [n.getHours(), n.getMinutes(), n.getSeconds()]
      .map(x => String(x).padStart(2, '0')).join(':');
  }

  /* ── Plant selection ── */
  selectPlant(plant: Plant) {
    this.selectedPlantSk = plant.plant_sk;
    this.selectedType    = null;
    this.selectedProduct = null;
    this.displayedProducts = [];
    this.productBatches    = [];
    this.panelLevel = 1;
    this.loadProductsForPlant(plant.plant_sk);
    this.svc.getProductNames(plant.plant_sk).subscribe({
      next: names => this.productNames = names
    });
  }

  selectedPlantName(): string {
    const p = this.plants.find(x => x.plant_sk === this.selectedPlantSk);
    return p ? p.plant_name : '';
  }

  private readonly PLANT_COLORS: Record<number, string> = {
    1:  '#0037D3',
    2:  '#0b8043',
    3:  '#ff8f00',
    10: '#d32f2f',
    13: '#6a1b9a',
    18: '#0277bd',
  };

  plantColor(sk: number): string { return this.PLANT_COLORS[sk] ?? '#607d8b'; }
  plantBg(sk: number): string {
    const hex = (this.PLANT_COLORS[sk] ?? '#607d8b').replace('#', '');
    const r = parseInt(hex.slice(0, 2), 16);
    const g = parseInt(hex.slice(2, 4), 16);
    const b = parseInt(hex.slice(4, 6), 16);
    return `rgba(${r},${g},${b},0.07)`;
  }

  private loadProductsForPlant(plantSk: number) {
    const plant = this.plants.find(p => p.plant_sk === plantSk);

    // ── Step 1: show full (unfiltered) counts immediately from plant metadata ──
    if (plant) {
      this.totalProducts = plant.total_count;
      this.typeCards = plant.types.map(paramValue => {
        const paramName = plant.type_param_names?.[paramValue] ?? 'RM';
        const style = PARAM_NAME_STYLE[paramName] ?? PARAM_NAME_STYLE['RM'];
        return {
          id:        paramValue,
          label:     paramValue,
          fullLabel: style.fullLabel,
          paramName,
          icon:      style.icon,
          color:     style.color,
          bgColor:   style.bgColor,
          count:     plant.type_counts[paramValue] ?? 0,
        };
      });
    }

    // ── Step 2: load unfiltered product-code → param_value map for the list ──
    this.svc.getProductTypes(plantSk).subscribe({
      next: typeMap => {
        this.productsByType = {};
        for (const code of Object.keys(typeMap)) {
          const bucket = typeMap[code];
          if (!this.productsByType[bucket]) this.productsByType[bucket] = [];
          this.productsByType[bucket].push(code);
        }
      }
    });
  }

  /* ── Apply date filter → updates products, counts, displayed list ── */
  applyDateFilter() {
    const { start, end } = this.getDateRange();
    const s = (this.datePreset === 'custom' && !start) ? undefined : start;
    const e = (this.datePreset === 'custom' && !end)   ? undefined : end;

    this.productsLoading = true;
    this.svc.getProductTypesByDate(this.selectedPlantSk, s, e).subscribe({
      next: typeMap => {
        // Rebuild productsByType keyed by param_value
        this.productsByType = {};
        for (const code of Object.keys(typeMap)) {
          const bucket = typeMap[code];
          if (!this.productsByType[bucket]) this.productsByType[bucket] = [];
          this.productsByType[bucket].push(code);
        }

        // Update type card counts + total
        let total = 0;
        this.typeCards = this.typeCards.map(tc => {
          const count = (this.productsByType[tc.id] || []).length;
          total += count;
          return { ...tc, count };
        });
        this.totalProducts = total;
        this.productsLoading = false;

        // Re-filter the open product list (Panel 2)
        if (this.selectedType) {
          this.productSearch = '';
          this.displayedProducts = [...(this.productsByType[this.selectedType.id] || [])];
        }

        // Re-fetch batches if a product is open (Panel 3)
        if (this.selectedProduct) {
          this.fetchBatches(this.selectedProduct);
        }
      },
      error: () => { this.productsLoading = false; }
    });
  }

  /* ── Card click ── */
  openCard(cardId: string) {
    if (cardId === 'genealogy') { this.router.navigate(['/tree']); return; }
    if (cardId === 'vendor-intelligence') { this.router.navigate(['/vendor-intelligence']); return; }
    if (cardId === 'products') {
      this.panelLevel = 1;
      this.selectedType = null;
      this.selectedProduct = null;
    }
  }

  onPlantChange() {
    this.selectedType = null;
    this.selectedProduct = null;
    this.displayedProducts = [];
    this.productBatches = [];
    this.loadProductsForPlant(this.selectedPlantSk);
    this.svc.getProductNames(this.selectedPlantSk).subscribe({
      next: names => this.productNames = names
    });
  }

  /* ── Level 1 → 2 ── */
  selectType(tc: DashboardTypeCard) {
    this.selectedType = tc;
    this.selectedProduct = null;
    this.productSearch = '';
    this.panelLevel = 2;
    // Apply the current date filter now that Panel 2 is open;
    // this also updates the type-card counts in Panel 1.
    this.applyDateFilter();
  }

  filterProducts() {
    if (!this.selectedType) return;
    const q = this.productSearch.toLowerCase();
    const base = this.productsByType[this.selectedType.id] || [];
    this.displayedProducts = q ? base.filter(p => p.toLowerCase().includes(q)) : [...base];
  }

  /* ── Date filter helpers ── */
  setPreset(p: DatePreset) {
    this.datePreset = p;
    if (p !== 'custom') {
      this.selectedYear = null;
      this.applyDateFilter();
    }
  }

  onCustomDateChange() {
    this.selectedYear = null;
    if (this.customFrom && this.customTo) this.applyDateFilter();
  }

  selectCustomYear(year: number) {
    this.datePreset = 'custom';
    this.selectedYear = year;
    this.customFrom = `${year}-01-01`;
    this.customTo = `${year}-12-31`;
    this.applyDateFilter();
  }

  dateRangeHint(): string {
    if (this.datePreset === 'quarterly') return 'Oct 1 - Dec 31, 2025';
    if (this.datePreset === 'halfyearly') return 'Jun 1 - Dec 31, 2025';
    if (this.datePreset === 'annual') return 'Jan 1 - Dec 31, 2025';
    if (this.selectedYear) return `${this.selectedYear}`;
    return this.customFrom && this.customTo ? `${this.customFrom} to ${this.customTo}` : '';
  }

  dateRangeBadge(): string {
    if (this.datePreset === 'quarterly') return 'Q4 2025';
    if (this.datePreset === 'halfyearly') return 'H2 2025';
    if (this.datePreset === 'annual') return '2025';
    if (this.selectedYear) return `${this.selectedYear}`;
    return this.customFrom && this.customTo ? 'Custom' : '';
  }

  openPicker(input: HTMLInputElement) {
    try { (input as any).showPicker(); } catch { input.focus(); }
  }

  private getDateRange(): { start: string; end: string } {
    switch (this.datePreset) {
      case 'quarterly':  return FIXED_DATE_RANGES.quarterly;
      case 'halfyearly': return FIXED_DATE_RANGES.halfyearly;
      case 'annual':     return FIXED_DATE_RANGES.annual;
      case 'custom':     return { start: this.customFrom, end: this.customTo };
    }
  }

  /* ── Level 2 → 3 ── */
  selectProduct(code: string) {
    this.selectedProduct = code;
    this.panelLevel = 3;
    this.fetchBatches(code);
  }

  private fetchBatches(code: string) {
    this.productBatches = [];
    this.batchesLoading = true;
    this.batchesError   = false;
    const { start, end } = this.getDateRange();
    const s = (this.datePreset === 'custom' && !start) ? undefined : start;
    const e = (this.datePreset === 'custom' && !end)   ? undefined : end;
    this.svc.getBatches(code, s, e).subscribe({
      next:  batches => { this.productBatches = batches; this.batchesLoading = false; },
      error: ()      => { this.batchesLoading = false;   this.batchesError   = true;  }
    });
  }

  /* ── Level 3: open tree ── */
  openBatchTree(batchNo: string) {
    this.router.navigate(['/tree'], { queryParams: { batch: batchNo } });
  }

  /* ── Back navigation ── */
  backToTypes() {
    this.panelLevel = 1;
    this.selectedType = null;
    this.selectedProduct = null;
  }

  backToProducts() {
    this.panelLevel = 2;
    this.selectedProduct = null;
  }

  closePanels() {
    this.panelLevel = 0;
    this.selectedType = null;
    this.selectedProduct = null;
  }

  /* ── Helpers ── */
  getBatchStageColor(batchNo: string): string {
    const stage = batchNo.split('-')[0];
    return this.STAGE_COLORS[stage] ?? '#607d8b';
  }

  badgeClass(s: string): string {
    const lower = (s ?? '').toLowerCase();
    if (['pass', 'passed', 'released', 'active'].includes(lower)) return 'badge-pass';
    if (['fail', 'failed', 'rejected', 'discontinued'].includes(lower)) return 'badge-fail';
    if (['hold', 'quarantine'].includes(lower)) return 'badge-hold';
    return 'badge-pend';
  }

}
