import {
  Component, OnInit, OnDestroy, ViewChild, ElementRef, AfterViewInit
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { forkJoin, of } from 'rxjs';
import { catchError } from 'rxjs/operators';
import {
  STAGE_COLORS, STAGE_NAMES, STATUS_LABEL, BackendBatch, GenealogyGraph,
  GenealogyNode, BatchSummary, VendorBatch, Plant, TestResultSummary, TestResultRow
} from '../../core/models/batch.model';
import { TraceabilityTreeFacade } from './traceability-tree.facade';
import {
  batchNodeFromGraphNode as mapBatchNodeFromGraphNode,
  batchNodeFromSummary as mapBatchNodeFromSummary,
  computeStage as mapComputeStage,
  mapQcRows as mapQcRowsToView,
  stageFromProductSelection,
} from './traceability-tree.mapper';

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
  testTotal?: number;
  testPassed?: number;
  testFailed?: number;
  capa?: string;
  children: string[];
  parents?: string[];
}

interface LayoutNode {
  batch: BatchNode;
  x: number;
  y: number;
}

interface TypeCard {
  id: string;
  label: string;
  fullLabel: string;
  paramName: string;
  icon: string;
  color: string;
  bgColor: string;
  count: number;
}

type QcStatus = 'passed' | 'failed' | 'unknown';

interface QcTestView {
  index: number;
  testName: string;
  status: QcStatus;
  module: string;
  type: string;
  testDate: string;
  duration: string;
  arNo: string;
  resultNo: string;
  testCode: string;
  criticalFlag: string;
  limit: string;
  lsl: string;
  usl: string;
  createdBy: string;
  review: string;
  investigation: string;
  pfSummary: string;
}

type DatePreset = 'quarterly' | 'halfyearly' | 'annual' | 'custom';

const FIXED_DATE_RANGES: Record<Exclude<DatePreset, 'custom'>, { start: string; end: string }> = {
  quarterly: { start: '2025-10-01', end: '2025-12-31' },
  halfyearly: { start: '2025-06-01', end: '2025-12-31' },
  annual: { start: '2025-01-01', end: '2025-12-31' },
};

const CUSTOM_YEARS = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025];

type ExpandSide = 'left' | 'right';
interface VisualLink { from: string; to: string; }

const NODE_W = 210;
const NODE_H = 116;
const GAP_Y  = 14;
const STAGE_FLOW = ['RM', 'SF', 'PM', 'FG'] as const;
type StageKey = typeof STAGE_FLOW[number];

const STAGE_ALIASES: Record<string, StageKey> = {
  RM: 'RM',
  RAW_MATERIAL: 'RM',
  SF: 'SF',
  SFG: 'SF',
  SEMIFINISHED: 'SF',
  SEMI_FINISHED: 'SF',
  PM: 'PM',
  PACK_MATERIAL: 'PM',
  PACKING_MATERIAL: 'PM',
  FG: 'FG',
  FINISHED_GOOD: 'FG'
};

const SIDE_TARGETS: Record<StageKey, Partial<Record<ExpandSide, StageKey>>> = {
  RM: { right: 'SF' },
  SF: { left: 'RM', right: 'PM' },
  PM: { left: 'SF', right: 'FG' },
  FG: { left: 'PM' }
};

const PARAM_NAME_STYLE: Record<string, { icon: string; color: string; bgColor: string; fullLabel: string }> = {
  FG:  { icon: 'pi-check-circle', color: '#0b8043', bgColor: 'rgba(11,128,67,0.1)',   fullLabel: 'Finished Good'  },
  SFG: { icon: 'pi-circle-fill',  color: '#ff8f00', bgColor: 'rgba(255,143,0,0.1)',   fullLabel: 'Semi-Finished'  },
  RM:  { icon: 'pi-box',          color: '#d32f2f', bgColor: 'rgba(211,47,47,0.1)',   fullLabel: 'Raw Material'   },
  PM:  { icon: 'pi-tag',          color: '#6a1b9a', bgColor: 'rgba(106,27,154,0.1)',  fullLabel: 'Pack Material'  },
  CB:  { icon: 'pi-cog',          color: '#0277bd', bgColor: 'rgba(2,119,189,0.1)',   fullLabel: 'Custom Blend'   },
};

@Component({
  selector: 'app-traceability-tree',
  templateUrl: './traceability-tree.component.html',
  styleUrls: ['./traceability-tree.component.scss']
})
export class TraceabilityTreeComponent implements OnInit, OnDestroy, AfterViewInit {

  BATCHES: Record<string, BatchNode> = {};

  COLUMNS: { label: string; x: number; ids: string[] }[] = [];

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
    strokeDasharray: string;
    from: string; to: string;
  }> = [];

  /* ── batch list (left panel) ── */
  batchListFiltered: BatchNode[] = [];

  /* ── detail panel ── */
  detailVisible = false;
  detailBatch: BatchNode | null = null;
  detailLineage: string[] = [];
  detailQcEntries: { key: string; val: number }[] = [];
  detailParents: string[] = [];

  /* ── vendor details overlay ── */
  vendorVisible = false;
  vendorBatch: BatchNode | null = null;
  vendorBatches: VendorBatch[] = [];
  vendorLoading = false;
  vendorError = false;

  /* QC test results overlay */
  qcVisible = false;
  qcBatch: BatchNode | null = null;
  qcSummary: TestResultSummary | null = null;
  qcRows: QcTestView[] = [];
  qcLoading = false;
  qcError = false;

  get vendorRmBatches(): VendorBatch[] {
    return this.vendorBatches.filter(b => b.product_type === 'RAW_MATERIAL');
  }
  get vendorPmBatches(): VendorBatch[] {
    return this.vendorBatches.filter(b => b.product_type === 'PACKING_MATERIAL');
  }

  openVendorPanel(event: Event, b: BatchNode) {
    event.stopPropagation();
    this.vendorBatch = b;
    this.vendorVisible = true;
    this.vendorBatches = [];
    this.vendorLoading = true;
    this.vendorError = false;
    this.facade.getVendorBatches(b.supplier).subscribe({
      next: list => { this.vendorBatches = list; this.vendorLoading = false; },
      error: () => { this.vendorError = true; this.vendorLoading = false; }
    });
  }

  closeVendorPanel() {
    this.vendorVisible = false;
    this.vendorBatch = null;
  }

  openVendorIntelligence(event: Event, b: BatchNode | null) {
    event.stopPropagation();
    this.vendorVisible = false;
    this.router.navigate(['/vendor-intelligence'], {
      queryParams: b?.supplier ? { vendor: b.supplier } : {}
    });
  }

  vendorTypeColor(type: string): string {
    const m: Record<string, string> = {
      RAW_MATERIAL: 'var(--rm-color)',
      PACKING_MATERIAL: 'var(--pm-color)',
      FG: 'var(--fg-color)',
      SFG: 'var(--sf-color)',
    };
    return m[type] ?? 'var(--text-dim)';
  }

  /* ── expand (lazy load) state ── */
  openQcPanel(event: Event, b: BatchNode) {
    event.stopPropagation();
    this.qcBatch = b;
    this.qcVisible = true;
    this.qcSummary = null;
    this.qcRows = [];
    this.qcLoading = true;
    this.qcError = false;

    this.facade.getTestResults(this.actualBatchNo(b.id)).subscribe({
      next: summary => {
        this.qcSummary = summary;
        this.qcRows = this.mapQcRows(summary.tests ?? []);
        this.qcLoading = false;
      },
      error: () => {
        this.qcError = true;
        this.qcLoading = false;
      }
    });
  }

  closeQcPanel() {
    this.qcVisible = false;
    this.qcBatch = null;
    this.qcSummary = null;
    this.qcRows = [];
    this.qcLoading = false;
    this.qcError = false;
  }

  expandingKeys = new Set<string>();
  expandedKeys = new Set<string>();
  expansionAdded = new Map<string, string[]>(); // expansion key -> nodes added by that click
  expansionLinks = new Map<string, VisualLink[]>(); // expansion key -> visual links added by that click

  /* ── product / batch filter panels ── */
  panelLevel = 0;
  plants: Plant[] = [];
  selectedPlantSk = 3;
  totalProducts = 0;
  productNames: Record<string, string> = {};
  typeCards: TypeCard[] = [];
  productsLoading = false;
  private productsByType: Record<string, string[]> = {};
  selectedType: TypeCard | null = null;
  displayedProducts: string[] = [];
  productSearch = '';
  datePreset: DatePreset = 'annual';
  customYears = CUSTOM_YEARS;
  selectedYear: number | null = null;
  customFrom = '';
  customTo = '';
  selectedProduct: string | null = null;
  productBatches: BatchSummary[] = [];
  batchesLoading = false;
  batchesError = false;
  private filterDataLoaded = false;

  private readonly STAGE_COLORS: Record<string, string> = {
    FG: '#0b8043', SF: '#ff8f00', SFG: '#ff8f00', PM: '#6a1b9a', RM: '#d32f2f', CB: '#0277bd'
  };

  /* ── status bar counts ── */
  sbCounts = { pass:0, fail:0, hold:0, pend:0, total:0 };

  stageColors = STAGE_COLORS;
  stageNames  = STAGE_NAMES;
  statusLabel = STATUS_LABEL;

  @ViewChild('canvasScroll') canvasScrollRef!: ElementRef<HTMLDivElement>;

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private facade: TraceabilityTreeFacade
  ) {}

  get hasBatch(): boolean { return Object.keys(this.BATCHES).length > 0; }

  ngOnInit() {
    this.loadFilterData();
    const batchParam = this.route.snapshot.queryParamMap.get('batch');
    if (batchParam) {
      this.liveBatchNo = batchParam;
      this.loadFromBackend(batchParam);
    }
  }

  private initLayout() {
    this.computeLayout();
    this.buildConnectors();
    this.updateBatchList();
    this.computeStatusBar();
  }

  /* ── Convert backend GenealogyGraph → component data ── */
  private loadFromBackend(batchNo: string) {
    this.liveLoading = true;
    this.liveError = false;
    this.expandedKeys = new Set<string>();
    this.expandingKeys = new Set<string>();
    this.expansionAdded = new Map();
    this.expansionLinks = new Map();
    this.facade.getGenealogy(batchNo).subscribe({
      next: (graph: GenealogyGraph) => {
        this.applyRootOnly(graph, batchNo);
        this.liveLoading = false;
      },
      error: () => {
        this.liveError = true;
        this.liveLoading = false;
      }
    });
  }

  private applyRootOnly(graph: GenealogyGraph, rootId: string) {
    const rootNode = graph.nodes.find(n => n.id === rootId);
    if (!rootNode) { this.applyGraph(graph); return; }
    const rootBatch = mapBatchNodeFromGraphNode(rootNode, rootId);
    this.BATCHES = {
      [rootId]: rootBatch
    };
    this.currentView = 'tree';
    this.selectedId = null;
    this.detailVisible = false;
    this.rebuildColumns();
    this.initLayout();
  }

  toggleNodeSide(event: Event, id: string, side: ExpandSide) {
    event.stopPropagation();
    if (this.isExpandingSide(id, side)) return;
    if (this.isExpandedSide(id, side)) this.collapseNodeSide(id, side);
    else this.expandNodeSide(id, side);
  }

  private expandNodeSide(id: string, side: ExpandSide) {
    const key = this.expansionKey(id, side);
    if (this.expandingKeys.has(key) || this.expandedKeys.has(key)) return;
    const beforeIds = new Set(Object.keys(this.BATCHES));
    this.expandingKeys = new Set(this.expandingKeys).add(key);

    this.facade.getGenealogy(id).subscribe({
      next: (graph: GenealogyGraph) => this.applySideExpansion(id, side, graph, key, beforeIds),
      error: () => this.cancelExpansion(key)
    });
  }

  private applySideExpansion(id: string, side: ExpandSide, graph: GenealogyGraph, key: string, beforeIds: Set<string>) {
    const stage = this.normalizeStage(this.BATCHES[id]?.stage);
    if (stage === 'SF' && side === 'right') {
      this.expandSfgToPackingMaterials(id, graph, key, beforeIds);
      return;
    }
    if (stage === 'PM' && side === 'left') {
      this.expandPackingMaterialToSfg(id, graph, key, beforeIds);
      return;
    }
    const links = this.applySideGraphLinks(id, side, graph);
    this.finishExpansion(key, beforeIds, links);
  }

  private applySideGraphLinks(id: string, side: ExpandSide, graph: GenealogyGraph): VisualLink[] {
    const links: VisualLink[] = [];
    const originStage = this.normalizeStage(this.BATCHES[id]?.stage ?? this.graphNodeStage(graph, id) ?? undefined);
    for (const edge of graph.edges) {
      if (edge.source !== id && edge.target !== id) continue;
      const otherId = edge.source === id ? edge.target : edge.source;
      const otherStage = this.normalizeStage(this.graphNodeStage(graph, otherId) ?? undefined);
      if (!this.isStageOnSide(originStage, otherStage, side)) continue;
      this.upsertGraphNode(graph, edge.source);
      this.upsertGraphNode(graph, edge.target);
      const link = this.visualLinkByStage(id, otherId, edge, graph);
      if (this.addVisualLink(link.from, link.to)) links.push(link);
    }
    return links;
  }

  private expandSfgToPackingMaterials(id: string, graph: GenealogyGraph, key: string, beforeIds: Set<string>) {
    const directLinks = this.applySideGraphLinks(id, 'right', graph);
    const fgIds = this.relatedNodeIdsByStage(id, graph, 'FG', 'right');
    if (!fgIds.length) {
      this.finishExpansion(key, beforeIds, directLinks);
      return;
    }
    forkJoin(fgIds.map(fgId => this.facade.getGenealogy(fgId).pipe(catchError(() => of(null))))).subscribe(graphs => {
      const links: VisualLink[] = [...directLinks];
      for (const fgGraph of graphs) {
        if (!fgGraph) continue;
        for (const edge of fgGraph.edges) {
          if (this.graphNodeStage(fgGraph, edge.source) !== 'PM' || this.graphNodeStage(fgGraph, edge.target) !== 'FG') continue;
          this.upsertGraphNode(fgGraph, edge.source);
          if (this.addVisualLink(id, edge.source)) links.push({ from: id, to: edge.source });
        }
      }
      this.finishExpansion(key, beforeIds, links);
    });
  }

  private expandPackingMaterialToSfg(id: string, graph: GenealogyGraph, key: string, beforeIds: Set<string>) {
    const directLinks = this.applySideGraphLinks(id, 'left', graph);
    const fgIds = this.relatedNodeIdsByStage(id, graph, 'FG', 'right');
    if (!fgIds.length) {
      this.finishExpansion(key, beforeIds, directLinks);
      return;
    }
    forkJoin(fgIds.map(fgId => this.facade.getGenealogy(fgId).pipe(catchError(() => of(null))))).subscribe(graphs => {
      const links: VisualLink[] = [...directLinks];
      for (const fgGraph of graphs) {
        if (!fgGraph) continue;
        for (const edge of fgGraph.edges) {
          if (this.graphNodeStage(fgGraph, edge.source) !== 'SF' || this.graphNodeStage(fgGraph, edge.target) !== 'FG') continue;
          this.upsertGraphNode(fgGraph, edge.source);
          if (this.addVisualLink(edge.source, id)) links.push({ from: edge.source, to: id });
        }
      }
      this.finishExpansion(key, beforeIds, links);
    });
  }

  private finishExpansion(key: string, beforeIds: Set<string>, links: VisualLink[]) {
    const nextExpanding = new Set(this.expandingKeys);
    nextExpanding.delete(key);
    this.expandingKeys = nextExpanding;
    this.expandedKeys = new Set(this.expandedKeys).add(key);
    this.expansionAdded.set(key, Object.keys(this.BATCHES).filter(k => !beforeIds.has(k)));
    this.expansionLinks.set(key, links);
    this.refreshTree();
  }

  private cancelExpansion(key: string) {
    const next = new Set(this.expandingKeys);
    next.delete(key);
    this.expandingKeys = next;
  }

  private applyGraph(graph: GenealogyGraph) {
    const newBatches: Record<string, BatchNode> = {};

    for (const node of graph.nodes) {
      const id = node.id;
      newBatches[id] = this.batchNodeFromGraphNode(node);
    }

    this.BATCHES = newBatches;
    for (const edge of graph.edges) {
      const link = this.visualLinkByStage(edge.source, edge.target, edge, graph);
      this.addVisualLink(link.from, link.to);
    }
    this.rebuildColumns();
    this.initLayout();
  }

  private batchNodeFromGraphNode(node: GenealogyNode): BatchNode {
    return mapBatchNodeFromGraphNode(node);
  }

  private upsertGraphNode(graph: GenealogyGraph, id: string) {
    if (this.BATCHES[id]) return;
    const node = graph.nodes.find(n => n.id === id);
    if (!node) return;
    this.BATCHES[id] = this.batchNodeFromGraphNode(node);
  }

  private graphNodeStage(graph: GenealogyGraph, id: string): string | null {
    const existing = this.BATCHES[id]?.stage;
    if (existing) return existing;
    const node = graph.nodes.find(n => n.id === id);
    if (!node) return null;
    return this.computeStage((node.data['batch'] ?? {}) as BackendBatch);
  }

  private relatedNodeIdsByStage(id: string, graph: GenealogyGraph, stage: StageKey, side: ExpandSide): string[] {
    const ids = new Set<string>();
    const originStage = this.normalizeStage(this.BATCHES[id]?.stage ?? this.graphNodeStage(graph, id) ?? undefined);
    for (const edge of graph.edges) {
      if (edge.source !== id && edge.target !== id) continue;
      const otherId = edge.source === id ? edge.target : edge.source;
      const otherStage = this.normalizeStage(this.graphNodeStage(graph, otherId) ?? undefined);
      if (otherStage === stage && this.isStageOnSide(originStage, otherStage, side)) ids.add(otherId);
    }
    return [...ids];
  }

  private visualLinkByStage(id: string, otherId: string, edge: { source: string; target: string }, graph: GenealogyGraph): VisualLink {
    const stage = this.normalizeStage(this.BATCHES[id]?.stage ?? this.graphNodeStage(graph, id) ?? undefined);
    const otherStage = this.normalizeStage(this.BATCHES[otherId]?.stage ?? this.graphNodeStage(graph, otherId) ?? undefined);
    const index = this.stageIndex(stage);
    const otherIndex = this.stageIndex(otherStage);
    if (index >= 0 && otherIndex >= 0 && index !== otherIndex) {
      return index < otherIndex ? { from: id, to: otherId } : { from: otherId, to: id };
    }
    return { from: edge.source, to: edge.target };
  }

  private isStageOnSide(originStage: StageKey | null, otherStage: StageKey | null, side: ExpandSide): boolean {
    const originIndex = this.stageIndex(originStage);
    const otherIndex = this.stageIndex(otherStage);
    if (originIndex < 0 || otherIndex < 0 || originIndex === otherIndex) return false;
    return side === 'left' ? otherIndex < originIndex : otherIndex > originIndex;
  }

  private stageIndex(stage: StageKey | null): number {
    return stage ? STAGE_FLOW.indexOf(stage) : -1;
  }

  private addVisualLink(from: string, to: string): boolean {
    if (!this.BATCHES[from] || !this.BATCHES[to] || from === to) return false;
    if (this.BATCHES[from].children.includes(to)) return false;
    this.BATCHES[from].children.push(to);
    return true;
  }

  private removeVisualLink(from: string, to: string) {
    if (!this.BATCHES[from]) return;
    this.BATCHES[from].children = this.BATCHES[from].children.filter(id => id !== to);
  }

  private computeStage(b: BackendBatch): string {
    if (b.product_type === 'FG')               return 'FG';
    if (b.product_type === 'SFG')              return 'SF';
    if (b.product_type === 'PACKING_MATERIAL') return 'PM';
    if (b.product_type === 'RAW_MATERIAL')     return 'RM';
    return 'RM'; // default for UNKNOWN (SAP type not in parent_child)
  }

  private rebuildColumns() {
    const batches = Object.values(this.BATCHES);
    const stageLabel: Record<string, string> = {
      RM: 'RAW MATERIAL',
      SF: 'SEMIFINISHED',
      PM: 'PACK MATERIAL',
      FG: 'FINISHED GOOD'
    };
    this.COLUMNS = STAGE_FLOW.map((stage, i) => ({
      label: stageLabel[stage],
      x: 60 + i * 270,
      ids: batches.filter(b => b.stage === stage).map(b => b.id)
    }));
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
    const maxX = this.COLUMNS.length ? Math.max(...this.COLUMNS.map(c => c.x)) : 60;
    this.canvasW = maxX + NODE_W + 120;
    this.canvasH = (allIds.length ? Math.max(...allIds.map(id => (this.nodePositions[id]?.y ?? 0) + NODE_H)) : 220) + 80;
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
    this.detailParents = Object.entries(this.BATCHES)
      .filter(([, p]) => p.children.includes(id))
      .map(([pid]) => pid);
    this.detailVisible = true;
  }

  get parentBatchesLabel(): string {
    const stage = this.detailBatch?.stage ?? '';
    const prev = this.sideTargetStage(stage, 'left');
    if (prev) return `// Related ${this.stageNames[prev] ?? prev}`;
    return "// Parent Batches";
  }

  get childBatchesLabel(): string {
    const stage = this.detailBatch?.stage ?? '';
    const next = this.sideTargetStage(stage, 'right');
    if (next) return `// Related ${this.stageNames[next] ?? next}`;
    return "// Child Batches";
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
    this.detailParents = [];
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

  canUseSide(b: BatchNode, side: ExpandSide): boolean {
    return this.sideTargetStage(b.stage, side) !== null;
  }

  isExpandedSide(id: string, side: ExpandSide): boolean {
    return this.expandedKeys.has(this.expansionKey(id, side));
  }

  isExpandingSide(id: string, side: ExpandSide): boolean {
    return this.expandingKeys.has(this.expansionKey(id, side));
  }

  sideButtonLabel(id: string, side: ExpandSide): string {
    if (this.isExpandingSide(id, side)) return '...';
    return this.isExpandedSide(id, side) ? '-' : '+';
  }

  nodeSideTitle(b: BatchNode, side: ExpandSide): string {
    const target = this.sideTargetStage(b.stage, side);
    const targetName = target ? (this.stageNames[target] ?? target) : '';
    return `${this.isExpandedSide(b.id, side) ? 'Collapse' : 'Expand'} ${targetName}`;
  }

  private expansionKey(id: string, side: ExpandSide): string {
    return `${id}:${side}`;
  }

  private sideTargetStage(stage: string | undefined, side: ExpandSide): string | null {
    const normalized = this.normalizeStage(stage);
    return normalized ? (SIDE_TARGETS[normalized][side] ?? null) : null;
  }

  private normalizeStage(stage: string | undefined): StageKey | null {
    if (!stage) return null;
    const key = String(stage).trim().toUpperCase().replace(/[\s-]+/g, '_');
    return STAGE_ALIASES[key] ?? null;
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

  goToTrends() { this.router.navigate(['/trends']); }

  exportTree() {
    const blob = new Blob([JSON.stringify(this.BATCHES, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'genealogy-FG-00441.json';
    a.click();
  }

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

  /* ── Helpers ── */
  get batchesByStage(): Record<string, BatchNode[]> {
    const groups: Record<string, BatchNode[]> = { FG:[], SF:[], PM:[], RM:[] };
    this.batchListFiltered.forEach(b => { groups[b.stage]?.push(b); });
    return groups;
  }

  nodeColor(b: BatchNode)  { return STAGE_COLORS[b.stage] ?? '#607d8b'; }
  hasQC(b: BatchNode)      { return b.testTotal != null && b.testTotal > 0 && b.qc['pass_rate'] != null; }
  avgQC(b: BatchNode)      {
    return this.hasQC(b) ? b.qc['pass_rate'] : null;
  }
  qcLabel(b: BatchNode)    { const v = this.avgQC(b); return v == null ? 'N/A' : `${v}%`; }
  qcProgressValue(b: BatchNode) { return this.avgQC(b) ?? 0; }
  qcColor(v: number | null) {
    if (v == null) return 'var(--text-dim)';
    return v < 75 ? 'var(--fail)' : v < 88 ? 'var(--hold)' : 'var(--pass)';
  }

  qcStatusLabel(status: QcStatus): string {
    if (status === 'passed') return 'PASS';
    if (status === 'failed') return 'FAIL';
    return 'UNKNOWN';
  }

  qcStatusClass(status: QcStatus): string {
    return `qc-status-${status}`;
  }

  private mapQcRows(tests: TestResultRow[]): QcTestView[] {
    return tests.map((row, index) => {
      const testName = this.displayValue(row.TEST_NAME);
      return {
        index: index + 1,
        testName: testName === '-' ? `Test ${index + 1}` : testName,
        status: this.qcRowStatus(row),
        module: this.displayValue(row.MODULE_CATEGORY),
        type: this.displayValue(row.TEST_TYPE),
        testDate: this.formatDateTime(row.CREATED_ON),
        duration: this.formatDuration(row.STANDARD_TIME),
        arNo: this.displayValue(row.AR_NO),
        resultNo: this.displayValue(row.RESULT_NO),
        testCode: this.displayValue(row.TEST_CODE),
        criticalFlag: this.displayValue(row.Critical_Flag),
        limit: this.displayValue(row.PASS_LIMIT_DESCRIPTION),
        lsl: this.displayValue(row.LSL),
        usl: this.displayValue(row.USL),
        createdBy: this.displayValue(row.CREATED_BY),
        review: this.displayValue(row.REVIEW_COMMENT),
        investigation: this.displayValue(row.INVESTIGATION_COMMENT),
        pfSummary: this.pfSummary(row)
      };
    });
  }

  private qcRowStatus(row: TestResultRow): QcStatus {
    const pfKeys = ['MIN_PF', 'MAX_PF', 'AVG_PF', 'SD_PF', 'RSD_PF', 'READINGS1_PF', 'READINGS2_PF'];
    const values = pfKeys.map(key => String(row[key] ?? '').trim().toUpperCase());
    const hasFailure = values.includes('FAIL') || ['OOS_FLAG_INSIGHTS', 'OOS_FLAG_NC']
      .some(key => ['YES', 'Y', 'TRUE', '1'].includes(String(row[key] ?? '').trim().toUpperCase()));
    if (hasFailure) return 'failed';
    if (values.includes('PASS')) return 'passed';
    return 'unknown';
  }

  private pfSummary(row: TestResultRow): string {
    const fields: Array<[keyof TestResultRow, string]> = [
      ['MIN_PF', 'Min'],
      ['MAX_PF', 'Max'],
      ['AVG_PF', 'Avg'],
      ['SD_PF', 'SD'],
      ['RSD_PF', 'RSD'],
      ['READINGS1_PF', 'R1'],
      ['READINGS2_PF', 'R2']
    ];
    const parts = fields
      .map(([key, label]) => {
        const value = this.displayValue(row[key]);
        return value === '-' ? '' : `${label}: ${value}`;
      })
      .filter(Boolean);
    return parts.length ? parts.join(' / ') : '-';
  }

  private formatDuration(value: unknown): string {
    const display = this.displayValue(value);
    if (display === '-') return '-';
    const numeric = Number(display);
    if (Number.isFinite(numeric) && numeric > 0) return `${numeric} min`;
    return display;
  }

  private formatDateTime(value: unknown): string {
    const display = this.displayValue(value);
    if (display === '-') return '-';
    const date = new Date(display);
    if (Number.isNaN(date.getTime())) return display;
    return date.toLocaleString('en-IN', {
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    });
  }

  private displayValue(value: unknown): string {
    if (value === null || value === undefined) return '-';
    const display = String(value).trim();
    if (!display || display === '-9999') return '-';
    return display;
  }

  statusDotColor(s: string){ const m: Record<string,string> = { pass:'var(--pass)',fail:'var(--fail)',hold:'var(--hold)',pend:'var(--pend)' }; return m[s] ?? 'var(--text-dim)'; }

  nodeIds() { return Object.keys(this.BATCHES); }
  posOf(id: string) { return this.nodePositions[id] ?? { x:0, y:0 }; }

  spacer(n: number): number[] { return Array(n).fill(0); }

  /* ── Product / batch filter panels ── */
  openBatchFilter() {
    this.loadFilterData();
    this.panelLevel = 1;
    this.selectedType = null;
    this.selectedProduct = null;
  }

  private loadFilterData() {
    if (this.filterDataLoaded) return;
    this.filterDataLoaded = true;
    this.facade.getPlants().subscribe({
      next: plants => {
        this.plants = plants;
        this.loadProductsForPlant(this.selectedPlantSk);
      },
      error: () => this.loadProductsForPlant(this.selectedPlantSk)
    });
    this.facade.getProductNames(this.selectedPlantSk).subscribe({
      next: names => this.productNames = names
    });
  }

  selectedPlantName(): string {
    const p = this.plants.find(x => x.plant_sk === this.selectedPlantSk);
    return p ? p.plant_name : '';
  }

  onPlantChange() {
    this.selectedType = null;
    this.selectedProduct = null;
    this.displayedProducts = [];
    this.productBatches = [];
    this.loadProductsForPlant(this.selectedPlantSk);
    this.facade.getProductNames(this.selectedPlantSk).subscribe({
      next: names => this.productNames = names
    });
  }

  private loadProductsForPlant(plantSk: number) {
    const plant = this.plants.find(p => p.plant_sk === plantSk);
    if (plant) {
      this.totalProducts = plant.total_count;
      this.typeCards = plant.types.map(paramValue => {
        const paramName = plant.type_param_names?.[paramValue] ?? 'RM';
        const style = PARAM_NAME_STYLE[paramName] ?? PARAM_NAME_STYLE['RM'];
        return {
          id: paramValue,
          label: paramValue,
          fullLabel: style.fullLabel,
          paramName,
          icon: style.icon,
          color: style.color,
          bgColor: style.bgColor,
          count: plant.type_counts[paramValue] ?? 0,
        };
      });
    }

    this.facade.getProductTypes(plantSk).subscribe({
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

  selectType(tc: TypeCard) {
    this.selectedType = tc;
    this.selectedProduct = null;
    this.productBatches = [];
    this.productSearch = '';
    this.panelLevel = 2;
    this.applyDateFilter();
  }

  filterProductList() {
    if (!this.selectedType) return;
    const q = this.productSearch.toLowerCase();
    const base = this.productsByType[this.selectedType.id] || [];
    this.displayedProducts = q ? base.filter(p => p.toLowerCase().includes(q)) : [...base];
  }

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
      case 'quarterly': return FIXED_DATE_RANGES.quarterly;
      case 'halfyearly': return FIXED_DATE_RANGES.halfyearly;
      case 'annual': return FIXED_DATE_RANGES.annual;
      case 'custom': return { start: this.customFrom, end: this.customTo };
    }
  }

  applyDateFilter() {
    const { start, end } = this.getDateRange();
    const s = (this.datePreset === 'custom' && !start) ? undefined : start;
    const e = (this.datePreset === 'custom' && !end) ? undefined : end;

    this.productsLoading = true;
    this.facade.getProductTypesByDate(this.selectedPlantSk, s, e).subscribe({
      next: typeMap => {
        this.productsByType = {};
        for (const code of Object.keys(typeMap)) {
          const bucket = typeMap[code];
          if (!this.productsByType[bucket]) this.productsByType[bucket] = [];
          this.productsByType[bucket].push(code);
        }

        let total = 0;
        this.typeCards = this.typeCards.map(tc => {
          const count = (this.productsByType[tc.id] || []).length;
          total += count;
          return { ...tc, count };
        });
        this.totalProducts = total;
        this.productsLoading = false;

        if (this.selectedType) {
          this.productSearch = '';
          this.displayedProducts = [...(this.productsByType[this.selectedType.id] || [])];
        }

        if (this.selectedProduct) this.fetchBatches(this.selectedProduct);
      },
      error: () => { this.productsLoading = false; }
    });
  }

  selectProduct(code: string) {
    this.selectedProduct = code;
    this.panelLevel = 3;
    this.fetchBatches(code);
  }

  private fetchBatches(code: string) {
    this.productBatches = [];
    this.batchesLoading = true;
    this.batchesError = false;
    const { start, end } = this.getDateRange();
    const s = (this.datePreset === 'custom' && !start) ? undefined : start;
    const e = (this.datePreset === 'custom' && !end) ? undefined : end;
    this.facade.getBatches(code, s, e).subscribe({
      next: batches => { this.productBatches = batches; this.batchesLoading = false; },
      error: () => { this.batchesLoading = false; this.batchesError = true; }
    });
  }

  loadBatchFromFilter(summary: BatchSummary) {
    const graphId = this.graphIdForSummary(summary);
    this.liveBatchNo = graphId;
    this.router.navigate([], { queryParams: { batch: graphId }, replaceUrl: true });
    this.showSingleBatch(summary, graphId);
    this.closePanels();
  }

  private graphIdForSummary(summary: BatchSummary): string {
    return `${summary.product_code}||${summary.batch_no}`;
  }

  private showSingleBatch(summary: BatchSummary, graphId: string) {
    const statusMap: Record<string, string> = { released:'pass', rejected:'fail', quarantine:'hold', in_process:'pend' };
    this.BATCHES = {
      [graphId]: {
        id: graphId,
        name: this.productNames[summary.product_code] ?? summary.product_code,
        stage: this.stageFromFilterSelection(summary.product_code),
        qty: summary.batch_size != null ? `${summary.batch_size} kg` : '—',
        status: statusMap[summary.status] ?? 'pend',
        supplier: '—',
        exp: (summary.batch_date ?? summary.production_date ?? '').slice(0, 10) || '—',
        lot: '—',
        site: '—',
        coa: '—',
        qc: {},
        children: []
      }
    };
    this.expandedKeys = new Set<string>();
    this.expandingKeys = new Set<string>();
    this.expansionAdded = new Map();
    this.expansionLinks = new Map();
    this.currentView = 'tree';
    this.selectedId = null;
    this.detailVisible = false;
    this.rebuildColumns();
    this.initLayout();
  }

  private stageFromFilterSelection(productCode: string): string {
    const paramName = this.selectedType?.paramName;
    if (paramName === 'FG') return 'FG';
    if (paramName === 'SFG') return 'SF';
    if (paramName === 'PM') return 'PM';
    if (paramName === 'RM') return 'RM';
    if (String(productCode).startsWith('5')) return 'FG';
    if (String(productCode).startsWith('4')) return 'SF';
    return 'RM';
  }

  private collapseNodeSide(id: string, side: ExpandSide) {
    const rootKey = this.expansionKey(id, side);
    const keysToCollapse = this.getExpansionKeysToCollapse(rootKey);

    for (const key of keysToCollapse) {
      for (const link of this.expansionLinks.get(key) ?? []) this.removeVisualLink(link.from, link.to);
    }

    const nodesToRemove = new Set<string>();
    for (const key of keysToCollapse) {
      for (const node of this.expansionAdded.get(key) ?? []) nodesToRemove.add(node);
    }
    for (const node of nodesToRemove) {
      if (node !== this.liveBatchNo && !this.isNodeReferenced(node)) delete this.BATCHES[node];
    }

    const nextExpanded = new Set(this.expandedKeys);
    const nextExpanding = new Set(this.expandingKeys);
    for (const key of keysToCollapse) {
      nextExpanded.delete(key);
      nextExpanding.delete(key);
      this.expansionAdded.delete(key);
      this.expansionLinks.delete(key);
    }
    this.expandedKeys = nextExpanded;
    this.expandingKeys = nextExpanding;

    if (this.selectedId && !this.BATCHES[this.selectedId]) {
      this.selectedId = null;
      this.detailVisible = false;
    }
    this.refreshTree();
  }

  private getExpansionKeysToCollapse(rootKey: string): string[] {
    const result = new Set<string>([rootKey]);
    const queue = [rootKey];
    while (queue.length) {
      const key = queue.shift()!;
      for (const node of this.expansionAdded.get(key) ?? []) {
        for (const otherKey of this.expansionAdded.keys()) {
          if (!result.has(otherKey) && otherKey.startsWith(`${node}:`)) {
            result.add(otherKey);
            queue.push(otherKey);
          }
        }
      }
    }
    return Array.from(result);
  }

  private isNodeReferenced(id: string): boolean {
    return Object.values(this.BATCHES).some(b => b.children.includes(id) || b.id === id && b.children.length > 0);
  }

  private refreshTree() {
    this.BATCHES = { ...this.BATCHES };
    this.rebuildColumns();
    this.computeLayout();
    this.buildConnectors();
    this.updateBatchList();
    this.computeStatusBar();
  }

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

  /* ── Navigate to batch detail (CPP/CQA) ── */
  openBatchDetail(batchNo: string) {
    this.router.navigate(['/batch', this.actualBatchNo(batchNo)]);
  }

  private actualBatchNo(id: string): string {
    return id.includes('||') ? id.split('||')[1] : id;
  }

  goToDashboard() { this.router.navigate(['/']); }

  /* ── Flat list ── */
  get flatBatches() { return Object.values(this.BATCHES); }
}
