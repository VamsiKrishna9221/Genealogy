import { Component, OnInit, OnDestroy } from '@angular/core';
import { Router } from '@angular/router';
import { switchMap } from 'rxjs/operators';
import { GenealogyService } from '../../core/services/genealogy.service';
import { MFR_COLORS } from '../../core/models/batch.model';

interface ModuleCard {
  id: string;
  icon: string;
  title: string;
  description: string;
  count: number | string;
  countLabel: string;
  colorClass: string;
  arrow: string;
}

interface SidebarItem {
  id: string;
  name: string;
  sub?: string;
  sub2?: string;
  status?: string;
  color?: string;
  abbr?: string;
}

interface SidebarGroup {
  label: string;
  items: SidebarItem[];
}

interface BatchFilterForm {
  productCode: string;
  startDate: Date | null;
  endDate: Date | null;
  stage: string;
}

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
  stats = { products: 48, manufacturers: 12, batches: 284, categories: 7, passRate: '94.2%' };

  /* ── module cards ── */
  cards: ModuleCard[] = [
    { id:'products',      icon:'pi-flask',         title:'Products',
      description:'Browse all registered product IDs across the supply chain. View codes, classifications, and linked batch records.',
      count: 48,    countLabel:'Records',   colorClass:'card-products',   arrow:'→' },
    { id:'manufacturers', icon:'pi-building',      title:'Manufacturers',
      description:'View all approved manufacturing partners, supplier codes, certifications, and compliance status across sites.',
      count: 12,    countLabel:'Suppliers', colorClass:'card-manufacturers', arrow:'→' },
    { id:'batches',       icon:'pi-box',           title:'Batches',
      description:'Query batches by product ID and date range. Filter by stage or status to trace batch genealogy and QC results.',
      count: 284,   countLabel:'Active',    colorClass:'card-batches',    arrow:'→' },
    { id:'categories',    icon:'pi-folder',        title:'Categories',
      description:'Explore product categorization taxonomy. View category hierarchy, item counts, and classification rules.',
      count: 7,     countLabel:'Categories',colorClass:'card-categories', arrow:'→' },
    { id:'genealogy',     icon:'pi-sitemap',       title:'Genealogy',
      description:'Visualize the full batch genealogy tree — raw materials through semi-finished to finished goods — with QC overlays.',
      count: 'Live', countLabel:'Tree View', colorClass:'card-genealogy',  arrow:'↗' },
  ];

  /* ── sidebar ── */
  sidebarVisible = false;
  activePanel: string | null = null;
  sidebarConfig = { icon: 'pi-box', eyebrow: '', title: '', bgClass: '' };
  sidebarLoading = false;
  sidebarError = false;
  sidebarGroups: SidebarGroup[] = [];
  sidebarFooterLabel = '—';
  sidebarFooterCount = '0 records';
  searchQuery = '';

  /* ── batch filter ── */
  showBatchFilter = false;
  batchFilter: BatchFilterForm = {
    productCode: '', startDate: new Date('2024-01-01'), endDate: new Date(), stage: ''
  };
  stageOptions = [
    { label: 'All Stages', value: '' },
    { label: 'FG — Finished Goods',   value: 'FG' },
    { label: 'SF — Semi-Finished',    value: 'SF' },
    { label: 'PM — Packaging Material', value: 'PM' },
    { label: 'RM — Raw Material',     value: 'RM' },
  ];
  productOptions: { label: string; value: string }[] = [];
  filteredProductSuggestions: string[] = [];
  batchResults: { id: string; name: string; sub: string; sub2: string; color: string; status: string }[] = [];
  batchLoading = false;

  /* ── cached API data ── */
  private cachedProducts: string[] | null = null;
  private cachedManufacturers: string[] | null = null;
  private cachedCategories: string[] | null = null;

  constructor(private svc: GenealogyService, private router: Router) {}

  ngOnInit() {
    this.tickClock();
    this.clockTimer = setInterval(() => this.tickClock(), 1000);
    this.loadStats();
  }

  ngOnDestroy() {
    clearInterval(this.clockTimer);
  }

  private tickClock() {
    const n = new Date();
    this.clock = [n.getHours(), n.getMinutes(), n.getSeconds()]
      .map(x => String(x).padStart(2, '0')).join(':');
  }

  private loadStats() {
    this.svc.getProducts().subscribe({ next: list => {
      this.stats.products = list.length;
      const pCard = this.cards.find(c => c.id === 'products');
      if (pCard) { pCard.count = list.length; }
    }});
    this.svc.getManufacturers().subscribe({ next: list => {
      this.stats.manufacturers = list.length;
      const mCard = this.cards.find(c => c.id === 'manufacturers');
      if (mCard) { mCard.count = list.length; }
    }});
    this.svc.getCategories().subscribe({ next: list => {
      this.stats.categories = list.length;
      const cCard = this.cards.find(c => c.id === 'categories');
      if (cCard) { cCard.count = list.length; }
    }});
    // Load batches count for the first available product
    this.svc.getProducts().pipe(
      switchMap(products => this.svc.getBatches(products[0] ?? ''))
    ).subscribe({
      next: batches => {
        if (batches.length) {
          this.stats.batches = batches.length;
          const bCard = this.cards.find(c => c.id === 'batches');
          if (bCard) { bCard.count = batches.length; }
          const passed = batches.filter(b => b.status === 'released' || b.status === 'pass').length;
          this.stats.passRate = Math.round(passed / batches.length * 100) + '%';
        }
      }
    });
  }

  /* ── Sidebar open/close ── */
  openSidebar(cardId: string) {
    if (cardId === 'genealogy') { this.router.navigate(['/tree']); return; }
    this.activePanel = cardId;
    this.sidebarVisible = true;
    this.searchQuery = '';
    this.batchResults = [];
    this.showBatchFilter = false;
    this.sidebarError = false;

    const cfgMap: Record<string, { icon: string; eyebrow: string; title: string; bgClass: string }> = {
      products:      { icon:'pi-flask',    eyebrow:'Module · Products',      title:'Product Registry',   bgClass:'hdr-products' },
      manufacturers: { icon:'pi-building', eyebrow:'Module · Manufacturers', title:'Supplier Directory', bgClass:'hdr-manufacturers' },
      batches:       { icon:'pi-box',      eyebrow:'Module · Batches',       title:'Batch Query Filter', bgClass:'hdr-batches' },
      categories:    { icon:'pi-folder',   eyebrow:'Module · Categories',    title:'Category Registry',  bgClass:'hdr-categories' },
    };
    this.sidebarConfig = cfgMap[cardId] ?? cfgMap['products'];

    this.sidebarLoading = true;
    this.sidebarGroups = [];

    // Pre-fetch product list for the batch filter dropdown immediately (no timer delay)
    if (cardId === 'batches' && !this.productOptions.length) {
      if (this.cachedProducts) {
        this.productOptions = this.cachedProducts.map(c => ({ label: c, value: c }));
      } else {
        this.svc.getProducts().subscribe({ next: list => {
          this.cachedProducts = list;
          this.productOptions = list.map(c => ({ label: c, value: c }));
        }});
      }
    }

    setTimeout(() => {
      if (cardId === 'products')      this.loadProducts('');
      if (cardId === 'manufacturers') this.loadManufacturers('');
      if (cardId === 'categories')    this.loadCategories('');
      if (cardId === 'batches') {
        this.showBatchFilter = true;
        this.sidebarLoading = false;
        this.setFooter(0, 'Batches');
      }
    }, 250);
  }

  closeSidebar() {
    this.sidebarVisible = false;
    this.activePanel = null;
  }

  onSearch(q: string) {
    this.searchQuery = q;
    if (this.activePanel === 'products')      this.loadProducts(q, true);
    if (this.activePanel === 'manufacturers') this.loadManufacturers(q, true);
    if (this.activePanel === 'categories')    this.loadCategories(q, true);
  }

  /* ── Products ── */
  private loadProducts(filter: string, fromCache = false) {
    if (this.cachedProducts && (fromCache || filter)) {
      this.renderProducts(filter, this.cachedProducts);
      return;
    }
    this.svc.getProducts().subscribe({
      next: list => {
        this.cachedProducts = list;
        this.productOptions = list.map(code => ({ label: code, value: code }));
        this.renderProducts(filter, list);
      },
      error: () => {
        this.sidebarLoading = false;
        this.sidebarError = true;
        this.sidebarGroups = [];
        this.setFooter(0, 'Products');
      }
    });
  }

  private renderProducts(filter: string, all: string[]) {
    const q = filter.toLowerCase();
    const list = all.filter(code => !q || code.toLowerCase().includes(q));
    this.sidebarGroups = [{ label: 'ALL PRODUCTS', items: list.map(code => ({
      id: code, name: code
    }))}];
    this.sidebarLoading = false;
    this.setFooter(list.length, 'Products');
  }

  /* ── Manufacturers ── */
  private loadManufacturers(filter: string, fromCache = false) {
    if (this.cachedManufacturers && (fromCache || filter)) {
      this.renderManufacturers(filter, this.cachedManufacturers);
      return;
    }
    this.svc.getManufacturers().subscribe({
      next: list => {
        this.cachedManufacturers = list;
        this.renderManufacturers(filter, list);
      },
      error: () => {
        this.sidebarLoading = false;
        this.sidebarError = true;
        this.sidebarGroups = [];
        this.setFooter(0, 'Manufacturers');
      }
    });
  }

  private renderManufacturers(filter: string, all: string[]) {
    const q = filter.toLowerCase();
    const list = all.filter(name => !q || name.toLowerCase().includes(q));
    this.sidebarGroups = [{ label: 'ALL MANUFACTURERS', items: list.map((name, i) => ({
      id: name,
      name: name,
      abbr: name.trim().split(/\s+/).slice(0,2).map(w => w[0]).join('').toUpperCase(),
      color: MFR_COLORS[i % MFR_COLORS.length]
    }))}];
    this.sidebarLoading = false;
    this.setFooter(list.length, 'Manufacturers');
  }

  /* ── Categories ── */
  private loadCategories(filter: string, fromCache = false) {
    if (this.cachedCategories && (fromCache || filter)) {
      this.renderCategories(filter, this.cachedCategories);
      return;
    }
    this.svc.getCategories().subscribe({
      next: list => {
        this.cachedCategories = list;
        this.renderCategories(filter, list);
      },
      error: () => {
        this.sidebarLoading = false;
        this.sidebarError = true;
        this.sidebarGroups = [];
        this.setFooter(0, 'Categories');
      }
    });
  }

  private renderCategories(filter: string, all: string[]) {
    const q = filter.toLowerCase();
    const list = all.filter(c => !q || c.toLowerCase().includes(q));
    this.sidebarGroups = [{ label: 'ALL CATEGORIES', items: list.map(c => ({
      id: c, name: c
    }))}];
    this.sidebarLoading = false;
    this.setFooter(list.length, 'Categories');
  }

  /* ── Batch filter ── */
  filterProducts(event: { query: string }) {
    const applyFilter = (list: string[]) => {
      const q = event.query.toLowerCase();
      this.filteredProductSuggestions = list
        .filter(c => !q || c.toLowerCase().includes(q))
        .slice(0, 50);
    };

    if (this.cachedProducts) {
      applyFilter(this.cachedProducts);
    } else {
      // Cache not ready yet — fetch then filter
      this.svc.getProducts().subscribe({ next: list => {
        this.cachedProducts = list;
        this.productOptions = list.map(c => ({ label: c, value: c }));
        applyFilter(list);
      }});
    }
  }

  applyBatchFilter() {
    if (!this.batchFilter.productCode) return;
    this.batchLoading = true;
    this.batchResults = [];
    const from = this.batchFilter.startDate?.toISOString().slice(0,10);
    const to   = this.batchFilter.endDate?.toISOString().slice(0,10);
    this.svc.getBatches(this.batchFilter.productCode, from, to).subscribe({
      next: batches => {
        const stageFilter = this.batchFilter.stage;
        const STAGE_COLORS: Record<string,string> = { FG:'#0b8043', SF:'#ff8f00', PM:'#6a1b9a', RM:'#d32f2f' };
        this.batchResults = batches
          .filter(b => !stageFilter || b.batch_no.startsWith(stageFilter))
          .map(b => {
            const stage = b.batch_no.split('-')[0] ?? 'FG';
            return {
              id: b.batch_no, name: b.product_code,
              sub: `${b.production_date?.slice(0,10) ?? '—'} · ${b.batch_size ?? '—'} kg`,
              sub2: stage,
              color: STAGE_COLORS[stage] ?? '#607d8b',
              status: b.status ?? 'pend'
            };
          });
        this.batchLoading = false;
        this.setFooter(this.batchResults.length, 'Batches');
      },
      error: () => { this.batchLoading = false; this.setFooter(0, 'Batches'); }
    });
  }

  retrySidebar() {
    if (!this.activePanel) return;
    this.sidebarError = false;
    this.sidebarLoading = true;
    this.sidebarGroups = [];
    if (this.activePanel === 'products')      { this.cachedProducts = null; this.loadProducts(''); }
    if (this.activePanel === 'manufacturers') { this.cachedManufacturers = null; this.loadManufacturers(''); }
    if (this.activePanel === 'categories')    { this.cachedCategories = null; this.loadCategories(''); }
  }

  resetBatchFilter() {
    this.batchFilter = { productCode: '', startDate: new Date('2024-01-01'), endDate: new Date(), stage: '' };
    this.batchResults = [];
    this.setFooter(0, 'Batches');
  }

  openBatchTree(batchNo: string) {
    this.router.navigate(['/tree'], { queryParams: { batch: batchNo } });
  }

  private setFooter(count: number, label: string) {
    this.sidebarFooterLabel = `${label} · Last sync: just now`;
    this.sidebarFooterCount = `${count} record${count !== 1 ? 's' : ''}`;
  }

  statusClass(s: string): string {
    const m: Record<string,string> = { Active:'pass', Discontinued:'fail', 'Under Review':'hold' };
    return m[s] ?? 'pend';
  }

  badgeClass(s: string): string {
    const lower = s.toLowerCase();
    if (lower === 'pass' || lower === 'passed' || lower === 'active') return 'badge-pass';
    if (lower === 'fail' || lower === 'failed' || lower === 'discontinued') return 'badge-fail';
    if (lower === 'hold') return 'badge-hold';
    return 'badge-pend';
  }
}
