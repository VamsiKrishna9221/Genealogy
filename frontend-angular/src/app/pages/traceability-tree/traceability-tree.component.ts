import {
  Component, OnInit, OnDestroy, ViewChild, ElementRef, AfterViewInit
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { GenealogyService } from '../../core/services/genealogy.service';
import { STAGE_COLORS, STAGE_NAMES, STATUS_LABEL, BackendBatch, GenealogyGraph, BatchSummary } from '../../core/models/batch.model';

interface BatchNode {
  id: string;
  name: string;
  stage: string;
  qty: string;
  status: string;
  supplier: string;
  exp: string;
  lot: string;
  site: string;
  coa: string;
  qc: Record<string, number>;
  capa?: string;
  children: string[];
  parents?: string[];
}

interface LayoutNode {
  batch: BatchNode;
  x: number;
  y: number;
}

const NODE_W = 210;
const NODE_H = 116;
const GAP_Y  = 14;

@Component({
  selector: 'app-traceability-tree',
  templateUrl: './traceability-tree.component.html',
  styleUrls: ['./traceability-tree.component.scss']
})
export class TraceabilityTreeComponent implements OnInit, OnDestroy, AfterViewInit {

  /* ── static demo data (mirrors the HTML original) ── */
  BATCHES: Record<string, BatchNode> = {
    'FG-00441': {
      id:'FG-00441', name:'Amoxicillin 500mg Tab', stage:'FG',
      qty:'850 kg', status:'pass', supplier:'Internal MFG', exp:'2026-03-15',
      lot:'LOT-2024-MFG-0441', site:'Plant A — Line 3',
      qc:{ moisture:92, assay:98, dissolution:95, hardness:89 },
      coa:'COA-FG-00441.pdf', children:['SF-00122','SF-00189','PM-00099']
    },
    'SF-00122': {
      id:'SF-00122', name:'Granule Blend Alpha', stage:'SF',
      qty:'420 kg', status:'pass', supplier:'Internal', exp:'2025-11-30',
      lot:'LOT-2024-GRN-0122', site:'Plant A — Granulation',
      qc:{ moisture:88, particle:94, blend:96, flow:91 },
      coa:'COA-SF-00122.pdf', children:['RM-00031','RM-00044','RM-00051']
    },
    'SF-00189': {
      id:'SF-00189', name:'Coating Solution Beta', stage:'SF',
      qty:'180 kg', status:'hold', supplier:'Internal', exp:'2025-09-01',
      lot:'LOT-2024-CTG-0189', site:'Plant A — Coating',
      qc:{ viscosity:72, solids:85, adhesion:68, coverage:79 },
      coa:'PENDING — QC IN PROGRESS', children:['RM-00067','RM-00082']
    },
    'PM-00099': {
      id:'PM-00099', name:'Carton + Insert Assembly', stage:'PM',
      qty:'850 pcs', status:'pass', supplier:'PackCo Ltd', exp:'2028-12-31',
      lot:'LOT-PKG-2024-0099', site:'Warehouse B',
      qc:{ print:100, dims:98, barrier:97, label:100 },
      coa:'COA-PM-00099.pdf', children:['PM-00088','PM-00091']
    },
    'RM-00031': {
      id:'RM-00031', name:'Amoxicillin Trihydrate API', stage:'RM',
      qty:'200 kg', status:'pass', supplier:'PharmaChem AG', exp:'2025-06-01',
      lot:'PC-2024-API-0031', site:'Supplier Warehouse',
      qc:{ purity:99, moisture:95, particle:92, micro:100 },
      coa:'COA-RM-00031.pdf', children:[]
    },
    'RM-00044': {
      id:'RM-00044', name:'MCC PH-102 Excipient', stage:'RM',
      qty:'120 kg', status:'pass', supplier:'ExciCorp', exp:'2026-01-10',
      lot:'EC-2024-MCC-0044', site:'Supplier Warehouse',
      qc:{ moisture:97, purity:98, flow:93, compressibility:91 },
      coa:'COA-RM-00044.pdf', children:[]
    },
    'RM-00051': {
      id:'RM-00051', name:'Croscarmellose Sodium', stage:'RM',
      qty:'100 kg', status:'fail', supplier:'ChemBase Ltd', exp:'2024-08-22',
      lot:'CB-2024-CCS-0051', site:'QUARANTINE — Bay 7',
      qc:{ moisture:31, purity:88, swelling:72, particle:85 },
      coa:'FAILED — CAPA-2024-00089', children:[], capa:'CAPA-2024-00089'
    },
    'RM-00067': {
      id:'RM-00067', name:'Opadry White OY-S-28876', stage:'RM',
      qty:'90 kg', status:'pass', supplier:'ColorMatrix', exp:'2026-04-30',
      lot:'CM-2024-OPW-0067', site:'Cold Store C',
      qc:{ viscosity:95, solids:96, color:100, adhesion:94 },
      coa:'COA-RM-00067.pdf', children:[]
    },
    'RM-00082': {
      id:'RM-00082', name:'Purified Water USP', stage:'RM',
      qty:'90 L', status:'pend', supplier:'Internal WFI', exp:'2024-10-01',
      lot:'WFI-2024-0082', site:'WFI Loop — Plant A',
      qc:{ toc:88, conductivity:90, endotoxin:85, micro:0 },
      coa:'IN TESTING', children:[]
    },
    'PM-00088': {
      id:'PM-00088', name:'Folding Carton 60×40mm', stage:'PM',
      qty:'850 pcs', status:'pass', supplier:'BoxCraft', exp:'2028-12-31',
      lot:'BC-2024-CTN-0088', site:'Warehouse B',
      qc:{ print:100, dims:99, score:97, glue:98 },
      coa:'COA-PM-00088.pdf', children:[]
    },
    'PM-00091': {
      id:'PM-00091', name:'Package Insert Leaflet', stage:'PM',
      qty:'850 pcs', status:'pass', supplier:'PrintPro', exp:'2028-12-31',
      lot:'PRN-2024-PIL-0091', site:'Warehouse B',
      qc:{ content:100, print:99, paper:98, dims:100 },
      coa:'COA-PM-00091.pdf', children:[]
    }
  };

  COLUMNS = [
    { label:'FINISHED GOOD',              x:60,  ids:['FG-00441'] },
    { label:'SEMIFINISHED / PACK L1',     x:330, ids:['SF-00122','SF-00189','PM-00099'] },
    { label:'RAW MATERIALS / PACK L2',    x:600, ids:['RM-00031','RM-00044','RM-00051','RM-00067','RM-00082','PM-00088','PM-00091'] }
  ];

  /* ── live loading state ── */
  liveLoading = false;
  liveError = false;
  liveBatchNo: string | null = null;

  /* ── view state ── */
  currentView: 'tree' | 'flat' = 'tree';
  scale = 1;
  selectedId: string | null = null;
  filterQuery = '';

  /* ── layout ── */
  nodePositions: Record<string, { x:number; y:number }> = {};
  canvasW = 900;
  canvasH = 600;

  /* ── connectors ── */
  connectors: Array<{
    d: string; stroke: string; strokeWidth: string; strokeOpacity: string;
    strokeDasharray: string; animPath: string | null; animated: boolean;
    from: string; to: string;
  }> = [];

  /* ── batch list (left panel) ── */
  batchListFiltered: BatchNode[] = [];

  /* ── detail panel ── */
  detailVisible = false;
  detailBatch: BatchNode | null = null;
  detailLineage: string[] = [];
  detailQcEntries: { key: string; val: number }[] = [];

  /* ── batch query (left panel) ── */
  showBatchQuery = false;
  batchQueryFilter = { productCode: '', startDate: null as Date | null, endDate: null as Date | null };
  batchQueryResults: BatchSummary[] = [];
  batchQueryLoading = false;
  filteredProductSuggestions: string[] = [];
  private cachedProducts: string[] | null = null;

  /* ── status bar counts ── */
  sbCounts = { pass:0, fail:0, hold:0, pend:0, total:0 };

  /* ── stage legend ── */
  stageLegend = [
    { code:'FG', label:'FINISHED GOOD',  color:'var(--fg-color)', count:0 },
    { code:'SF', label:'SEMIFINISHED',   color:'var(--sf-color)', count:0 },
    { code:'PM', label:'PACK MATERIAL',  color:'var(--pm-color)', count:0 },
    { code:'RM', label:'RAW MATERIAL',   color:'var(--rm-color)', count:0 },
  ];

  stageColors = STAGE_COLORS;
  stageNames  = STAGE_NAMES;
  statusLabel = STATUS_LABEL;

  @ViewChild('canvasScroll') canvasScrollRef!: ElementRef<HTMLDivElement>;

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private svc: GenealogyService
  ) {}

  ngOnInit() {
    // Pre-fetch product list for the query autocomplete
    this.svc.getProducts().subscribe({ next: list => { this.cachedProducts = list; } });

    this.route.queryParamMap.subscribe(params => {
      const batchParam = params.get('batch');
      if (batchParam) {
        this.liveBatchNo = batchParam;
        this.loadFromBackend(batchParam);
      } else {
        this.initLayout();
      }
    });
  }

  private initLayout() {
    this.computeLayout();
    this.buildConnectors();
    this.updateBatchList();
    this.computeStatusBar();
    this.computeLegendCounts();
  }

  /* ── Convert backend GenealogyGraph → component data ── */
  private loadFromBackend(batchNo: string) {
    this.liveLoading = true;
    this.liveError = false;
    this.svc.getFullTree(batchNo).subscribe({
      next: (graph: GenealogyGraph) => {
        this.applyGraph(graph);
        this.liveLoading = false;
      },
      error: () => {
        this.liveError = true;
        this.liveLoading = false;
        // Fall back to static demo data
        this.initLayout();
      }
    });
  }

  private applyGraph(graph: GenealogyGraph) {
    // Build BATCHES from graph nodes + edges
    const newBatches: Record<string, BatchNode> = {};

    // Collect children per node from edges (edge.source = component, edge.target = product)
    const childrenMap: Record<string, string[]> = {};
    for (const edge of graph.edges) {
      if (!childrenMap[edge.target]) childrenMap[edge.target] = [];
      childrenMap[edge.target].push(edge.source);
    }

    for (const node of graph.nodes) {
      const b = (node.data['batch'] ?? {}) as BackendBatch;
      const id = node.id;
      const stage = b.is_finished_good ? 'FG'
                  : b.is_semi_finished  ? 'SF'
                  : (b.category ?? '').toUpperCase().includes('PACK') ||
                    (b.category ?? '').toUpperCase().includes('LABEL') ||
                    (b.category ?? '').toUpperCase().includes('CARTON') ||
                    (b.category ?? '').toUpperCase().includes('FOIL') ||
                    (b.category ?? '').toUpperCase().includes('BOTTLE') ||
                    (b.category ?? '').toUpperCase().includes('LEAFLET') ||
                    (b.category ?? '').toUpperCase().includes('CAP') ||
                    (b.category ?? '').toUpperCase().includes('SHIPPER')
                    ? 'PM' : 'RM';

      const statusMap: Record<string, string> = {
        released: 'pass', rejected: 'fail', quarantine: 'hold', in_process: 'pend'
      };

      const qc: Record<string, number> = {};
      if (b.test_pass_rate != null) qc['pass_rate'] = Math.round(b.test_pass_rate);
      if (b.test_passed  != null) qc['passed']    = b.test_passed;
      if (b.test_total   != null) qc['total']     = b.test_total;

      newBatches[id] = {
        id,
        name: b.description ?? b.product_code ?? id,
        stage,
        qty: b.batch_size != null ? `${b.batch_size} kg` : '—',
        status: statusMap[b.status] ?? 'pend',
        supplier: b.manufacturer ?? 'Internal',
        exp: b.batch_date ? b.batch_date.slice(0, 10) : '—',
        lot: b.order_no ?? '—',
        site: b.category ?? '—',
        coa: '—',
        qc,
        children: childrenMap[id] ?? []
      };
    }

    this.BATCHES = newBatches;

    // Rebuild COLUMNS grouping by stage
    const fgIds  = Object.values(newBatches).filter(b => b.stage === 'FG').map(b => b.id);
    const sfIds  = Object.values(newBatches).filter(b => b.stage === 'SF').map(b => b.id);
    const pmIds  = Object.values(newBatches).filter(b => b.stage === 'PM').map(b => b.id);
    const rmIds  = Object.values(newBatches).filter(b => b.stage === 'RM').map(b => b.id);

    const cols: typeof this.COLUMNS = [];
    if (fgIds.length)  cols.push({ label: 'FINISHED GOOD',         x: 60,  ids: fgIds });
    if (sfIds.length)  cols.push({ label: 'SEMIFINISHED',          x: 330, ids: sfIds });
    if (pmIds.length && rmIds.length) {
      cols.push({ label: 'PACK / RAW MATERIAL', x: 600, ids: [...pmIds, ...rmIds] });
    } else if (pmIds.length) {
      cols.push({ label: 'PACK MATERIAL', x: 600, ids: pmIds });
    } else if (rmIds.length) {
      cols.push({ label: 'RAW MATERIAL',  x: 600, ids: rmIds });
    }
    this.COLUMNS = cols;

    this.initLayout();
  }

  ngAfterViewInit() {}
  ngOnDestroy() {}

  /* ── Layout ── */
  computeLayout() {
    this.nodePositions = {};
    this.COLUMNS.forEach(col => {
      col.ids.forEach((id, i) => {
        this.nodePositions[id] = { x: col.x, y: 40 + i * (NODE_H + GAP_Y) };
      });
    });
    const allIds = this.COLUMNS.flatMap(c => c.ids);
    this.canvasW = 600 + NODE_W + 100;
    this.canvasH = Math.max(...allIds.map(id => (this.nodePositions[id]?.y ?? 0) + NODE_H)) + 80;
  }

  /* ── Connectors ── */
  buildConnectors() {
    this.connectors = [];
    Object.entries(this.BATCHES).forEach(([pid, parent]) => {
      const pp = this.nodePositions[pid];
      if (!pp || !parent.children.length) return;
      parent.children.forEach(cid => {
        const cp = this.nodePositions[cid];
        if (!cp) return;
        const x1 = pp.x + NODE_W, y1 = pp.y + NODE_H / 2;
        const x2 = cp.x,         y2 = cp.y + NODE_H / 2;
        const mx = (x1 + x2) / 2;
        const child = this.BATCHES[cid];
        const col = child.status === 'fail' ? '#ff5252' :
                    child.status === 'hold' ? '#ffab40' :
                    child.status === 'pend' ? '#4fc3f7' :
                    (STAGE_COLORS[child.stage] ?? '#607d8b');
        const d = `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`;
        this.connectors.push({
          d, stroke: col,
          strokeWidth: child.status === 'fail' ? '2' : '1.5',
          strokeOpacity: child.status === 'fail' ? '0.7' : '0.3',
          strokeDasharray: child.status === 'fail' ? '4 3' : child.status === 'pend' ? '3 3' : 'none',
          animPath: child.status === 'pass' ? d : null,
          animated: child.status === 'pass',
          from: pid, to: cid
        });
      });
    });
  }

  /* ── Node interactions ── */
  selectNode(id: string) {
    this.selectedId = id;
    const b = this.BATCHES[id];
    if (!b) return;
    this.detailBatch = b;
    this.detailQcEntries = Object.entries(b.qc).map(([key, val]) => ({ key, val }));
    this.detailLineage = this.buildLineage(id);
    this.detailVisible = true;
  }

  private buildLineage(id: string): string[] {
    const path: string[] = [];
    let cur: string | undefined = id;
    while (cur) {
      path.unshift(cur);
      const parent = Object.entries(this.BATCHES).find(([,p]) => p.children.includes(cur!));
      cur = parent?.[0];
    }
    return path;
  }

  closeDetail() {
    this.detailVisible = false;
    this.selectedId = null;
  }

  isSelected(id: string)    { return this.selectedId === id; }
  isDimmed(id: string) {
    if (!this.selectedId) return false;
    const b = this.BATCHES[this.selectedId];
    if (!b) return false;
    const related = new Set([this.selectedId, ...(b.children ?? [])]);
    Object.entries(this.BATCHES).forEach(([pid,p]) => {
      if (p.children.includes(this.selectedId!)) related.add(pid);
    });
    return !related.has(id);
  }

  connectorHighlight(c: { from:string; to:string; strokeOpacity:string; strokeWidth:string }) {
    if (!this.selectedId) return { opacity: c.strokeOpacity, width: c.strokeWidth };
    const b = this.BATCHES[this.selectedId];
    const related = new Set([this.selectedId, ...(b?.children ?? [])]);
    Object.entries(this.BATCHES).forEach(([pid,p]) => {
      if (p.children.includes(this.selectedId!)) related.add(pid);
    });
    if (related.has(c.from) && related.has(c.to)) return { opacity: '0.9', width: '2' };
    return { opacity: '0.05', width: c.strokeWidth };
  }

  /* ── Batch list ── */
  updateBatchList(filter = '') {
    const q = filter.toLowerCase();
    this.batchListFiltered = Object.values(this.BATCHES)
      .filter(b => !q || b.id.toLowerCase().includes(q) || b.name.toLowerCase().includes(q));
  }

  onBatchSearch(v: string) { this.filterQuery = v; this.updateBatchList(v); }

  clickBatchListItem(id: string) {
    this.selectNode(id);
    this.scrollToNode(id);
  }

  private scrollToNode(id: string) {
    const pos = this.nodePositions[id];
    if (!pos || !this.canvasScrollRef) return;
    this.canvasScrollRef.nativeElement.scrollTo({
      left: pos.x - 100, top: pos.y - 80, behavior: 'smooth'
    });
  }

  /* ── Zoom ── */
  zoom(delta: number) { this.scale = Math.min(1.5, Math.max(0.4, this.scale + delta)); }
  resetZoom()         { this.scale = 1; }
  get zoomLabel()     { return Math.round(this.scale * 100) + '%'; }

  /* ── Controls ── */
  setView(v: 'tree' | 'flat') { this.currentView = v; }
  expandAll()  {}
  collapseAll(){}
  exportTree() {
    const blob = new Blob([JSON.stringify(this.BATCHES, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'genealogy-FG-00441.json';
    a.click();
  }

  filterByStage(code: string) { this.updateBatchList(code); }

  /* ── Status bar ── */
  private computeStatusBar() {
    const all = Object.values(this.BATCHES);
    this.sbCounts = {
      pass: all.filter(b => b.status === 'pass').length,
      fail: all.filter(b => b.status === 'fail').length,
      hold: all.filter(b => b.status === 'hold').length,
      pend: all.filter(b => b.status === 'pend').length,
      total: all.length
    };
  }

  private computeLegendCounts() {
    const all = Object.values(this.BATCHES);
    this.stageLegend.forEach(l => {
      l.count = all.filter(b => b.stage === l.code).length;
    });
  }

  /* ── Helpers ── */
  get batchesByStage(): Record<string, BatchNode[]> {
    const groups: Record<string, BatchNode[]> = { FG:[], SF:[], PM:[], RM:[] };
    this.batchListFiltered.forEach(b => { groups[b.stage]?.push(b); });
    return groups;
  }

  nodeColor(b: BatchNode)  { return STAGE_COLORS[b.stage] ?? '#607d8b'; }
  avgQC(b: BatchNode)      {
    const vals = Object.values(b.qc);
    return vals.length ? Math.round(vals.reduce((a,c) => a+c, 0) / vals.length) : 0;
  }
  qcColor(v: number)       { return v < 75 ? 'var(--fail)' : v < 88 ? 'var(--hold)' : 'var(--pass)'; }
  statusDotColor(s: string){ const m: Record<string,string> = { pass:'var(--pass)',fail:'var(--fail)',hold:'var(--hold)',pend:'var(--pend)' }; return m[s] ?? 'var(--text-dim)'; }

  nodeIds() { return Object.keys(this.BATCHES); }
  posOf(id: string) { return this.nodePositions[id] ?? { x:0, y:0 }; }

  spacer(n: number): number[] { return Array(n).fill(0); }

  /* ── Batch query (left panel) ── */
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
      this.svc.getProducts().subscribe({ next: list => {
        this.cachedProducts = list;
        applyFilter(list);
      }});
    }
  }

  applyBatchQuery() {
    if (!this.batchQueryFilter.productCode) return;
    this.batchQueryLoading = true;
    this.batchQueryResults = [];
    const from = this.batchQueryFilter.startDate?.toISOString().slice(0, 10);
    const to   = this.batchQueryFilter.endDate?.toISOString().slice(0, 10);
    this.svc.getBatches(this.batchQueryFilter.productCode, from, to).subscribe({
      next: batches => { this.batchQueryResults = batches; this.batchQueryLoading = false; },
      error: () => { this.batchQueryLoading = false; }
    });
  }

  loadBatchFromQuery(batchNo: string) {
    this.liveBatchNo = batchNo;
    this.router.navigate([], { queryParams: { batch: batchNo }, replaceUrl: true });
    this.loadFromBackend(batchNo);
  }

  clearBatchQuery() {
    this.batchQueryResults = [];
    this.batchQueryFilter = { productCode: '', startDate: null, endDate: null };
    this.showBatchQuery = false;
  }

  batchStatusColor(status: string): string {
    const m: Record<string, string> = {
      released: 'var(--pass)', rejected: 'var(--fail)',
      quarantine: 'var(--hold)', in_process: 'var(--pend)'
    };
    return m[status] ?? 'var(--text-dim)';
  }

  /* ── Navigate to batch detail (CPP/CQA) ── */
  openBatchDetail(batchNo: string) {
    this.router.navigate(['/batch', batchNo]);
  }

  goToDashboard() { this.router.navigate(['/']); }

  /* ── Flat list ── */
  get flatBatches() { return Object.values(this.BATCHES); }
}
