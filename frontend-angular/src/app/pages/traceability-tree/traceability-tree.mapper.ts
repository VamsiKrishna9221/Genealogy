import {
  BackendBatch,
  BatchSummary,
  GenealogyNode,
  TestResultRow,
} from '../../core/models/batch.model';

export interface BatchNode {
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

export type QcStatus = 'passed' | 'failed' | 'unknown';

export interface QcTestView {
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

const STATUS_MAP: Record<string, string> = {
  released: 'pass',
  rejected: 'fail',
  quarantine: 'hold',
  in_process: 'pend',
};

export function computeStage(b: BackendBatch): string {
  if (b.product_type === 'FG') return 'FG';
  if (b.product_type === 'SFG') return 'SF';
  if (b.product_type === 'PACKING_MATERIAL') return 'PM';
  if (b.product_type === 'RAW_MATERIAL') return 'RM';
  return 'RM';
}

export function batchNodeFromGraphNode(node: GenealogyNode, idOverride?: string): BatchNode {
  const id = idOverride ?? node.id;
  const b = (node.data['batch'] ?? {}) as BackendBatch;
  const qc: Record<string, number> = {};
  const hasTests = (b.test_total ?? 0) > 0;
  if (hasTests && b.test_pass_rate != null) qc['pass_rate'] = Math.round(b.test_pass_rate);

  return {
    id,
    name: b.description ?? b.product_code ?? id,
    stage: computeStage(b),
    qty: b.batch_size != null ? `${b.batch_size} kg` : '-',
    status: STATUS_MAP[b.status] ?? 'pend',
    supplier: b.manufacturer ?? 'Internal',
    exp: b.batch_date ? b.batch_date.slice(0, 10) : '-',
    lot: b.order_no ?? '-',
    site: b.category ?? '-',
    coa: '-',
    qc,
    testTotal: hasTests ? b.test_total : undefined,
    testPassed: hasTests ? b.test_passed : undefined,
    testFailed: hasTests ? b.test_failed : undefined,
    children: [],
  };
}

export function batchNodeFromSummary(
  summary: BatchSummary,
  graphId: string,
  productName: string,
  stage: string,
): BatchNode {
  return {
    id: graphId,
    name: productName,
    stage,
    qty: summary.batch_size != null ? `${summary.batch_size} kg` : '-',
    status: STATUS_MAP[summary.status] ?? 'pend',
    supplier: '-',
    exp: (summary.batch_date ?? summary.production_date ?? '').slice(0, 10) || '-',
    lot: '-',
    site: '-',
    coa: '-',
    qc: {},
    children: [],
  };
}

export function stageFromProductSelection(productCode: string, paramName?: string): string {
  if (paramName === 'FG') return 'FG';
  if (paramName === 'SFG') return 'SF';
  if (paramName === 'PM') return 'PM';
  if (paramName === 'RM') return 'RM';
  if (String(productCode).startsWith('5')) return 'FG';
  if (String(productCode).startsWith('4')) return 'SF';
  return 'RM';
}

export function mapQcRows(tests: TestResultRow[]): QcTestView[] {
  return tests.map((row, index) => {
    const testName = displayValue(row.TEST_NAME);
    return {
      index: index + 1,
      testName: testName === '-' ? `Test ${index + 1}` : testName,
      status: qcRowStatus(row),
      module: displayValue(row.MODULE_CATEGORY),
      type: displayValue(row.TEST_TYPE),
      testDate: formatDateTime(row.CREATED_ON),
      duration: formatDuration(row.STANDARD_TIME),
      arNo: displayValue(row.AR_NO),
      resultNo: displayValue(row.RESULT_NO),
      testCode: displayValue(row.TEST_CODE),
      criticalFlag: displayValue(row.Critical_Flag),
      limit: displayValue(row.PASS_LIMIT_DESCRIPTION),
      lsl: displayValue(row.LSL),
      usl: displayValue(row.USL),
      createdBy: displayValue(row.CREATED_BY),
      review: displayValue(row.REVIEW_COMMENT),
      investigation: displayValue(row.INVESTIGATION_COMMENT),
      pfSummary: pfSummary(row),
    };
  });
}

function qcRowStatus(row: TestResultRow): QcStatus {
  const pfKeys = ['MIN_PF', 'MAX_PF', 'AVG_PF', 'SD_PF', 'RSD_PF', 'READINGS1_PF', 'READINGS2_PF'];
  const values = pfKeys.map(key => String(row[key] ?? '').trim().toUpperCase());
  const hasFailure = values.includes('FAIL') || ['OOS_FLAG_INSIGHTS', 'OOS_FLAG_NC']
    .some(key => ['YES', 'Y', 'TRUE', '1'].includes(String(row[key] ?? '').trim().toUpperCase()));
  if (hasFailure) return 'failed';
  if (values.includes('PASS')) return 'passed';
  return 'unknown';
}

function pfSummary(row: TestResultRow): string {
  const fields: Array<[keyof TestResultRow, string]> = [
    ['MIN_PF', 'Min'],
    ['MAX_PF', 'Max'],
    ['AVG_PF', 'Avg'],
    ['SD_PF', 'SD'],
    ['RSD_PF', 'RSD'],
    ['READINGS1_PF', 'R1'],
    ['READINGS2_PF', 'R2'],
  ];
  const parts = fields
    .map(([key, label]) => {
      const value = displayValue(row[key]);
      return value === '-' ? '' : `${label}: ${value}`;
    })
    .filter(Boolean);
  return parts.length ? parts.join(' / ') : '-';
}

function formatDuration(value: unknown): string {
  const display = displayValue(value);
  if (display === '-') return '-';
  const numeric = Number(display);
  if (Number.isFinite(numeric) && numeric > 0) return `${numeric} min`;
  return display;
}

function formatDateTime(value: unknown): string {
  const display = displayValue(value);
  if (display === '-') return '-';
  const date = new Date(display);
  if (Number.isNaN(date.getTime())) return display;
  return date.toLocaleString('en-IN', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function displayValue(value: unknown): string {
  if (value === null || value === undefined) return '-';
  const display = String(value).trim();
  if (!display || display === '-9999') return '-';
  return display;
}
