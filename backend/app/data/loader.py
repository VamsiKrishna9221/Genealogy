"""Data access layer using DuckDB for on‑demand genealogy queries."""
import logging
from pathlib import Path
from typing import Dict, List, Optional, Set, Any
import duckdb
import pandas as pd

from app.config import PLANT_MATERIAL_LOOKUP, get_data_paths_for_plant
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


def _norm_product_code(value: Any) -> str:
    """Normalize product codes that may arrive as ints/floats/strings."""
    try:
        return str(int(float(value)))
    except (ValueError, TypeError):
        return str(value).strip()


class GenealogyDataLoader:
    """On-demand genealogy queries using DuckDB on Parquet files."""

    def __init__(self, plant_sk: int):
        self.plant_sk = plant_sk
        paths = get_data_paths_for_plant(plant_sk)

        batch_detail_path = paths["batch_detail"]
        parent_child_path = paths["parent_child"]
        test_result_path  = paths["test_result"]
        self._al_dt_path  = paths["al_dt"]
        product_list_path = paths["product_list"]
        self._test_result_path = test_result_path
        qams_path = batch_detail_path.parent / "QAMS.parquet"
        self._qams_path = qams_path

        self.conn = duckdb.connect(database=':memory:')

        # ensure required files exist
        if not batch_detail_path.exists():
            raise FileNotFoundError(
                f"Batch_Detail.parquet not found at {batch_detail_path}")
        if not parent_child_path.exists():
            raise FileNotFoundError(
                f"ParentChild.parquet not found at {parent_child_path}")

        # Load Parquet files into in-memory DuckDB tables once at startup.
        # All queries reference these table names — zero disk I/O per request.
        self.conn.execute(
            f"CREATE TABLE batch_detail AS SELECT * FROM read_parquet('{batch_detail_path.as_posix()}')"
        )
        self.conn.execute(
            f"CREATE TABLE parent_child AS SELECT * FROM read_parquet('{parent_child_path.as_posix()}')"
        )
        self.conn.execute(
            f"CREATE TABLE product_list AS SELECT * FROM read_parquet('{product_list_path.as_posix()}')"
        )
        if test_result_path.is_file():
            self.conn.execute(
                f"CREATE TABLE test_result AS SELECT * FROM read_parquet('{test_result_path.as_posix()}')"
            )
            self._has_test_result_table = True
        else:
            self._has_test_result_table = False

        if qams_path.is_file():
            self.conn.execute(
                f"CREATE TABLE qams AS SELECT * FROM read_parquet('{qams_path.as_posix()}')"
            )
            self._has_qams_table = True
        else:
            self._has_qams_table = False

        # Cache for expensive classification queries — computed once at startup.
        self._product_types_cache: Optional[Dict[str, str]] = None

        logger.info(
            f"GenealogyDataLoader initialized — plant_sk={plant_sk}, "
            f"tables loaded from {batch_detail_path.parent}"
        )

    # remaining methods ported directly from the original flat data_loader.py

    def get_batch_sk(self, batch_no: str) -> Optional[int]:
        query = "SELECT BATCH_SK FROM batch_detail WHERE BATCH_NO = ? LIMIT 1"
        result = self.conn.execute(query, [batch_no]).fetchone()
        return int(result[0]) if result else None

    def get_batch_no_from_sk(self, batch_sk: int) -> Optional[str]:
        query = "SELECT BATCH_NO FROM batch_detail WHERE BATCH_SK = ? LIMIT 1"
        result = self.conn.execute(query, [batch_sk]).fetchone()
        return result[0] if result else None

    def get_components_of_batch(self, parent_batch_no: str,
                                parent_product_code: str = None,
                                validate_data: bool = True) -> List[Dict[str, Any]]:
        # Push the batch_no filter into SQL — only load matching rows into pandas
        all_matching = self.conn.execute(
            "SELECT * FROM parent_child WHERE OUTPUT_BATCH_NO = ?", [parent_batch_no]
        ).df()

        # Infer parent_product_code from data when not provided
        if parent_product_code is None and len(all_matching) > 0:
            raw = all_matching.iloc[0, PC_COL_PRODUCT_CODE]
            if pd.notna(raw):
                try:
                    parent_product_code = str(int(float(raw)))
                except (ValueError, TypeError):
                    parent_product_code = str(raw).strip()

        # Filter by product_code to prevent multi-level bleed when different
        # materials share the same OUTPUT_BATCH_NO (e.g. FG and HALB)
        if parent_product_code is not None:
            def _norm(v):
                try:
                    return str(int(float(v)))
                except (ValueError, TypeError):
                    return str(v).strip()
            norm_parent = _norm(parent_product_code)
            filtered = all_matching[
                all_matching.iloc[:, PC_COL_PRODUCT_CODE].apply(_norm) == norm_parent
            ]
        else:
            filtered = all_matching

        components = []
        for _, row in filtered.iterrows():
            child_product_code = row.iloc[PC_COL_OD_CHILDCODE] if pd.notna(
                row.iloc[PC_COL_OD_CHILDCODE]) else None
            child_material_type = row.iloc[PC_COL_OD_CHILDTYPE] if pd.notna(
                row.iloc[PC_COL_OD_CHILDTYPE]) else None
            validation_result = {'valid': True, 'warning': None}
            if validate_data and child_product_code:
                validation_result = validate_child_component(
                    child_product_code,
                    parent_product_code,
                    child_material_type=child_material_type,
                    plant_sk=self.plant_sk)
            child_flow = get_allowed_flow_directions(child_product_code,
                                                     material_type=child_material_type,
                                                     plant_sk=self.plant_sk)
            components.append({
                'child_batch_no': row.iloc[PC_COL_OD_BATCH_NO],
                'child_product_code': child_product_code,
                'category': row.iloc[PC_COL_CHILD_PRODUCT_GROUP_DESC] if pd.notna(row.iloc[PC_COL_CHILD_PRODUCT_GROUP_DESC]) else "UNKNOWN",
                'description': row.iloc[PC_COL_CHILD_PRODUCT_NAME] if pd.notna(row.iloc[PC_COL_CHILD_PRODUCT_NAME]) else None,
                'material_type': child_material_type,
                'is_valid': validation_result['valid'],
                'validation_warning': validation_result['warning'],
                'product_type': child_flow['product_type'],
                'can_trace_upstream': child_flow['upstream'],
                'can_trace_downstream': child_flow['downstream'],
            })
        return components

    def get_parent_products_of_batch(
        self,
        child_batch_no: str,
        child_product_code: str = None,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM parent_child WHERE OD_BATCH_NO = ?"
        params: List[Any] = [child_batch_no]
        if child_product_code:
            query += " AND TRIM(CAST(OD_CHILDCODE AS VARCHAR)) = ?"
            params.append(_norm_product_code(child_product_code))
        filtered = self.conn.execute(query, params).df()
        parents = []
        for _, row in filtered.iterrows():
            order_sk = row.iloc[PC_COL_ORDER_SK]
            parent_product_code = str(row.iloc[PC_COL_PRODUCT_CODE]) if pd.notna(
                row.iloc[PC_COL_PRODUCT_CODE]) else None
            parent_material_type = str(row.iloc[PC_COL_PRODUCT_TYPE]) if pd.notna(
                row.iloc[PC_COL_PRODUCT_TYPE]) else None
            is_fg, is_sfg, product_type = classify_product_by_code(
                parent_product_code, material_type=parent_material_type, plant_sk=self.plant_sk)
            flow_directions = get_allowed_flow_directions(parent_product_code,
                                                          material_type=parent_material_type,
                                                          plant_sk=self.plant_sk)
            parents.append({
                'parent_batch_no': row.iloc[PC_COL_OUTPUT_BATCH_NO],
                'parent_order_sk': int(order_sk) if pd.notna(order_sk) else None,
                'parent_product_code': parent_product_code,
                'parent_order_no': row.iloc[PC_COL_ORDER_NO] if pd.notna(row.iloc[PC_COL_ORDER_NO]) else None,
                'category': row.iloc[PC_COL_CHILD_PRODUCT_GROUP_DESC] if pd.notna(row.iloc[PC_COL_CHILD_PRODUCT_GROUP_DESC]) else "UNKNOWN",
                'material_type': parent_material_type,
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
            child_material_type = comp.get('material_type')
            child_is_fg, child_is_sfg, _ = classify_product_by_code(
                child_product_code, material_type=child_material_type)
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
                FROM parent_child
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
                                  parent_product_code: str = None,
                                  enforce_flow_constraints: bool = True) -> Dict:
        batch = self.get_batch_by_number(batch_no, product_code=parent_product_code)
        if not batch:
            return {'batch': None, 'components': [], 'flow_allowed': False}
        # Use provided product_code (e.g. for compound IDs) or fall back to batch's own code
        effective_product_code = parent_product_code or batch.product_code
        flow_directions = {
            'upstream': batch.can_trace_upstream,
            'downstream': batch.can_trace_downstream,
            'product_type': batch.product_type,
        }
        if enforce_flow_constraints and not flow_directions['upstream']:
            return {
                'batch': batch,
                'components': [],
                'flow_allowed': False,
                'flow_constraint_info': flow_directions,
                'flow_blocked_reason': f"Raw materials ({effective_product_code}) can only trace forward/downstream"
            }
        components_data = self.get_components_of_batch(batch_no, parent_product_code=effective_product_code)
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
            child_material_type = comp.get('material_type')
            child_is_fg, child_is_sfg, _ = classify_product_by_code(
                child_product_code, material_type=child_material_type, plant_sk=self.plant_sk)
            comp_batch = self.get_batch_by_number(
                comp['child_batch_no'],
                category=comp['category'],
                description=comp['description'],
                product_code=child_product_code,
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
                    'can_trace_downstream': comp.get('can_trace_downstream'),
                    # Preserve the original child_product_code from ParentChild (may differ
                    # from comp_batch.product_code when batch_no is shared across materials)
                    'original_product_code': comp.get('child_product_code'),
                })
        return {
            'batch': batch,
            'components': components,
            'flow_allowed': True,
            'flow_constraint_info': flow_directions
        }

    def get_single_level_downstream(self, batch_no: str,
                                    child_product_code: str = None,
                                    enforce_flow_constraints: bool = True) -> Dict:
        batch = self.get_batch_by_number(batch_no, product_code=child_product_code)
        if not batch:
            return {'batch': None, 'products': [], 'flow_allowed': False}
        effective_product_code = child_product_code or batch.product_code
        flow_directions = {
            'upstream': batch.can_trace_upstream,
            'downstream': batch.can_trace_downstream,
            'product_type': batch.product_type,
        }
        if enforce_flow_constraints and not flow_directions['downstream']:
            return {
                'batch': batch,
                'products': [],
                'flow_allowed': False,
                'flow_constraint_info': flow_directions,
                'flow_blocked_reason': f"Finished Goods ({effective_product_code}) can only trace backward/upstream"
            }
        parents_data = self.get_parent_products_of_batch(batch_no, child_product_code=effective_product_code)
        products = []
        for parent in parents_data:
            parent_batch_no = parent['parent_batch_no']
            if parent_batch_no:
                parent_batch = self.get_batch_by_number(
                    parent_batch_no,
                    category=parent['category'],
                    product_code=parent['parent_product_code'],
                    is_fg=parent['is_fg'],
                    is_sfg=parent['is_sfg']
                )
                if parent_batch:
                    products.append({
                        'batch': parent_batch,
                        'category': parent['category'],
                        'original_product_code': parent.get('parent_product_code'),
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
        results = self.conn.execute(
            "SELECT DISTINCT CHILD_PRODUCT_GROUP_DESC FROM parent_child "
            "WHERE CHILD_PRODUCT_GROUP_DESC IS NOT NULL"
        ).fetchall()
        return sorted([str(r[0]) for r in results if r[0]])

    def get_product_codes(self) -> List[str]:
        query = """
        SELECT DISTINCT CAST(PRODUCT_CODE AS VARCHAR) as PRODUCT_CODE
        FROM product_list
        WHERE PRODUCT_CODE IS NOT NULL
        ORDER BY PRODUCT_CODE
        """
        results = self.conn.execute(query).fetchall()
        return [r[0] for r in results]

    def get_product_names(self) -> Dict[str, str]:
        """Return a map of product_code -> product_name from the product master list."""
        query = """
        SELECT DISTINCT
            CAST(PRODUCT_CODE AS VARCHAR) as code,
            FIRST(PRODUCT_NAME) as name
        FROM product_list
        WHERE PRODUCT_CODE IS NOT NULL AND PRODUCT_NAME IS NOT NULL
        GROUP BY PRODUCT_CODE
        ORDER BY PRODUCT_CODE
        """
        results = self.conn.execute(query).fetchall()
        return {str(r[0]).strip(): str(r[1]).strip() for r in results if r[0] and r[1]}

    def get_product_types(self) -> Dict[str, str]:
        """Return {product_code: param_value} for all products (unfiltered).

        Result is cached after the first call (data never changes at runtime).
        """
        if self._product_types_cache is not None:
            return self._product_types_cache
        query = """
        SELECT PRODUCT_CODE AS code,
               TRIM(PRODUCT_TYPE) AS mat_type
        FROM product_list
        WHERE PRODUCT_CODE IS NOT NULL
          AND PRODUCT_TYPE  IS NOT NULL
          AND TRIM(PRODUCT_TYPE) != ''
        ORDER BY PRODUCT_CODE
        """
        results = self.conn.execute(query).fetchall()
        out = {}
        for code_raw, mat_type in results:
            code = str(code_raw).strip() if code_raw else None
            if not code:
                continue
            out[code] = str(mat_type).strip().upper() if mat_type else "UNKNOWN"
        self._product_types_cache = out
        return out

    def get_product_types_by_date(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, str]:
        """Return {product_code: param_value} restricted to products that have
        at least one batch with MANUFACTURING_DATE in [start_date, end_date].

        When both dates are None the full product set (from batch_detail) is
        returned — same universe as the unfiltered endpoint but limited to
        products that actually appear in batch_detail.
        """
        query = """
        SELECT DISTINCT
            CAST(bd.PRODUCT_CODE AS VARCHAR) AS code,
            TRIM(pl.PRODUCT_TYPE)            AS mat_type
        FROM batch_detail bd
        LEFT JOIN product_list pl
               ON bd.ERP_PRODUCT_SK = pl.ERP_PRODUCT_SK
        WHERE bd.PRODUCT_CODE IS NOT NULL
          AND pl.PRODUCT_TYPE  IS NOT NULL
          AND TRIM(pl.PRODUCT_TYPE) != ''
        """
        params: list = []
        if start_date:
            query += " AND bd.MANUFACTURING_DATE >= ?"
            params.append(start_date)
        if end_date:
            query += " AND bd.MANUFACTURING_DATE <= ?"
            params.append(end_date)

        results = self.conn.execute(query, params).fetchall()
        out: Dict[str, str] = {}
        for code_raw, mat_type in results:
            code = str(code_raw).strip() if code_raw else None
            if not code:
                continue
            out[code] = str(mat_type).strip().upper() if mat_type else "UNKNOWN"
        return out

    def get_vendor_batches(self, vendor_name: str) -> List[Dict]:
        """Return one row per distinct material (RM/PM) supplied by a vendor.

        Aggregates all batches for each product_code into:
          batch_count, total_qty, latest_date.
        """
        query = """
        SELECT
            CAST(bd.PRODUCT_CODE AS VARCHAR)  AS product_code,
            MAX(pl.PRODUCT_NAME)              AS product_name,
            MAX(TRIM(pl.PRODUCT_TYPE))        AS material_type,
            MAX(pl.PRODUCT_GRP_DESC)          AS category,
            COUNT(bd.BATCH_NO)                AS batch_count,
            SUM(bd.LOT_QUANTITY)              AS total_qty,
            MAX(bd.MANUFACTURING_DATE)        AS latest_date
        FROM batch_detail bd
        LEFT JOIN product_list pl ON bd.ERP_PRODUCT_SK = pl.ERP_PRODUCT_SK
        WHERE bd.VENDOR_NAME = ?
          AND bd.BATCH_NO    IS NOT NULL
          AND bd.PRODUCT_CODE IS NOT NULL
        GROUP BY bd.PRODUCT_CODE
        ORDER BY MAX(bd.MANUFACTURING_DATE) DESC NULLS LAST
        """
        rows = self.conn.execute(query, [vendor_name]).fetchall()
        out = []
        for row in rows:
            prod_code, prod_name, mat_type, grp_desc, batch_count, total_qty, latest_date = row
            _, _, product_type = classify_product_by_code(
                prod_code, material_type=mat_type, plant_sk=self.plant_sk)
            if product_type not in ("RAW_MATERIAL", "PACKING_MATERIAL"):
                continue
            out.append({
                "product_code": prod_code,
                "product_name": prod_name or "",
                "product_type": product_type,
                "category":     grp_desc or "",
                "batch_count":  int(batch_count) if batch_count else 0,
                "total_qty":    float(total_qty) if total_qty else 0.0,
                "latest_date":  str(latest_date)[:10] if latest_date else "",
            })
        return out

    def get_unique_manufacturers(self) -> List[str]:
        query = """
        SELECT DISTINCT CAST(VENDOR_NAME AS VARCHAR) as VENDOR_NAME
        FROM batch_detail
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
        query = """
        SELECT BATCH_NO, PRODUCT_CODE, MANUFACTURING_DATE, LOT_QUANTITY, LOT_STATUS
        FROM batch_detail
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
        result = self.conn.execute(
            "SELECT 1 FROM parent_child WHERE OUTPUT_BATCH_NO = ? LIMIT 1", [batch_no]
        ).fetchone()
        return result is not None

    def has_downstream(self, batch_no: str) -> bool:
        result = self.conn.execute(
            "SELECT 1 FROM parent_child WHERE OD_BATCH_NO = ? LIMIT 1", [batch_no]
        ).fetchone()
        return result is not None

    def get_batch_category(self, batch_no: str) -> str:
        # Prefer category from child-role rows (more specific)
        result = self.conn.execute(
            "SELECT CHILD_PRODUCT_GROUP_DESC FROM parent_child "
            "WHERE OD_BATCH_NO = ? AND CHILD_PRODUCT_GROUP_DESC IS NOT NULL LIMIT 1",
            [batch_no]
        ).fetchone()
        if result and result[0]:
            return str(result[0])
        result = self.conn.execute(
            "SELECT CHILD_PRODUCT_GROUP_DESC FROM parent_child "
            "WHERE OUTPUT_BATCH_NO = ? AND CHILD_PRODUCT_GROUP_DESC IS NOT NULL LIMIT 1",
            [batch_no]
        ).fetchone()
        if result and result[0]:
            return str(result[0])
        return "UNKNOWN"

    def _actual_batch_no(self, batch_no: str) -> str:
        return str(batch_no).split('||', 1)[1] if batch_no and '||' in str(batch_no) else str(batch_no)

    def _test_row_status(self, row: Dict) -> Optional[str]:
        fail_values = {'FAIL', 'FAILED', 'NOK', 'NON-CONFORM', 'NON-COMPLIANT', 'REJECTED', 'N', 'NO'}
        pass_values = {'PASS', 'PASSED', 'OK', 'CONFORM', 'COMPLIANT', 'Y', 'YES'}

        for col in ['FINAL_RESULT', 'STATUS', 'RESULT', 'TEST_RESULT', 'PASS_FAIL', 'VERDICT']:
            value = row.get(col)
            if value is None:
                continue
            status = str(value).strip().upper()
            if status in fail_values:
                return 'failed'
            if status in pass_values:
                return 'passed'

        for col in ['MIN_PF', 'MAX_PF', 'AVG_PF', 'SD_PF', 'RSD_PF', 'READINGS1_PF', 'READINGS2_PF']:
            value = row.get(col)
            if value is None:
                continue
            status = str(value).strip().upper()
            if status in fail_values:
                return 'failed'

        has_pass = False
        for col in ['MIN_PF', 'MAX_PF', 'AVG_PF', 'SD_PF', 'RSD_PF', 'READINGS1_PF', 'READINGS2_PF']:
            value = row.get(col)
            if value is None:
                continue
            status = str(value).strip().upper()
            if status in pass_values:
                has_pass = True

        for col in ['OOS_FLAG_INSIGHTS', 'OOS_FLAG_NC']:
            value = row.get(col)
            if value is not None and str(value).strip().upper() in {'YES', 'Y', 'TRUE', '1'}:
                return 'failed'

        return 'passed' if has_pass else None

    def _summarize_test_rows(self, tests: List[Dict]) -> Dict:
        passed = 0
        failed = 0
        for row in tests:
            status = self._test_row_status(row)
            if status == 'passed':
                passed += 1
            elif status == 'failed':
                failed += 1
        total = passed + failed
        pass_rate = (passed / total * 100) if total > 0 else 0.0
        return {
            'total_tests': total,
            'passed_tests': passed,
            'failed_tests': failed,
            'pass_rate': round(pass_rate, 1),
            'tests': tests
        }

    def get_qams_issue_counts_for_batches(self, batch_nos: list) -> Dict[str, Dict[str, int]]:
        """Return real QAMS issue counts for batches.

        DEV -> deviations, CAPA/CAPA_NO -> capas, CC -> change_controls.
        Recalls are kept at 0 unless a recall-like issue category exists.
        """
        empty = {
            'deviations': 0,
            'capas': 0,
            'recalls': 0,
            'change_controls': 0,
        }
        if not batch_nos:
            return {}
        if not self._has_qams_table:
            return {batch_no: empty.copy() for batch_no in batch_nos}

        query_batch_nos = [self._actual_batch_no(batch_no) for batch_no in batch_nos]
        placeholders = ','.join(['?' for _ in query_batch_nos])
        query = f"""
        SELECT BATCH_NO, ISSUE_CATEGORY, CAPA_NO
        FROM qams
        WHERE BATCH_NO IN ({placeholders})
          AND (PLANT_SK IS NULL OR PLANT_SK = ?)
        """
        rows = self.conn.execute(query, [*query_batch_nos, self.plant_sk]).fetchall()
        by_batch: Dict[str, Dict[str, int]] = {batch_no: empty.copy() for batch_no in batch_nos}
        actual_to_requested: Dict[str, List[str]] = {}
        for requested in batch_nos:
            actual_to_requested.setdefault(self._actual_batch_no(requested), []).append(requested)

        for actual_batch_no, category, capa_no in rows:
            category_key = str(category or '').strip().upper()
            for requested in actual_to_requested.get(str(actual_batch_no), []):
                counts = by_batch[requested]
                if category_key == 'DEV':
                    counts['deviations'] += 1
                if category_key == 'CC':
                    counts['change_controls'] += 1
                if category_key == 'CAPA' or (capa_no is not None and str(capa_no).strip()):
                    counts['capas'] += 1
                if category_key in {'RECALL', 'REC'}:
                    counts['recalls'] += 1
        return by_batch

    def get_test_results_for_batches(self, batch_nos: list) -> Dict[str, Dict]:
        """Get test results for multiple batches in one query."""
        if not batch_nos:
            return {}

        if not self._has_test_result_table:
            logger.warning(
                f"Test result parquet not found at {self._test_result_path}")
            return {batch_no: {
                'total_tests': 0,
                'passed_tests': 0,
                'failed_tests': 0,
                'pass_rate': 0.0,
                'tests': [],
                'error': 'Test result data not available'
            } for batch_no in batch_nos}

        try:
            query_batch_nos = [self._actual_batch_no(batch_no) for batch_no in batch_nos]
            placeholders = ','.join(['?' for _ in query_batch_nos])
            query = f"""
            SELECT *
            FROM test_result
            WHERE BATCH_NO IN ({placeholders})
            """
            cursor = self.conn.execute(query, query_batch_nos)
            results = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]

            batch_results = {}
            for row in results:
                row_dict = dict(zip(columns, row))
                bno = row_dict.get('BATCH_NO')
                if not bno:
                    continue
                batch_results.setdefault(str(bno), []).append(row_dict)

            result_dict = {}
            for batch_no in batch_nos:
                actual_batch_no = self._actual_batch_no(batch_no)
                if actual_batch_no in batch_results:
                    result_dict[batch_no] = self._summarize_test_rows(batch_results[actual_batch_no])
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
        if not self._has_test_result_table:
            logger.warning(
                f"Test result parquet not found at {self._test_result_path}")
            return {
                'total_tests': 0,
                'passed_tests': 0,
                'failed_tests': 0,
                'pass_rate': 0.0,
                'tests': [],
                'error': 'Test result data not available'
            }
        try:
            query = """
            SELECT *
            FROM test_result
            WHERE BATCH_NO = ?
            """
            cursor = self.conn.execute(query, [self._actual_batch_no(batch_no)])
            results = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]
            tests = []
            for row in results:
                row_dict = dict(zip(columns, row))
                tests.append(row_dict)
            return self._summarize_test_rows(tests)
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
        if not self._al_dt_path.exists():
            logger.warning(f"A&L-DT.xlsx not found at {self._al_dt_path}")
            return None
        try:
            df = pd.read_excel(self._al_dt_path, sheet_name='CPP', header=None)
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
            'final_impeller_load_kw': _float(first.iloc[4]),
            'product_temperature': product_temperature,
            'drying_time_min': _float(first.iloc[6]),
            'lod_percent': _float(first.iloc[7]),
            'uniformity_of_weight': uow,
            'hardness_readings': hardness,
            'hardness_avg': round(sum(hardness) / len(hardness), 2) if hardness else None,
            'speed_rpm': speed,
            'pre_compression_force_kn': pre_comp,
            'main_compression_force_kn': main_comp,
            'yield_blending_pct': _float(first.iloc[26]),
            'yield_compression_pct': _float(first.iloc[27]),
            'yield_inspection_pct': _float(first.iloc[28]),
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
        if not self._al_dt_path.exists():
            logger.warning(f"A&L-DT.xlsx not found at {self._al_dt_path}")
            return None
        try:
            df = pd.read_excel(self._al_dt_path, sheet_name='CQA', header=None)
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
                'assay_artemether_pct': _float(target_row.iloc[3]),
                'assay_lumefantrine_pct': _float(target_row.iloc[4]),
                'lod_pct': _float(target_row.iloc[5]),
            },
            # Finished product assay
            'assay': {
                'artemether_pct': _float(target_row.iloc[6]),
                'lumefantrine_pct': _float(target_row.iloc[7]),
            },
            'lod_pct': _float(target_row.iloc[8]),
            # Dissolution
            'dissolution': {
                'artemether_1hr': {
                    'min': _float(target_row.iloc[9]),
                    'max': _float(target_row.iloc[10]),
                    'avg': _float(target_row.iloc[11]),
                },
                'artemether_3hr': {
                    'min': _float(target_row.iloc[12]),
                    'max': _float(target_row.iloc[13]),
                    'avg': _float(target_row.iloc[14]),
                },
                'lumefantrine': {
                    'min': _float(target_row.iloc[15]),
                    'max': _float(target_row.iloc[16]),
                    'avg': _float(target_row.iloc[17]),
                },
            },
            # Related substances by HPLC
            'related_substances_hplc': {
                '2_7_dichloro_4_oxyranyl': _str(target_row.iloc[18]),
                '2_7_dichloro_9H_methanol': _str(target_row.iloc[19]),
                'any_individual_impurity': _float(target_row.iloc[20]),
                'total_impurities': _float(target_row.iloc[21]),
            },
        }

    def get_all_trends_data(self) -> Optional[Dict]:
        """Load trend data across all batches from all sheets of A&L-DT.xlsx."""
        if not self._al_dt_path.exists():
            logger.warning(f"A&L-DT.xlsx not found at {self._al_dt_path}")
            return None

        def _float(val):
            try:
                return float(val) if pd.notna(val) else None
            except (ValueError, TypeError):
                return None

        def _str(val):
            return str(val).strip() if pd.notna(val) else None

        def _is_sr_no(val):
            if pd.isna(val):
                return False
            try:
                float(val)
                return True
            except (ValueError, TypeError):
                return False

        result = {}

        # ── CPP sheet ──
        try:
            df_cpp = pd.read_excel(self._al_dt_path, sheet_name='CPP', header=None)
            data_start = next((i for i in range(len(df_cpp)) if _is_sr_no(df_cpp.iloc[i, 1])), None)
            if data_start is not None:
                data = df_cpp.iloc[data_start:].reset_index(drop=True)
                batch_starts = [i for i in range(len(data)) if _is_sr_no(data.iloc[i, 1])]
                cpp_batches, cpp_yield_b, cpp_yield_c, cpp_yield_i = [], [], [], []
                cpp_lod, cpp_drying, cpp_impeller, cpp_temp_avg = [], [], [], []
                for idx in batch_starts:
                    next_s = [i for i in batch_starts if i > idx]
                    end = next_s[0] if next_s else len(data)
                    block = data.iloc[idx:end]
                    first = block.iloc[0]
                    batch_no = _str(first.iloc[2])
                    if not batch_no:
                        continue
                    try:
                        batch_no = str(int(float(batch_no)))
                    except Exception:
                        pass
                    cpp_batches.append(batch_no)
                    cpp_yield_b.append(_float(first.iloc[26]))
                    cpp_yield_c.append(_float(first.iloc[27]))
                    cpp_yield_i.append(_float(first.iloc[28]))
                    cpp_lod.append(_float(first.iloc[7]))
                    cpp_drying.append(_float(first.iloc[6]))
                    cpp_impeller.append(_float(first.iloc[4]))
                    temps = [_float(v) for v in block.iloc[:, 5] if _float(v) is not None]
                    cpp_temp_avg.append(round(sum(temps)/len(temps), 2) if temps else None)
                result['cpp'] = {
                    'batches': cpp_batches,
                    'yield_blending': cpp_yield_b,
                    'yield_compression': cpp_yield_c,
                    'yield_inspection': cpp_yield_i,
                    'lod_percent': cpp_lod,
                    'drying_time_min': cpp_drying,
                    'final_impeller_load_kw': cpp_impeller,
                    'product_temp_avg': cpp_temp_avg,
                }
        except Exception as e:
            logger.error(f"Error reading CPP trends: {e}")
            result['cpp'] = {}

        # ── CQA sheet ──
        try:
            df_cqa = pd.read_excel(self._al_dt_path, sheet_name='CQA', header=None)
            data_start = next((i for i in range(len(df_cqa)) if _is_sr_no(df_cqa.iloc[i, 1])), None)
            if data_start is not None:
                data = df_cqa.iloc[data_start:].reset_index(drop=True)
                cqa_batches, cqa_art, cqa_lum, cqa_lod = [], [], [], []
                cqa_diss_art_1hr, cqa_diss_art_3hr, cqa_diss_lum = [], [], []
                cqa_blend_art, cqa_blend_lum = [], []
                for i in range(len(data)):
                    row = data.iloc[i]
                    batch_no = _str(row.iloc[2])
                    if not batch_no:
                        continue
                    try:
                        batch_no = str(int(float(batch_no)))
                    except Exception:
                        pass
                    cqa_batches.append(batch_no)
                    cqa_blend_art.append(_float(row.iloc[3]))
                    cqa_blend_lum.append(_float(row.iloc[4]))
                    cqa_lod.append(_float(row.iloc[8]))
                    cqa_art.append(_float(row.iloc[6]))
                    cqa_lum.append(_float(row.iloc[7]))
                    cqa_diss_art_1hr.append(_float(row.iloc[11]))
                    cqa_diss_art_3hr.append(_float(row.iloc[14]))
                    cqa_diss_lum.append(_float(row.iloc[17]))
                result['cqa'] = {
                    'batches': cqa_batches,
                    'assay_artemether': cqa_art,
                    'assay_lumefantrine': cqa_lum,
                    'lod_pct': cqa_lod,
                    'dissolution_art_1hr_avg': cqa_diss_art_1hr,
                    'dissolution_art_3hr_avg': cqa_diss_art_3hr,
                    'dissolution_lumef_avg': cqa_diss_lum,
                    'blend_assay_artemether': cqa_blend_art,
                    'blend_assay_lumefantrine': cqa_blend_lum,
                }
        except Exception as e:
            logger.error(f"Error reading CQA trends: {e}")
            result['cqa'] = {}

        # ── CMA-Artemether sheet ──
        try:
            df_art = pd.read_excel(self._al_dt_path, sheet_name='CMA-Artemether', header=None)
            art_sr, art_assay, art_lod, art_d10, art_d50, art_d90 = [], [], [], [], [], []
            for i in range(3, len(df_art)):
                row = df_art.iloc[i]
                sr = _str(row.iloc[2])
                if not sr or 'cpk' in sr.lower():
                    continue
                art_sr.append(sr)
                art_assay.append(_float(row.iloc[3]))
                art_lod.append(_float(row.iloc[4]))
                art_d10.append(_float(row.iloc[5]))
                art_d50.append(_float(row.iloc[6]))
                art_d90.append(_float(row.iloc[7]))
            result['cma_artemether'] = {
                'sr_numbers': art_sr, 'assay': art_assay, 'lod': art_lod,
                'd10': art_d10, 'd50': art_d50, 'd90': art_d90,
            }
        except Exception as e:
            logger.error(f"Error reading CMA-Artemether trends: {e}")
            result['cma_artemether'] = {}

        # ── CMA-Lumefantrine sheet ──
        try:
            df_lum = pd.read_excel(self._al_dt_path, sheet_name='CMA-Lumefantrine', header=None)
            lum_sr, lum_assay, lum_lod, lum_d10, lum_d50, lum_d90 = [], [], [], [], [], []
            for i in range(3, len(df_lum)):
                row = df_lum.iloc[i]
                sr = _str(row.iloc[2])
                if not sr or 'cpk' in sr.lower():
                    continue
                lum_sr.append(sr)
                lum_assay.append(_float(row.iloc[3]))
                lum_lod.append(_float(row.iloc[4]))
                lum_d10.append(_float(row.iloc[7]))
                lum_d50.append(_float(row.iloc[8]))
                lum_d90.append(_float(row.iloc[9]))
            result['cma_lumefantrine'] = {
                'sr_numbers': lum_sr, 'assay': lum_assay, 'lod': lum_lod,
                'd10': lum_d10, 'd50': lum_d50, 'd90': lum_d90,
            }
        except Exception as e:
            logger.error(f"Error reading CMA-Lumefantrine trends: {e}")
            result['cma_lumefantrine'] = {}

        return result

    def get_batch_by_number(self, batch_no: str, category: str = "UNKNOWN",
                            description: str = None,
                            is_fg: bool = None, is_sfg: bool = None,
                            product_code: str = None) -> Optional[Batch]:
        query = """
        SELECT bd.BATCH_NO, bd.BATCH_SK, bd.ORDER_NO, bd.PRODUCT_CODE,
               bd.MANUFACTURING_DATE, bd.LOT_QUANTITY, bd.VENDOR_NAME, bd.LOT_STATUS,
               pl.PRODUCT_TYPE as MATERIAL_TYPE,
               pl.PRODUCT_NAME as PRODUCT_NAME
        FROM batch_detail bd
        LEFT JOIN product_list pl ON bd.ERP_PRODUCT_SK = pl.ERP_PRODUCT_SK
        WHERE bd.BATCH_NO = ?
        """
        params: List[Any] = [batch_no]
        if product_code:
            query += " AND TRIM(CAST(bd.PRODUCT_CODE AS VARCHAR)) = ?"
            params.append(_norm_product_code(product_code))
        elif is_fg is not None or is_sfg is not None:
            lookup = PLANT_MATERIAL_LOOKUP.get(self.plant_sk, {})
            wanted_param = "FG" if is_fg else "SFG" if is_sfg else None
            wanted_materials = [value for value, param in lookup.items() if param == wanted_param]
            if wanted_materials:
                placeholders = ",".join(["?"] * len(wanted_materials))
                query += f" AND TRIM(COALESCE(pl.PRODUCT_TYPE, '')) IN ({placeholders})"
                params.extend(wanted_materials)
        query += """
        ORDER BY
            CASE COALESCE(pl.PRODUCT_TYPE, '')
                WHEN 'HALB' THEN 1
                WHEN 'FERT' THEN 2
                WHEN 'VERP' THEN 3
                WHEN 'ROH'  THEN 4
                ELSE 5
            END
        LIMIT 1
        """
        result = self.conn.execute(query, params).fetchone()
        if not result:
            return None
        batch_no_val, _batch_sk, order_no, product_code, mfg_date, qty, mfr_code, _status, material_type, product_name = result

        # normalize types
        batch_no_val = str(batch_no_val) if batch_no_val is not None else None
        if order_no is not None:
            if isinstance(order_no, float):
                order_no = str(int(order_no))
            else:
                order_no = str(order_no)
        product_code = str(product_code) if product_code is not None else None
        material_type = str(material_type).strip() if material_type else None
        if order_no == 'SYSTEM':
            order_no = f"ORD-{batch_no_val}"
        if mfr_code == 'NULL':
            mfr_code = None
        if description is None and product_name:
            description = str(product_name).strip()

        # Classify using SAP material type (FERT/HALB/ROH/VERP) from product_list
        # via ERP_PRODUCT_SK — 100% coverage, no fallback needed.
        rule = get_product_rule(product_code, material_type=material_type)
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

