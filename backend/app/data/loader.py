"""Data access layer using DuckDB for on‑demand genealogy queries."""
import logging
from pathlib import Path
from typing import Dict, List, Optional, Set, Any
import duckdb
import pandas as pd

from app.config import BATCH_DETAIL_PATH, PARENT_CHILD_PATH, TEST_RESULT_PATH, AL_DT_PATH
from app.data.product_rules import (
    classify_product_by_code,
    get_allowed_flow_directions,
    validate_child_component,
    get_product_rule,
)
from app.models.schemas import Batch, LotStatus

# ParentChild column indices (used in several queries)
# Columns: ['ORDER_SK', 'ORDER_NO', 'PRODUCT_CODE', 'PRODUCT_TYPE',
#           'OUTPUT_BATCH_NO', 'OD_ORDER_NO', 'OD_CHILDCODE', 'OD_BATCH_NO',
#           'OD_CHILDTYPE', 'CHILD_PRODUCT_NAME', 'CHILD_PRODUCT_GROUP_DESC',
#           'REF_FG_ORDER_SK']
PC_COL_ORDER_SK = 0
PC_COL_ORDER_NO = 1              # Parent ORDER_NO
PC_COL_PRODUCT_CODE = 2          # Parent PRODUCT_CODE
PC_COL_PRODUCT_TYPE = 3          # Parent PRODUCT_TYPE
PC_COL_OUTPUT_BATCH_NO = 4       # Parent OUTPUT_BATCH_NO

PC_COL_OD_ORDER_NO = 5           # Child order number
PC_COL_OD_CHILDCODE = 6          # Child product code
PC_COL_OD_BATCH_NO = 7           # Child batch number
PC_COL_OD_CHILDTYPE = 8          # Child material type
PC_COL_CHILD_PRODUCT_NAME = 9    # Child product name/description
PC_COL_CHILD_PRODUCT_GROUP_DESC = 10

PC_COL_REF_FG_ORDER_SK = 11      # Reference FG ORDER_SK

# Configure logger for this module
logger = logging.getLogger(__name__)


class GenealogyDataLoader:
    """On-demand genealogy queries using DuckDB on Parquet files."""

    def __init__(self):
        self.conn = duckdb.connect(database=':memory:')

        # ensure files exist
        if not BATCH_DETAIL_PATH.exists():
            raise FileNotFoundError(
                f"Batch_Detail.parquet not found at {BATCH_DETAIL_PATH}")
        if not PARENT_CHILD_PATH.exists():
            raise FileNotFoundError(
                f"ParentChild.parquet not found at {PARENT_CHILD_PATH}")

        logger.info(
            f"GenealogyDataLoader initialized (on-demand) with data from {BATCH_DETAIL_PATH.parent}")

    # remaining methods ported directly from the original flat data_loader.py

    def get_batch_sk(self, batch_no: str) -> Optional[int]:
        query = f"""
        SELECT BATCH_SK
        FROM read_parquet('{BATCH_DETAIL_PATH.as_posix()}')
        WHERE BATCH_NO = ?
        LIMIT 1
        """
        result = self.conn.execute(query, [batch_no]).fetchone()
        return int(result[0]) if result else None

    def get_batch_no_from_sk(self, batch_sk: int) -> Optional[str]:
        query = f"""
        SELECT BATCH_NO
        FROM read_parquet('{BATCH_DETAIL_PATH.as_posix()}')
        WHERE BATCH_SK = ?
        LIMIT 1
        """
        result = self.conn.execute(query, [batch_sk]).fetchone()
        return result[0] if result else None

    def get_components_of_batch(self, parent_batch_no: str,
                                validate_data: bool = True) -> List[Dict[str, Any]]:
        pc = pd.read_parquet(PARENT_CHILD_PATH)
        parent_product_code = None
        parent_row = pc[pc.iloc[:, PC_COL_OUTPUT_BATCH_NO] == parent_batch_no]
        if len(parent_row) > 0:
            parent_product_code = parent_row.iloc[0, PC_COL_PRODUCT_CODE]

        filtered = pc[pc.iloc[:, PC_COL_OUTPUT_BATCH_NO] == parent_batch_no]

        components = []
        for _, row in filtered.iterrows():
            child_product_code = row.iloc[PC_COL_OD_CHILDCODE] if pd.notna(
                row.iloc[PC_COL_OD_CHILDCODE]) else None
            validation_result = {'valid': True, 'warning': None}
            if validate_data and child_product_code:
                validation_result = validate_child_component(
                    child_product_code, parent_product_code)
            child_flow = get_allowed_flow_directions(child_product_code)
            components.append({
                'child_batch_no': row.iloc[PC_COL_OD_BATCH_NO],
                'child_product_code': child_product_code,
                'category': row.iloc[PC_COL_CHILD_PRODUCT_GROUP_DESC] if pd.notna(row.iloc[PC_COL_CHILD_PRODUCT_GROUP_DESC]) else "UNKNOWN",
                'description': row.iloc[PC_COL_CHILD_PRODUCT_NAME] if pd.notna(row.iloc[PC_COL_CHILD_PRODUCT_NAME]) else None,
                'material_type': row.iloc[PC_COL_OD_CHILDTYPE] if pd.notna(row.iloc[PC_COL_OD_CHILDTYPE]) else None,
                'is_valid': validation_result['valid'],
                'validation_warning': validation_result['warning'],
                'product_type': child_flow['product_type'],
                'can_trace_upstream': child_flow['upstream'],
                'can_trace_downstream': child_flow['downstream'],
            })
        return components

    def get_parent_products_of_batch(self, child_batch_no: str) -> List[Dict[str, Any]]:
        pc = pd.read_parquet(PARENT_CHILD_PATH)
        filtered = pc[pc.iloc[:, PC_COL_OD_BATCH_NO] == child_batch_no]
        parents = []
        for _, row in filtered.iterrows():
            order_sk = row.iloc[PC_COL_ORDER_SK]
            parent_product_code = str(row.iloc[PC_COL_PRODUCT_CODE]) if pd.notna(
                row.iloc[PC_COL_PRODUCT_CODE]) else None
            is_fg, is_sfg, product_type = classify_product_by_code(
                parent_product_code)
            flow_directions = get_allowed_flow_directions(parent_product_code)
            parents.append({
                'parent_batch_no': row.iloc[PC_COL_OUTPUT_BATCH_NO],
                'parent_order_sk': int(order_sk) if pd.notna(order_sk) else None,
                'parent_product_code': parent_product_code,
                'parent_order_no': row.iloc[PC_COL_ORDER_NO] if pd.notna(row.iloc[PC_COL_ORDER_NO]) else None,
                'category': row.iloc[PC_COL_CHILD_PRODUCT_GROUP_DESC] if pd.notna(row.iloc[PC_COL_CHILD_PRODUCT_GROUP_DESC]) else "UNKNOWN",
                'material_type': row.iloc[PC_COL_PRODUCT_TYPE] if pd.notna(row.iloc[PC_COL_PRODUCT_TYPE]) else None,
                'is_fg': is_fg,
                'is_sfg': is_sfg,
                'product_type': product_type,
                'can_trace_upstream': flow_directions['upstream'],
                'can_trace_downstream': flow_directions['downstream'],
            })
        return parents

    # recursive tree builders, single-level helpers, etc. (copy from original file)
    def get_full_upstream_tree(self, batch_no: str, visited: Set[str] = None,
                               category: str = "UNKNOWN", description: str = None,
                               is_fg: bool = None, is_sfg: bool = None,
                               enforce_flow_constraints: bool = True) -> Optional[Dict]:
        if visited is None:
            visited = set()
        if batch_no in visited:
            logger.debug(f"Cycle detected: {batch_no} already visited")
            return None
        visited.add(batch_no)
        batch = self.get_batch_by_number(
            batch_no, category=category, description=description,
            is_fg=is_fg, is_sfg=is_sfg)
        if not batch:
            logger.warning(f"Batch {batch_no} not found in Batch_Detail")
            return None
        rule = get_product_rule(batch.product_code)
        flow_directions = rule["flow"]
        product_type = rule.get("type", "UNKNOWN")
        if enforce_flow_constraints and not flow_directions['upstream']:
            logger.info(
                f"Flow constraint: {batch.product_code} ({product_type}) "
                f"cannot trace upstream. Returning as leaf node."
            )
            return {
                'batch': batch,
                'category': category,
                'description': description,
                'components': [],
                'flow_constraint_info': flow_directions,
                'flow_blocked': True,
                'flow_blocked_reason': f"Raw materials ({batch.product_code}) can only trace forward/downstream"
            }
        components_data = self.get_components_of_batch(batch_no)
        if not components_data:
            return {
                'batch': batch,
                'category': category,
                'description': description,
                'components': [],
                'flow_constraint_info': flow_directions
            }
        components = []
        for comp in components_data:
            if not comp.get('is_valid', True):
                logger.warning(
                    f"Skipping invalid component: {comp.get('validation_warning')}")
                continue
            child_batch_no = comp['child_batch_no']
            child_product_code = comp.get('child_product_code')
            child_is_fg, child_is_sfg, _ = classify_product_by_code(
                child_product_code)
            is_circular_ref = child_batch_no in visited
            if is_circular_ref:
                if child_is_sfg:
                    logger.warning(
                        f"Circular reference detected for SFG {child_product_code} "
                        f"(batch {child_batch_no}). Creating product-level placeholder.")
                    product_node = self._create_product_level_node(
                        product_code=child_product_code,
                        category=comp.get('category', 'UNKNOWN'),
                        is_placeholder=True,
                        missing_batch_reason=f"Circular reference: {child_batch_no}"
                    )
                    components.append(product_node)
                else:
                    logger.debug(f"Skipping circular reference: {child_batch_no}")
                continue
            comp_tree = self.get_full_upstream_tree(
                batch_no=child_batch_no,
                visited=visited.copy(),
                category=comp['category'],
                description=comp['description'],
                is_fg=child_is_fg,
                is_sfg=child_is_sfg,
                enforce_flow_constraints=enforce_flow_constraints
            )
            if comp_tree:
                components.append(comp_tree)
        return {
            'batch': batch,
            'category': category,
            'description': description,
            'components': components
        }

    def _create_product_level_node(
        self,
        product_code: str,
        category: str = "UNKNOWN",
        is_placeholder: bool = True,
        missing_batch_reason: str = ""
    ) -> Dict[str, Any]:
        description = "Unknown Product"
        try:
            query = f"""
                SELECT CHILD_PRODUCT_NAME
                FROM read_parquet('{PARENT_CHILD_PATH.as_posix()}')
                WHERE TRIM(CAST(OD_CHILDCODE AS VARCHAR)) = '{str(product_code).strip()}'
                LIMIT 1
            """
            result = self.conn.execute(query).fetchone()
            if result and result[0]:
                description = result[0]
            else:
                description = f'Product {product_code}'
        except Exception as e:
            logger.warning(f"Could not get description for product {product_code}: {e}")
            description = f'Product {product_code}'
        is_fg, is_sfg, product_type = classify_product_by_code(product_code)
        synthetic_batch_no = f"PRODUCT_{product_code}_PLACEHOLDER"
        batch_dict = {
            'output_batch_no': synthetic_batch_no,
            'product_code': product_code,
            'category': category,
            'description': description,
            'is_finished_good': is_fg,
            'is_semi_finished': is_sfg,
            'product_type': product_type,
            'status': 'in_process',
            'is_placeholder': is_placeholder,
            'missing_batch_reason': missing_batch_reason,
            'batch_size': 0,
            'manufacturer': None,
            'production_date': None,
            'batch_date': None,
            'order_no': '',
            'test_total': None,
            'test_passed': None,
            'test_failed': None,
            'test_pass_rate': None,
            'can_trace_upstream': True if is_sfg else False,
            'can_trace_downstream': True if is_sfg else False,
        }
        return {
            'batch': batch_dict,
            'category': category,
            'description': description,
            'components': [],
        }

    def get_single_level_upstream(self, batch_no: str,
                                  enforce_flow_constraints: bool = True) -> Dict:
        batch = self.get_batch_by_number(batch_no)
        if not batch:
            return {'batch': None, 'components': [], 'flow_allowed': False}
        flow_directions = get_allowed_flow_directions(batch.product_code)
        if enforce_flow_constraints and not flow_directions['upstream']:
            return {
                'batch': batch,
                'components': [],
                'flow_allowed': False,
                'flow_constraint_info': flow_directions,
                'flow_blocked_reason': f"Raw materials ({batch.product_code}) can only trace forward/downstream"
            }
        components_data = self.get_components_of_batch(batch_no)
        if not components_data:
            return {
                'batch': batch,
                'components': [],
                'flow_allowed': True,
                'flow_constraint_info': flow_directions
            }
        components = []
        for comp in components_data:
            if not comp.get('is_valid', True):
                continue
            child_product_code = comp.get('child_product_code')
            child_is_fg, child_is_sfg, _ = classify_product_by_code(
                child_product_code)
            comp_batch = self.get_batch_by_number(
                comp['child_batch_no'],
                category=comp['category'],
                description=comp['description'],
                is_fg=child_is_fg,
                is_sfg=child_is_sfg
            )
            if comp_batch:
                components.append({
                    'batch': comp_batch,
                    'category': comp['category'],
                    'description': comp['description'],
                    'product_type': comp.get('product_type'),
                    'can_trace_upstream': comp.get('can_trace_upstream'),
                    'can_trace_downstream': comp.get('can_trace_downstream')
                })
        return {
            'batch': batch,
            'components': components,
            'flow_allowed': True,
            'flow_constraint_info': flow_directions
        }

    def get_single_level_downstream(self, batch_no: str,
                                    enforce_flow_constraints: bool = True) -> Dict:
        batch = self.get_batch_by_number(batch_no)
        if not batch:
            return {'batch': None, 'products': [], 'flow_allowed': False}
        flow_directions = get_allowed_flow_directions(batch.product_code)
        if enforce_flow_constraints and not flow_directions['downstream']:
            return {
                'batch': batch,
                'products': [],
                'flow_allowed': False,
                'flow_constraint_info': flow_directions,
                'flow_blocked_reason': f"Finished Goods ({batch.product_code}) can only trace backward/upstream"
            }
        parents_data = self.get_parent_products_of_batch(batch_no)
        products = []
        for parent in parents_data:
            parent_batch_no = parent['parent_batch_no']
            if parent_batch_no:
                parent_batch = self.get_batch_by_number(
                    parent_batch_no,
                    category=parent['category'],
                    is_fg=parent['is_fg'],
                    is_sfg=parent['is_sfg']
                )
                if parent_batch:
                    products.append({
                        'batch': parent_batch,
                        'category': parent['category'],
                        'is_fg': parent['is_fg'],
                        'is_sfg': parent['is_sfg'],
                        'product_type': parent.get('product_type'),
                        'can_trace_upstream': parent.get('can_trace_upstream'),
                        'can_trace_downstream': parent.get('can_trace_downstream')
                    })
        return {
            'batch': batch,
            'products': products,
            'flow_allowed': True,
            'flow_constraint_info': flow_directions
        }

    def get_full_downstream_tree(self, batch_no: str, visited: Set[str] = None,
                                 category: str = "UNKNOWN", description: str = None,
                                 is_fg: bool = None, is_sfg: bool = None,
                                 enforce_flow_constraints: bool = True) -> Optional[Dict]:
        if visited is None:
            visited = set()
        if batch_no in visited:
            logger.debug(f"Cycle detected: {batch_no} already visited")
            return None
        visited.add(batch_no)
        batch = self.get_batch_by_number(
            batch_no, category=category, description=description,
            is_fg=is_fg, is_sfg=is_sfg)
        if not batch:
            logger.warning(f"Batch {batch_no} not found in Batch_Detail")
            return None
        rule = get_product_rule(batch.product_code)
        flow_directions = rule["flow"]
        product_type = rule.get("type", "UNKNOWN")
        if enforce_flow_constraints and not flow_directions['downstream']:
            logger.info(
                f"Flow constraint: {batch.product_code} ({product_type}) "
                f"cannot trace downstream. Returning as leaf node."
            )
            return {
                'batch': batch,
                'category': category,
                'description': description,
                'products': [],
                'flow_constraint_info': flow_directions,
                'flow_blocked': True,
                'flow_blocked_reason': f"Finished Goods ({batch.product_code}) can only trace backward/upstream"
            }
        parents_data = self.get_parent_products_of_batch(batch_no)
        if not parents_data:
            return {
                'batch': batch,
                'category': category,
                'description': description,
                'products': [],
                'flow_constraint_info': flow_directions
            }
        products = []
        for parent in parents_data:
            parent_batch_no = parent['parent_batch_no']
            if parent_batch_no:
                prod_tree = self.get_full_downstream_tree(
                    batch_no=parent_batch_no,
                    visited=visited.copy(),
                    category=parent['category'],
                    description=None,
                    is_fg=parent['is_fg'],
                    is_sfg=parent['is_sfg'],
                    enforce_flow_constraints=enforce_flow_constraints
                )
                if prod_tree:
                    prod_tree['is_fg'] = parent['is_fg']
                    prod_tree['is_sfg'] = parent['is_sfg']
                    prod_tree['product_type'] = parent['product_type']
                    products.append(prod_tree)
        return {
            'batch': batch,
            'category': category,
            'description': description,
            'products': products,
            'flow_constraint_info': flow_directions
        }

    def get_available_categories(self) -> List[str]:
        pc = pd.read_parquet(PARENT_CHILD_PATH)
        categories = pc.iloc[:,
                             PC_COL_CHILD_PRODUCT_GROUP_DESC].dropna().unique()
        return sorted([str(cat) for cat in categories if cat])

    def get_product_codes(self) -> List[str]:
        query = f"""
        SELECT DISTINCT CAST(PRODUCT_CODE AS VARCHAR) as PRODUCT_CODE
        FROM read_parquet('{BATCH_DETAIL_PATH.as_posix()}')
        WHERE PRODUCT_CODE IS NOT NULL
        ORDER BY PRODUCT_CODE
        """
        results = self.conn.execute(query).fetchall()
        return [r[0] for r in results]

    def get_unique_manufacturers(self) -> List[str]:
        query = f"""
        SELECT DISTINCT CAST(VENDOR_NAME AS VARCHAR) as VENDOR_NAME
        FROM read_parquet('{BATCH_DETAIL_PATH.as_posix()}')
        WHERE VENDOR_NAME IS NOT NULL
          AND VENDOR_NAME != ''
          AND VENDOR_NAME != 'NULL'
        ORDER BY VENDOR_NAME
        """
        results = self.conn.execute(query).fetchall()
        return [r[0] for r in results]

    def get_batches_for_product(self, product_code: str,
                                start_date: str = None,
                                end_date: str = None) -> List[Dict]:
        query = f"""
        SELECT BATCH_NO, PRODUCT_CODE, MANUFACTURING_DATE, LOT_QUANTITY, LOT_STATUS
        FROM read_parquet('{BATCH_DETAIL_PATH.as_posix()}')
        WHERE CAST(PRODUCT_CODE AS VARCHAR) = ?
        """
        params = [str(product_code)]

        if start_date:
            query += " AND MANUFACTURING_DATE >= ?"
            params.append(start_date)
        if end_date:
            query += " AND MANUFACTURING_DATE <= ?"
            params.append(end_date)

        query += " ORDER BY MANUFACTURING_DATE DESC"

        results = self.conn.execute(query, params).fetchall()
        batches = []
        for r in results:
            batch_no, prod_code, mfg_date, qty, _status = r
            batches.append({
                'batch_no': batch_no,
                'product_code': str(prod_code),
                'production_date': pd.to_datetime(mfg_date).isoformat() if mfg_date else None,
                'batch_date': pd.to_datetime(mfg_date).isoformat() if mfg_date else None,
                'batch_size': float(qty) if qty else 0.0,
                'status': 'released'
            })
        return batches

    def has_upstream(self, batch_no: str) -> bool:
        pc = pd.read_parquet(PARENT_CHILD_PATH)
        return len(pc[pc.iloc[:, PC_COL_OUTPUT_BATCH_NO] == batch_no]) > 0

    def has_downstream(self, batch_no: str) -> bool:
        pc = pd.read_parquet(PARENT_CHILD_PATH)
        return len(pc[pc.iloc[:, PC_COL_OD_BATCH_NO] == batch_no]) > 0

    def get_batch_category(self, batch_no: str) -> str:
        pc = pd.read_parquet(PARENT_CHILD_PATH)
        as_child = pc[pc.iloc[:, PC_COL_OD_BATCH_NO] == batch_no]
        if len(as_child) > 0:
            cat = as_child.iloc[0, PC_COL_CHILD_PRODUCT_GROUP_DESC]
            if pd.notna(cat):
                return str(cat)
        as_parent = pc[pc.iloc[:, PC_COL_OUTPUT_BATCH_NO] == batch_no]
        if len(as_parent) > 0:
            cat = as_parent.iloc[0, PC_COL_CHILD_PRODUCT_GROUP_DESC]
            if pd.notna(cat):
                return str(cat)
        return "UNKNOWN"

    def get_test_results_for_batches(self, batch_nos: list) -> Dict[str, Dict]:
        """Get test results for multiple batches in one query."""
        if not batch_nos:
            return {}

        if not TEST_RESULT_PATH.exists():
            logger.warning(
                f"TestResult.parquet not found at {TEST_RESULT_PATH}")
            return {batch_no: {
                'total_tests': 0,
                'passed_tests': 0,
                'failed_tests': 0,
                'pass_rate': 0.0,
                'tests': [],
                'error': 'Test result data not available'
            } for batch_no in batch_nos}

        try:
            placeholders = ','.join(['?' for _ in batch_nos])
            query = f"""
            SELECT *
            FROM read_parquet('{TEST_RESULT_PATH.as_posix()}')
            WHERE BATCH_NO IN ({placeholders})
            """
            cursor = self.conn.execute(query, batch_nos)
            results = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]

            batch_results = {}
            for row in results:
                row_dict = dict(zip(columns, row))
                bno = row_dict.get('BATCH_NO')
                if not bno:
                    continue
                if bno not in batch_results:
                    batch_results[bno] = {'tests': [], 'passed': 0, 'failed': 0}
                batch_results[bno]['tests'].append(row_dict)
                status_val = None
                for col in ['STATUS', 'RESULT', 'TEST_RESULT', 'PASS_FAIL', 'VERDICT']:
                    if col in row_dict:
                        status_val = str(row_dict[col]).upper() if row_dict[col] else None
                        break
                if status_val:
                    if status_val in ['PASS', 'PASSED', 'OK', 'CONFORM', 'COMPLIANT', '1', 'Y', 'YES']:
                        batch_results[bno]['passed'] += 1
                    elif status_val in ['FAIL', 'FAILED', 'NOK', 'NON-CONFORM', 'NON-COMPLIANT', '0', 'N', 'NO']:
                        batch_results[bno]['failed'] += 1

            result_dict = {}
            for batch_no in batch_nos:
                if batch_no in batch_results:
                    data = batch_results[batch_no]
                    total = len(data['tests'])
                    passed = data['passed']
                    failed = data['failed']
                    pass_rate = (passed / total * 100) if total > 0 else 0.0
                    result_dict[batch_no] = {
                        'total_tests': total,
                        'passed_tests': passed,
                        'failed_tests': failed,
                        'pass_rate': round(pass_rate, 1),
                        'tests': data['tests']
                    }
                else:
                    result_dict[batch_no] = {
                        'total_tests': 0,
                        'passed_tests': 0,
                        'failed_tests': 0,
                        'pass_rate': 0.0,
                        'tests': []
                    }
            return result_dict
        except Exception as e:
            logger.error(f"Error querying test results for batches: {e}")
            return {batch_no: {
                'total_tests': 0,
                'passed_tests': 0,
                'failed_tests': 0,
                'pass_rate': 0.0,
                'tests': [],
                'error': str(e)
            } for batch_no in batch_nos}

    def get_test_results_for_batch(self, batch_no: str) -> Dict:
        """Get test results and quality summary for a single batch."""
        if not TEST_RESULT_PATH.exists():
            logger.warning(
                f"TestResult.parquet not found at {TEST_RESULT_PATH}")
            return {
                'total_tests': 0,
                'passed_tests': 0,
                'failed_tests': 0,
                'pass_rate': 0.0,
                'tests': [],
                'error': 'Test result data not available'
            }
        try:
            query = f"""
            SELECT *
            FROM read_parquet('{TEST_RESULT_PATH.as_posix()}')
            WHERE BATCH_NO = ?
            LIMIT 100
            """
            cursor = self.conn.execute(query, [batch_no])
            results = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]
            tests = []
            passed = 0
            failed = 0
            for row in results:
                row_dict = dict(zip(columns, row))
                tests.append(row_dict)
                status_val = None
                for col in ['STATUS', 'RESULT', 'TEST_RESULT', 'PASS_FAIL', 'VERDICT']:
                    if col in row_dict:
                        status_val = str(row_dict[col]).upper() if row_dict[col] else None
                        break
                if status_val:
                    if status_val in ['PASS', 'PASSED', 'OK', 'CONFORM', 'COMPLIANT', '1', 'Y', 'YES']:
                        passed += 1
                    elif status_val in ['FAIL', 'FAILED', 'NOK', 'NON-CONFORM', 'NON-COMPLIANT', '0', 'N', 'NO']:
                        failed += 1
            total = len(tests)
            pass_rate = (passed / total * 100) if total > 0 else 0.0
            return {
                'total_tests': total,
                'passed_tests': passed,
                'failed_tests': failed,
                'pass_rate': round(pass_rate, 1),
                'tests': tests
            }
        except Exception as e:
            logger.error(f"Error querying test results for {batch_no}: {e}")
            return {
                'total_tests': 0,
                'passed_tests': 0,
                'failed_tests': 0,
                'pass_rate': 0.0,
                'tests': [],
                'error': str(e)
            }

    def get_batch_analytics(self, batch_no: str) -> Dict:
        """Return analytics for a batch (components, quality, supply chain)."""
        batch = self.get_batch_by_number(batch_no)
        if not batch:
            return {'error': f'Batch {batch_no} not found'}
        components_data = self.get_components_of_batch(batch_no)
        component_count = len(components_data)
        category_breakdown = {}
        manufacturers = set()
        for comp in components_data:
            cat = comp.get('category', 'Unknown')
            category_breakdown[cat] = category_breakdown.get(cat, 0) + 1
            if comp.get('batch'):
                mfr = comp['batch'].manufacturer
                if mfr:
                    manufacturers.add(mfr)
        downstream_data = self.get_parent_products_of_batch(batch_no)
        downstream_count = len(downstream_data)
        test_results = self.get_test_results_for_batch(batch_no)
        return {
            'batch_no': batch_no,
            'product_code': batch.product_code,
            'category': batch.category,
            'status': batch.status,
            'is_fg': batch.is_finished_good,
            'is_sfg': batch.is_semi_finished,
            'component_count': component_count,
            'category_breakdown': category_breakdown,
            'downstream_product_count': downstream_count,
            'unique_manufacturers': list(manufacturers),
            'manufacturer_count': len(manufacturers),
            'single_source_risk': len(manufacturers) == 1 and component_count > 0,
            'quality': {
                'total_tests': test_results['total_tests'],
                'passed_tests': test_results['passed_tests'],
                'failed_tests': test_results['failed_tests'],
                'pass_rate': test_results['pass_rate'],
                'has_failures': test_results['failed_tests'] > 0
            },
            'production_date': batch.production_date,
            'batch_size': batch.batch_size,
        }

    def get_batch_cpp_data(self, batch_no: str) -> Optional[Dict]:
        """Load CPP (Critical Process Parameters) data for a batch from A&L-DT.xlsx."""
        if not AL_DT_PATH.exists():
            logger.warning(f"A&L-DT.xlsx not found at {AL_DT_PATH}")
            return None
        try:
            df = pd.read_excel(AL_DT_PATH, sheet_name='CPP', header=None)
        except Exception as e:
            logger.error(f"Failed to read A&L-DT.xlsx: {e}")
            return None

        # Batch start rows: col 1 has a numeric Sr.No
        def _is_sr_no(val):
            if pd.isna(val):
                return False
            try:
                float(val)
                return True
            except (ValueError, TypeError):
                return False

        # Detect data start dynamically: first row where col 1 is a numeric Sr.No
        data_start = next(
            (i for i in range(len(df)) if _is_sr_no(df.iloc[i, 1])),
            None
        )
        if data_start is None:
            logger.warning("CPP sheet: could not find any batch data rows")
            return None

        data = df.iloc[data_start:].reset_index(drop=True)
        batch_start_indices = [i for i in range(len(data)) if _is_sr_no(data.iloc[i, 1])]

        # Normalize batch_no to plain integer string for comparison
        def _norm(val):
            if pd.isna(val):
                return ''
            try:
                return str(int(float(val)))
            except (ValueError, TypeError):
                return str(val).strip()

        target_idx = None
        for idx in batch_start_indices:
            if _norm(data.iloc[idx, 2]) == str(batch_no).strip():
                target_idx = idx
                break

        if target_idx is None:
            return None

        # Determine block end
        next_starts = [i for i in batch_start_indices if i > target_idx]
        end_idx = next_starts[0] if next_starts else len(data)
        block = data.iloc[target_idx:end_idx]
        first = block.iloc[0]

        def _float(val):
            try:
                return float(val) if pd.notna(val) else None
            except (ValueError, TypeError):
                return None

        def _str(val):
            return str(val).strip() if pd.notna(val) else None

        # Product temperature readings (col 5) — many rows per batch
        temp_readings = [_float(v) for v in block.iloc[:, 5] if _float(v) is not None]
        product_temperature = {
            'min': round(min(temp_readings), 2) if temp_readings else None,
            'max': round(max(temp_readings), 2) if temp_readings else None,
            'avg': round(sum(temp_readings) / len(temp_readings), 2) if temp_readings else None,
            'readings': temp_readings,
        }

        # Uniformity of Weight (cols 8-12)
        uow = {
            'min_wt':  [_float(v) for v in block.iloc[:, 8]  if _float(v) is not None],
            'min_pct': [_float(v) for v in block.iloc[:, 9]  if _float(v) is not None],
            'max_wt':  [_float(v) for v in block.iloc[:, 10] if _float(v) is not None],
            'max_pct': [_float(v) for v in block.iloc[:, 11] if _float(v) is not None],
            'avg_wt':  [_float(v) for v in block.iloc[:, 12] if _float(v) is not None],
        }

        # Hardness readings (cols 13-22)
        hardness = [_float(block.iloc[r, c])
                    for r in range(len(block))
                    for c in range(13, 23)
                    if _float(block.iloc[r, c]) is not None]

        # Speed / compression force readings (cols 23-25)
        speed         = [_float(v) for v in block.iloc[:, 23] if _float(v) is not None]
        pre_comp      = [_float(v) for v in block.iloc[:, 24] if _float(v) is not None]
        main_comp     = [_float(v) for v in block.iloc[:, 25] if _float(v) is not None]

        return {
            'batch_no': str(batch_no),
            'bmr_document_no': _str(first.iloc[3]),
            'final_impeller_load_kw 10 ± 5 Kw': _float(first.iloc[4]),
            'product_temperature NMT 50': product_temperature,
            'drying_time_min': _float(first.iloc[6]),
            'lod_percent [1.5% w/w to 2.5%w/w]': _float(first.iloc[7]),
            'uniformity_of_weight [275.500mg to 304.500mg]': uow,
            'hardness_readings 60N ± 30N ': hardness,
            'hardness_avg': round(sum(hardness) / len(hardness), 2) if hardness else None,
            'speed_rpm [05 to 30RPM] ': speed,
            'pre_compression_force_kn  [0.5 to 4.0 KN]': pre_comp,
            'main_compression_force_kn [2.0 to 5 KN] ': main_comp,
            'yield_blending_pct 96.0% to 100.0%': _float(first.iloc[26]),
            'yield_compression_pct 91.0 to 100.0%': _float(first.iloc[27]),
            'yield_inspection_pct 90.0 to 100.0%': _float(first.iloc[28]),
            'remarks': _str(first.iloc[29]),
        }

    def get_batch_cqa_data(self, batch_no: str) -> Optional[Dict]:
        """Load CQA (Critical Quality Attributes) data for a batch from A&L-DT.xlsx (CQA sheet).

        Column layout (0-indexed):
          0  – (blank)
          1  – Sr. No.
          2  – Batch Number
          3  – In-process Lubricated Blend: Assay Artemether [95.0%–105.0%]
          4  – In-process Lubricated Blend: Assay Lumefantrine [95.0%–105.0%]
          5  – In-process Lubricated Blend: LOD [1.5%–4%]
          6  – Assay Artemether [95.0%–105.0%]
          7  – Assay Lumefantrine [95.0%–105.0%]
          8  – LOD [NMT 4%]
          9  – Dissolution Artemether 1 hr Min (NLT 45% Q)
          10 – Dissolution Artemether 1 hr Max
          11 – Dissolution Artemether 1 hr Avg
          12 – Dissolution Artemether 3 hr Min (NLT 70% Q)
          13 – Dissolution Artemether 3 hr Max
          14 – Dissolution Artemether 3 hr Avg
          15 – Dissolution Lumefantrine Min (NLT 70% Q)
          16 – Dissolution Lumefantrine Max
          17 – Dissolution Lumefantrine Avg
          18 – Related Substances: 2,7-Dichloro-4-Oxyranyl fluoranyl [NMT 0.2%]
          19 – Related Substances: 2,7-Dichloro-alpha-9H methanol fluoranyl [NMT 0.2%]
          20 – Related Substances: Any individual impurity [NMT 0.2%]
          21 – Related Substances: Total impurities [NMT 1.0%]
        """
        if not AL_DT_PATH.exists():
            logger.warning(f"A&L-DT.xlsx not found at {AL_DT_PATH}")
            return None
        try:
            df = pd.read_excel(AL_DT_PATH, sheet_name='CQA', header=None)
        except Exception as e:
            logger.error(f"Failed to read CQA sheet from A&L-DT.xlsx: {e}")
            return None

        def _is_sr_no(val):
            if pd.isna(val):
                return False
            try:
                float(val)
                return True
            except (ValueError, TypeError):
                return False

        # Find first data row (where col 1 is a numeric Sr.No)
        data_start = next(
            (i for i in range(len(df)) if _is_sr_no(df.iloc[i, 1])),
            None
        )
        if data_start is None:
            logger.warning("CQA sheet: could not find any data rows")
            return None

        data = df.iloc[data_start:].reset_index(drop=True)

        def _norm(val):
            if pd.isna(val):
                return ''
            try:
                return str(int(float(val)))
            except (ValueError, TypeError):
                return str(val).strip()

        def _float(val):
            try:
                return float(val) if pd.notna(val) else None
            except (ValueError, TypeError):
                return None

        def _str(val):
            return str(val).strip() if pd.notna(val) else None

        # Each batch is a single row — find the matching row
        target_row = None
        for i in range(len(data)):
            if _norm(data.iloc[i, 2]) == str(batch_no).strip():
                target_row = data.iloc[i]
                break

        if target_row is None:
            return None

        return {
            'batch_no': str(batch_no),
            # In-process lubricated blend
            'inprocess_blend': {
                'assay_artemether_pct [95.0% to 105.0%]': _float(target_row.iloc[3]),
                'assay_lumefantrine_pct [95.0% to 105.0%]': _float(target_row.iloc[4]),
                'lod_pct [1.5% to 4%]': _float(target_row.iloc[5]),
            },
            # Finished product assay
            'assay': {
                'artemether_pct [95.0% to 105.0%]': _float(target_row.iloc[6]),
                'lumefantrine_pct [95.0% to 105.0%]': _float(target_row.iloc[7]),
            },
            'lod_pct [NMT 4%]': _float(target_row.iloc[8]),
            # Dissolution
            'dissolution': {
                'artemether_1hr [NLT 45% Q]': {
                    'min': _float(target_row.iloc[9]),
                    'max': _float(target_row.iloc[10]),
                    'avg': _float(target_row.iloc[11]),
                },
                'artemether_3hr [NLT 70% Q]': {
                    'min': _float(target_row.iloc[12]),
                    'max': _float(target_row.iloc[13]),
                    'avg': _float(target_row.iloc[14]),
                },
                'lumefantrine [NLT 70% Q]': {
                    'min': _float(target_row.iloc[15]),
                    'max': _float(target_row.iloc[16]),
                    'avg': _float(target_row.iloc[17]),
                },
            },
            # Related substances by HPLC
            'related_substances_hplc': {
                '2_7_dichloro_4_oxyranyl_fluoranyl [NMT 0.2%]': _str(target_row.iloc[18]),
                '2_7_dichloro_alpha_9H_methanol_fluoranyl [NMT 0.2%]': _str(target_row.iloc[19]),
                'any_individual_impurity [NMT 0.2%]': _float(target_row.iloc[20]),
                'total_impurities [NMT 1.0%]': _float(target_row.iloc[21]),
            },
        }

    def get_batch_by_number(self, batch_no: str, category: str = "UNKNOWN",
                            description: str = None,
                            is_fg: bool = None, is_sfg: bool = None) -> Optional[Batch]:
        query = f"""
        SELECT BATCH_NO, BATCH_SK, ORDER_NO, PRODUCT_CODE,
               MANUFACTURING_DATE, LOT_QUANTITY, VENDOR_NAME, LOT_STATUS
        FROM read_parquet('{BATCH_DETAIL_PATH.as_posix()}')
        WHERE BATCH_NO = ?
        LIMIT 1
        """
        result = self.conn.execute(query, [batch_no]).fetchone()
        if not result:
            return None
        batch_no_val, _batch_sk, order_no, product_code, mfg_date, qty, mfr_code, _status = result

        # normalize types
        batch_no_val = str(batch_no_val) if batch_no_val is not None else None
        if order_no is not None:
            if isinstance(order_no, float):
                order_no = str(int(order_no))
            else:
                order_no = str(order_no)
        product_code = str(product_code) if product_code is not None else None
        if order_no == 'SYSTEM':
            order_no = f"ORD-{batch_no_val}"
        if mfr_code == 'NULL':
            mfr_code = None

        rule = get_product_rule(product_code)
        if not rule:
            raise ValueError(f"Invalid rule for product_code={product_code}")

        if is_fg is not None or is_sfg is not None:
            rule = rule.copy()
            rule["is_finished_good"] = bool(is_fg)
            rule["is_semi_finished"] = bool(is_sfg)

        flow = rule.get("flow", {"upstream": False, "downstream": False})

        return Batch(
            order_no=str(int(order_no)) if isinstance(order_no, float)
                    else (str(order_no) if order_no is not None else None),
            product_code=str(product_code) if product_code is not None else None,
            output_batch_no=str(batch_no_val) if batch_no_val is not None else None,
            category=category,
            description=description,
            is_finished_good=rule["is_finished_good"],
            is_semi_finished=rule["is_semi_finished"],
            batch_size=float(qty) if qty else 0.0,
            manufacturer=mfr_code,
            production_date=pd.to_datetime(mfg_date) if mfg_date else None,
            batch_date=pd.to_datetime(mfg_date) if mfg_date else None,
            status=LotStatus.RELEASED,
            product_type=rule["type"],
            can_trace_upstream=flow["upstream"],
            can_trace_downstream=flow["downstream"]
        )

