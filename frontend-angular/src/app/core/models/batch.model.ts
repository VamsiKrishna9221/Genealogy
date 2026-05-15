export interface BatchSummary {
  batch_no: string;
  product_code: string;
  production_date: string;
  batch_date: string;
  status: string;
  batch_size: number;
}

export interface BatchMetrics {
  batch_no: string;
  production_date: string;
  batch_date: string;
  status: string;
  test_pass_rate: number;
  tests_passed: number;
  tests_failed: number;
  tests_total: number;
  lot_size: number;
  deviations: number;
  capas: number;
  recalls: number;
  change_controls: number;
}

export interface AggregateStats {
  avg_pass_rate: number;
  total_deviations: number;
  total_capas: number;
  total_recalls: number;
  total_change_controls: number;
  batches_with_issues: number;
}

export interface DashboardData {
  product_code: string;
  total_batches: number;
  page: number;
  page_size: number;
  total_pages: number;
  batches: BatchMetrics[];
  aggregate_stats: AggregateStats;
}

export interface GenealogyNode {
  id: string;
  type: string;
  position: { x: number; y: number };
  data: Record<string, unknown>;
}

export interface GenealogyEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  data?: Record<string, unknown>;
}

export interface GenealogyGraph {
  nodes: GenealogyNode[];
  edges: GenealogyEdge[];
}

export interface CppData {
  batch_no: string;
  bmr_document_no?: string;
  final_impeller_load_kw?: number;
  product_temperature?: { min: number; max: number; avg: number; readings: number[] };
  drying_time_min?: number;
  lod_percent?: number;
  uniformity_of_weight?: { min_wt: number[]; min_pct: number[]; max_wt: number[]; max_pct: number[]; avg_wt: number[] };
  hardness_readings?: number[];
  hardness_avg?: number;
  speed_rpm?: number[];
  pre_compression_force_kn?: number[];
  main_compression_force_kn?: number[];
  yield_blending_pct?: number;
  yield_compression_pct?: number;
  yield_inspection_pct?: number;
  remarks?: string;
}

export interface CqaData {
  batch_no: string;
  inprocess_blend?: { assay_artemether_pct?: number; assay_lumefantrine_pct?: number; lod_pct?: number };
  assay?: { artemether_pct?: number; lumefantrine_pct?: number };
  lod_pct?: number;
  dissolution?: {
    artemether_1hr?: { min: number; max: number; avg: number };
    artemether_3hr?: { min: number; max: number; avg: number };
    lumefantrine?: { min: number; max: number; avg: number };
  };
  related_substances_hplc?: Record<string, number>;
}

/* ── Plant ── */
export interface Plant {
  plant_sk: number;
  plant_name: string;
  types: string[];                       // SAP param_values e.g. ['FERT','HALB','ROH','VERP']
  type_counts: Record<string, number>;   // param_value → count e.g. {FERT: 2622, ...}
  type_param_names: Record<string, string>; // param_value → param_name e.g. {FERT: 'FG', ...}
  total_count: number;                   // sum of all type counts
}

/* ── Batch data from backend GenealogyNode ── */
export interface BackendBatch {
  output_batch_no: string;
  product_code: string;
  order_no: string;
  category: string;
  description?: string;
  is_finished_good: boolean;
  is_semi_finished: boolean;
  product_type: 'FG' | 'SFG' | 'RAW_MATERIAL' | 'PACKING_MATERIAL' | 'CB' | 'UNKNOWN';
  batch_size: number;
  manufacturer?: string;
  production_date?: string;
  batch_date?: string;
  status: 'released' | 'rejected' | 'quarantine' | 'in_process';
  test_total?: number;
  test_passed?: number;
  test_failed?: number;
  test_pass_rate?: number;
}

/* ── Expand Node ── */
export interface ExpandNodeRequest {
  batch_no: string;
  direction: 'upstream' | 'downstream' | 'both';
  current_nodes: string[];
}

export interface ExpandNodeResponse {
  nodes: GenealogyNode[];
  edges: GenealogyEdge[];
}

/* ── Trace results ── */
export interface TraceResult {
  batches: string[];
  edges: string[];
}

/* ── Genealogy Analytics ── */
export interface GenealogyAnalytics {
  batch_no: string;
  total_batches: number;
  total_components: number;
  category_summary: Record<string, number>;
  manufacturer_summary: Record<string, number>;
  quality_summary: {
    total_tests: number;
    passed_tests: number;
    failed_tests: number;
    pass_rate: number;
  };
  supply_chain: {
    unique_manufacturers: number;
    single_source_categories: string[];
  };
}

/* ── Static reference data ─────────────────────────────────────── */
export const STAGE_COLORS: Record<string, string> = {
  FG: '#0b8043', SF: '#ff8f00', PM: '#6a1b9a', RM: '#d32f2f'
};

export const STAGE_NAMES: Record<string, string> = {
  FG: 'Finished Good', SF: 'Semifinished', PM: 'Pack Material', RM: 'Raw Material'
};

export const STATUS_LABEL: Record<string, string> = {
  pass: 'PASS', fail: 'FAIL', hold: 'HOLD', pend: 'PEND', passed: 'PASS', failed: 'FAIL'
};

export interface TestResultRow {
  [key: string]: unknown;
  RESULT_NO?: number | string | null;
  RESULT_CODE?: number | string | null;
  AR_NO?: string | null;
  MODULE_CATEGORY?: string | null;
  TEST_NAME?: string | null;
  TEST_TYPE?: string | null;
  TEST_CODE?: string | null;
  Critical_Flag?: string | null;
  CREATED_ON?: string | null;
  MFG_DATE?: string | null;
  EXP_DATE?: string | null;
  STANDARD_TIME?: number | string | null;
  PASS_LIMIT_DESCRIPTION?: string | null;
  LSL?: number | string | null;
  USL?: number | string | null;
  MIN_PF?: string | null;
  MAX_PF?: string | null;
  AVG_PF?: string | null;
  SD_PF?: string | null;
  RSD_PF?: string | null;
  READINGS1_PF?: string | null;
  READINGS2_PF?: string | null;
  OOS_FLAG_INSIGHTS?: string | null;
  OOS_FLAG_NC?: string | null;
  CREATED_BY?: string | null;
  REVIEW_COMMENT?: string | null;
  INVESTIGATION_COMMENT?: string | null;
}

export interface TestResultSummary {
  total_tests: number;
  passed_tests: number;
  failed_tests: number;
  pass_rate: number;
  tests: TestResultRow[];
  error?: string;
}

export interface VendorBatch {
  product_code: string;
  product_name: string;
  product_type: string;
  category: string;
  batch_count: number;
  total_qty: number;
  latest_date: string;
}

export interface VendorClient {
  name: string;
  article_count: number;
}

export interface RawArticle {
  [key: string]: unknown;
  id?: number;
  clients?: string[];
  source?: string | null;
  publisher?: string | null;
  title?: string | null;
  url?: string | null;
  published?: string | null;
  published_at?: string | null;
  snippet?: string | null;
  category?: string | null;
  relevance_score?: number | null;
  processing_status?: string | null;
}

export interface BatchTrendsData {
  cpp: {
    batches: string[];
    yield_blending: (number | null)[];
    yield_compression: (number | null)[];
    yield_inspection: (number | null)[];
    lod_percent: (number | null)[];
    drying_time_min: (number | null)[];
    final_impeller_load_kw: (number | null)[];
    product_temp_avg: (number | null)[];
  };
  cqa: {
    batches: string[];
    assay_artemether: (number | null)[];
    assay_lumefantrine: (number | null)[];
    lod_pct: (number | null)[];
    dissolution_art_1hr_avg: (number | null)[];
    dissolution_art_3hr_avg: (number | null)[];
    dissolution_lumef_avg: (number | null)[];
    blend_assay_artemether: (number | null)[];
    blend_assay_lumefantrine: (number | null)[];
  };
  cma_artemether: {
    sr_numbers: string[];
    assay: (number | null)[];
    lod: (number | null)[];
    d10: (number | null)[];
    d50: (number | null)[];
    d90: (number | null)[];
  };
  cma_lumefantrine: {
    sr_numbers: string[];
    assay: (number | null)[];
    lod: (number | null)[];
    d10: (number | null)[];
    d50: (number | null)[];
    d90: (number | null)[];
  };
}

export const MFR_COLORS = [
  '#0037D3','#0b8043','#ff8f00','#6a1b9a','#d32f2f',
  '#1e88e5','#00838f','#e91e63','#546e7a','#795548','#f57c00','#2e7d32'
];

export const STATIC_PRODUCTS = [
  { id:'PRD-00441', name:'Amoxicillin 500mg Tablet',    category:'Antibiotics',      sku:'AMX-500-TAB', status:'Active',       batches:14 },
  { id:'PRD-00288', name:'Paracetamol 500mg Tablet',    category:'Analgesics',       sku:'PCM-500-TAB', status:'Active',       batches:22 },
  { id:'PRD-00319', name:'Ibuprofen 400mg Film Coat',   category:'Analgesics',       sku:'IBU-400-FC',  status:'Active',       batches:18 },
  { id:'PRD-00102', name:'Metformin 500mg Tablet',      category:'Antidiabetics',    sku:'MET-500-TAB', status:'Active',       batches:11 },
  { id:'PRD-00537', name:'Atorvastatin 10mg Tablet',    category:'Cardiovascular',   sku:'ATV-010-TAB', status:'Active',       batches:9  },
  { id:'PRD-00614', name:'Omeprazole 20mg Capsule',     category:'Gastrointestinal', sku:'OMP-020-CAP', status:'Active',       batches:16 },
  { id:'PRD-00729', name:'Azithromycin 500mg Tablet',   category:'Antibiotics',      sku:'AZI-500-TAB', status:'Discontinued', batches:0  },
  { id:'PRD-00805', name:'Losartan 50mg Tablet',        category:'Cardiovascular',   sku:'LST-050-TAB', status:'Active',       batches:13 },
  { id:'PRD-00153', name:'Cetirizine 10mg Tablet',      category:'Antihistamines',   sku:'CTZ-010-TAB', status:'Active',       batches:7  },
  { id:'PRD-00503', name:'Ciprofloxacin 500mg Tablet',  category:'Antibiotics',      sku:'CIP-500-TAB', status:'Active',       batches:11 },
];
