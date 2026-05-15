"""All HTTP route definitions grouped under a single router."""
from fastapi import APIRouter, HTTPException
from typing import Optional, List, Dict
from datetime import datetime
import traceback
import logging

from app.data.loader import GenealogyDataLoader
from app.data.postgres_service import PostgresConfigError, PostgresDatabaseService
from app.models.schemas import (
    Batch, GenealogyGraph, GenealogyNode, GenealogyEdge,
    BatchSummary, ExpandRequest
)
from app.utils.helpers import (
    create_edge_with_metrics, build_graph_from_tree,
    build_downstream_graph_from_tree, get_category_level
)
from app.config import PLANT_MATERIAL_MAP, PLANT_MATERIAL_LOOKUP, PLANT_SK_TO_NAME

router = APIRouter()

# Per-plant loader cache — one DuckDB instance per plant_sk, created on first use
_loader_cache: Dict[int, GenealogyDataLoader] = {}

def get_loader(plant_sk: int = 3) -> GenealogyDataLoader:
    if plant_sk not in _loader_cache:
        _loader_cache[plant_sk] = GenealogyDataLoader(plant_sk=plant_sk)
    return _loader_cache[plant_sk]

# module logger
logger = logging.getLogger(__name__)

_postgres_service = PostgresDatabaseService()


# ... insert other helpers (create_edge_with_metrics, build_graph_from_tree, etc.)
# for brevity I will include just one example

@router.get("/plants")
async def get_plants():
    """Return plants with per-param_value counts from PLANT_MATERIAL_MAP.

    Each entry in `types` is a SAP param_value (e.g. FERT, HALB, ROH, VERP).
    `type_param_names` maps each param_value → param_name (FG/SFG/RM/PM/CB)
    so the frontend can still apply category colours/icons.
    """
    plants: Dict[int, dict] = {}
    for row in PLANT_MATERIAL_MAP:
        sk = row["plant_sk"]
        if sk not in plants:
            plants[sk] = {
                "plant_sk":        sk,
                "plant_name":      row["plant_name"],
                "types":           [],
                "type_counts":     {},
                "type_param_names": {},   # param_value → param_name
                "total_count":     0,
            }
        pval  = row["param_value"]   # e.g. "FERT"
        pname = row["param_name"]    # e.g. "FG"
        cnt   = row["counts"]
        if pval not in plants[sk]["types"]:
            plants[sk]["types"].append(pval)
        plants[sk]["type_counts"][pval] = plants[sk]["type_counts"].get(pval, 0) + cnt
        plants[sk]["type_param_names"][pval] = pname
        plants[sk]["total_count"] += cnt
    return list(plants.values())

@router.get("/products", response_model=List[str])
async def get_product_codes(plant_sk: int = 3):
    return get_loader(plant_sk).get_product_codes()

@router.get("/product-names", response_model=Dict[str, str])
async def get_product_names(plant_sk: int = 3):
    return get_loader(plant_sk).get_product_names()

@router.get("/product-types", response_model=Dict[str, str])
async def get_product_types(plant_sk: int = 3):
    """Return {product_code: param_value} for all products (unfiltered)."""
    return get_loader(plant_sk).get_product_types()

@router.get("/product-types-by-date", response_model=Dict[str, str])
async def get_product_types_by_date(
    plant_sk: int = 3,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Return {product_code: param_value} for products with at least one batch
    whose MANUFACTURING_DATE falls within [start_date, end_date].
    Omit both dates to return the full batch-backed product set.
    """
    if start_date:
        try:
            datetime.fromisoformat(start_date)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid start_date: {start_date}")
    if end_date:
        try:
            datetime.fromisoformat(end_date)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid end_date: {end_date}")
    return get_loader(plant_sk).get_product_types_by_date(start_date, end_date)

@router.get("/manufacturers", response_model=List[str])
async def get_manufacturers(plant_sk: int = 3):
    return get_loader(plant_sk).get_unique_manufacturers()

@router.get("/vendor-batches", response_model=List[Dict])
async def get_vendor_batches(vendor_name: str, plant_sk: int = 3):
    """Return materials (RM/PM) supplied by the given vendor."""
    if not vendor_name or not vendor_name.strip():
        raise HTTPException(status_code=422, detail="vendor_name is required")
    return get_loader(plant_sk).get_vendor_batches(vendor_name)


@router.get("/vendor-intelligence/clients", response_model=List[Dict])
async def get_vendor_intelligence_clients():
    """Return unique client/vendor names from public.raw_articles.clients."""
    try:
        return _postgres_service.get_clients()
    except PostgresConfigError as exc:
        logger.error("Vendor Intelligence PostgreSQL configuration error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception:
        logger.exception("Failed to load Vendor Intelligence client list")
        raise HTTPException(
            status_code=500,
            detail="Could not load Vendor Intelligence client list",
        )


@router.get("/vendor-intelligence/client-details", response_model=List[Dict])
async def get_vendor_intelligence_client_details(client_name: str):
    """Return all public.raw_articles rows related to a selected client/vendor."""
    if not client_name or not client_name.strip():
        raise HTTPException(status_code=422, detail="client_name is required")
    try:
        return _postgres_service.get_articles_for_client(client_name.strip())
    except PostgresConfigError as exc:
        logger.error("Vendor Intelligence PostgreSQL configuration error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception:
        logger.exception(
            "Failed to load Vendor Intelligence details for client '%s'",
            client_name,
        )
        raise HTTPException(
            status_code=500,
            detail="Could not load Vendor Intelligence details",
        )

@router.get("/batches", response_model=List[BatchSummary])
async def get_batches_for_product(
    product_code: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    plant_sk: int = 3,
):
    if start_date:
        try:
            datetime.fromisoformat(start_date)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid start_date format: {start_date}")
    if end_date:
        try:
            datetime.fromisoformat(end_date)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid end_date format: {end_date}")
    batches = get_loader(plant_sk).get_batches_for_product(product_code, start_date, end_date)
    return [
        BatchSummary(
            batch_no=b['batch_no'],
            product_code=b['product_code'],
            production_date=datetime.fromisoformat(
                b['production_date']) if b['production_date'] else datetime.now(),
            batch_date=datetime.fromisoformat(
                b['batch_date']) if b['batch_date'] else datetime.now(),
            status=b['status'],
            batch_size=b['batch_size']
        )
        for b in batches
    ]

# ---------------------------------------------------------------------------
# genealogy endpoints
# ---------------------------------------------------------------------------

def _norm_product_code(val) -> str:
    """Normalize product code to integer string (handles float-encoded values like '401787.0')."""
    try:
        return str(int(float(val)))
    except (ValueError, TypeError):
        return str(val).strip()


@router.get("/genealogy", response_model=GenealogyGraph)
async def get_genealogy(batch_no: str, plant_sk: int = 3):
    # Handle compound IDs like "401787||PY923004" produced when a child shares its
    # batch_no with the parent (common for HALB/SFG produced under the same lot).
    hint_product_code: Optional[str] = None
    actual_batch_no = batch_no
    if '||' in batch_no:
        hint_product_code, actual_batch_no = batch_no.split('||', 1)

    loader = get_loader(plant_sk)
    batch = loader.get_batch_by_number(actual_batch_no, product_code=hint_product_code)
    if not batch:
        raise HTTPException(
            status_code=404, detail=f"Batch {batch_no} not found")

    effective_product_code = hint_product_code or batch.product_code
    category = loader.get_batch_category(actual_batch_no)
    batch = loader.get_batch_by_number(
        actual_batch_no, category=category,
        product_code=effective_product_code,
        is_fg=batch.is_finished_good,
        is_sfg=batch.is_semi_finished,
    )
    upstream = loader.get_single_level_upstream(
        actual_batch_no,
        parent_product_code=effective_product_code
    )
    downstream = loader.get_single_level_downstream(
        actual_batch_no,
        child_product_code=effective_product_code
    )

    nodes = []
    edges = []
    y_offset = {0: 0, 1: 0, 2: 0, 3: 0}

    main_level = get_category_level(category)
    main_pos = {"x": main_level * 350, "y": y_offset[main_level] * 160}
    y_offset[main_level] += 1
    test_results = loader.get_test_results_for_batch(actual_batch_no)
    batch_dict = batch.model_dump()
    batch_dict['test_total'] = test_results['total_tests']
    batch_dict['test_passed'] = test_results['passed_tests']
    batch_dict['test_failed'] = test_results['failed_tests']
    batch_dict['test_pass_rate'] = test_results['pass_rate']

    nodes.append(GenealogyNode(
        id=batch_no,
        type="batchNode",
        position=main_pos,
        data={
            "batch": batch_dict,
            "isSelected": True,
            "isHighlighted": False,
            "isCollapsed": False,
                "hasUpstream": len(upstream.get('components', [])) > 0,
                "hasDownstream": len(downstream.get('products', [])) > 0
        }
    ))

    # upstream components
    for comp in upstream.get('components', []):
        comp_batch = comp['batch']
        comp_category = comp.get('category', 'UNKNOWN')
        comp_level = get_category_level(comp_category)
        if comp_level not in y_offset:
            y_offset[comp_level] = 0
        comp_pos = {"x": comp_level * 350, "y": y_offset[comp_level] * 160}
        y_offset[comp_level] += 1

        # When a component shares batch_no with the parent (e.g. HALB under same lot),
        # create a compound node ID "{child_product_code}||{batch_no}" to avoid collision.
        if str(comp_batch.output_batch_no) == str(actual_batch_no):
            # Use original_product_code from ParentChild (authoritative child code)
            child_code = comp.get('original_product_code') or comp_batch.product_code
            comp_node_id = f"{_norm_product_code(child_code)}||{actual_batch_no}"
        else:
            comp_node_id = comp_batch.output_batch_no

        if comp_node_id == batch_no:
            continue

        comp_test_results = loader.get_test_results_for_batch(comp_batch.output_batch_no)
        comp_batch_dict = comp_batch.model_dump()
        comp_batch_dict['test_total'] = comp_test_results['total_tests']
        comp_batch_dict['test_passed'] = comp_test_results['passed_tests']
        comp_batch_dict['test_failed'] = comp_test_results['failed_tests']
        comp_batch_dict['test_pass_rate'] = comp_test_results['pass_rate']
        nodes.append(GenealogyNode(
            id=comp_node_id,
            type="batchNode",
            position=comp_pos,
            data={
                "batch": comp_batch_dict,
                "isSelected": False,
                "isHighlighted": False,
                "isCollapsed": False,
                "hasUpstream": loader.has_upstream(comp_batch.output_batch_no),
                "hasDownstream": True
            }
        ))
        edges.append(create_edge_with_metrics(
            source=comp_node_id,
            target=batch_no,
            label=comp_category,
            child_batch_size=comp_batch.batch_size
        ))

    # downstream products
    seen_downstream_ids: set = set()
    for prod in downstream.get('products', []):
        prod_batch = prod['batch']
        parent_code = prod.get('original_product_code') or prod_batch.product_code
        prod_node_id = (
            f"{_norm_product_code(parent_code)}||{prod_batch.output_batch_no}"
            if parent_code else prod_batch.output_batch_no
        )
        if prod_node_id == batch_no:
            continue
        # Skip duplicates
        if prod_node_id in seen_downstream_ids:
            continue
        seen_downstream_ids.add(prod_node_id)
        prod_category = prod.get('category', 'UNKNOWN')
        prod_level = get_category_level(prod_category)
        if prod_level not in y_offset:
            y_offset[prod_level] = 0
        prod_pos = {"x": prod_level * 350, "y": y_offset[prod_level] * 160}
        y_offset[prod_level] += 1
        prod_test_results = loader.get_test_results_for_batch(prod_batch.output_batch_no)
        prod_batch_dict = prod_batch.model_dump()
        prod_batch_dict['test_total'] = prod_test_results['total_tests']
        prod_batch_dict['test_passed'] = prod_test_results['passed_tests']
        prod_batch_dict['test_failed'] = prod_test_results['failed_tests']
        prod_batch_dict['test_pass_rate'] = prod_test_results['pass_rate']
        nodes.append(GenealogyNode(
            id=prod_node_id,
            type="batchNode",
            position=prod_pos,
            data={
                "batch": prod_batch_dict,
                "isSelected": False,
                "isHighlighted": False,
                "isCollapsed": False,
                "hasUpstream": True,
                "hasDownstream": loader.has_downstream(prod_batch.output_batch_no)
            }
        ))
        edges.append(create_edge_with_metrics(
            source=batch_no,
            target=prod_node_id,
            label=prod_category,
            child_batch_size=batch.batch_size
        ))

    return GenealogyGraph(nodes=nodes, edges=edges)

@router.get("/genealogy/full-tree", response_model=GenealogyGraph)
async def get_full_genealogy_tree(batch_no: str, plant_sk: int = 3):
    batch = get_loader(plant_sk).get_batch_by_number(batch_no)
    if not batch:
        raise HTTPException(
            status_code=404, detail=f"Batch {batch_no} not found")
    category = get_loader(plant_sk).get_batch_category(batch_no)
    tree = get_loader(plant_sk).get_full_upstream_tree(batch_no, category=category)
    if not tree:
        raise HTTPException(
            status_code=404, detail=f"Could not build genealogy tree for {batch_no}")
    return build_graph_from_tree(tree)

@router.get("/genealogy/radial", response_model=GenealogyGraph)
async def get_radial_genealogy(batch_no: str, plant_sk: int = 3):
    import math
    batch = get_loader(plant_sk).get_batch_by_number(batch_no)
    if not batch:
        raise HTTPException(status_code=404, detail=f"Batch {batch_no} not found")
    category = get_loader(plant_sk).get_batch_category(batch_no)
    tree = get_loader(plant_sk).get_full_upstream_tree(batch_no, category=category)
    if not tree:
        raise HTTPException(status_code=404, detail=f"Could not build genealogy tree for {batch_no}")
    graph = build_graph_from_tree(tree)
    center_x, center_y = 500, 400
    radius_sfg = 250
    radius_raw = 450
    fg_nodes = [n for n in graph.nodes if n.data.get('batch', {}).get('is_finished_good')]
    sfg_nodes = [n for n in graph.nodes if n.data.get('batch', {}).get('is_semi_finished')]
    raw_nodes = [n for n in graph.nodes if not n.data.get('batch', {}).get('is_finished_good') and not n.data.get('batch', {}).get('is_semi_finished')]
    for node in fg_nodes:
        if node.id == batch_no:
            node.position = {"x": center_x, "y": center_y}
    if sfg_nodes:
        angle_step = (2 * math.pi) / len(sfg_nodes)
        for i, node in enumerate(sfg_nodes):
            angle = i * angle_step - math.pi / 2
            node.position = {
                "x": center_x + radius_sfg * math.cos(angle),
                "y": center_y + radius_sfg * math.sin(angle)
            }
    if raw_nodes:
        categorized = {}
        for node in raw_nodes:
            cat = node.data.get('batch', {}).get('category', 'UNKNOWN')
            if cat not in categorized:
                categorized[cat] = []
            categorized[cat].append(node)
        category_order = ["API", "BULK DRUG", "EXEPIENTS", "TABLETS", "COATED MATERIAL",
                         "LABEL", "SHIPPERS", "CARTON", "LEAFLETS",
                         "PLASTIC BOTTLES", "PLASTIC CAPS", "FOIL BLISTER", "PVDC", "MISCELLANEOUS PM"]
        sorted_categories = [c for c in category_order if c in categorized]
        sorted_categories += [c for c in categorized.keys() if c not in category_order]
        total_nodes = len(raw_nodes)
        current_angle = -math.pi / 2
        for cat in sorted_categories:
            cat_nodes = categorized[cat]
            sector_size = (len(cat_nodes) / total_nodes) * 2 * math.pi
            angle_step_in_sector = sector_size / len(cat_nodes)
            for i, node in enumerate(cat_nodes):
                angle = current_angle + (i + 0.5) * angle_step_in_sector
                node.position = {
                    "x": center_x + radius_raw * math.cos(angle),
                    "y": center_y + radius_raw * math.sin(angle)
                }
            current_angle += sector_size
    return graph

@router.post("/expand-node")
async def expand_node(request: ExpandRequest, plant_sk: int = 3):
    batch_no = request.batch_no
    batch = get_loader(plant_sk).get_batch_by_number(batch_no)
    if not batch:
        raise HTTPException(
            status_code=404, detail=f"Batch {batch_no} not found")
    new_nodes = []
    new_edges = []
    y_offset = {0: 0, 1: 0, 2: 0, 3: 0}
    if request.direction in ["upstream", "both"]:
        upstream = get_loader(plant_sk).get_single_level_upstream(batch_no)
        for comp in upstream.get('components', []):
            comp_batch = comp['batch']
            if comp_batch.output_batch_no not in request.current_nodes:
                comp_category = comp.get('category', 'UNKNOWN')
                comp_level = get_category_level(comp_category)
                if comp_level not in y_offset:
                    y_offset[comp_level] = 0
                comp_pos = {"x": comp_level * 350,
                            "y": y_offset[comp_level] * 160}
                y_offset[comp_level] += 1
                test_results = get_loader(plant_sk).get_test_results_for_batch(
                    comp_batch.output_batch_no)
                batch_data = comp_batch.model_dump()
                batch_data['test_total'] = test_results['total_tests']
                batch_data['test_passed'] = test_results['passed_tests']
                batch_data['test_failed'] = test_results['failed_tests']
                batch_data['test_pass_rate'] = test_results['pass_rate']
                new_nodes.append(GenealogyNode(
                    id=comp_batch.output_batch_no,
                    type="batchNode",
                    position=comp_pos,
                    data={
                        "batch": batch_data,
                        "isSelected": False,
                        "isHighlighted": False,
                        "isCollapsed": False,
                        "hasUpstream": get_loader(plant_sk).has_upstream(comp_batch.output_batch_no),
                        "hasDownstream": True
                    }
                ))
                new_edges.append(create_edge_with_metrics(
                    source=comp_batch.output_batch_no,
                    target=batch_no,
                    label=comp_category,
                    child_batch_size=comp_batch.batch_size
                ))
    # downstream expansion (similar to upstream)
    if request.direction in ["downstream", "both"]:
        downstream = get_loader(plant_sk).get_single_level_downstream(batch_no)
        for prod in downstream.get('products', []):
            prod_batch = prod['batch']
            if prod_batch.output_batch_no not in request.current_nodes:
                prod_category = prod.get('category', 'UNKNOWN')
                prod_level = get_category_level(prod_category)
                if prod_level not in y_offset:
                    y_offset[prod_level] = 0
                prod_pos = {"x": prod_level * 350,
                            "y": y_offset[prod_level] * 160}
                y_offset[prod_level] += 1
                test_results = get_loader(plant_sk).get_test_results_for_batch(
                    prod_batch.output_batch_no)
                batch_data = prod_batch.model_dump()
                batch_data['test_total'] = test_results['total_tests']
                batch_data['test_passed'] = test_results['passed_tests']
                batch_data['test_failed'] = test_results['failed_tests']
                batch_data['test_pass_rate'] = test_results['pass_rate']
                new_nodes.append(GenealogyNode(
                    id=prod_batch.output_batch_no,
                    type="batchNode",
                    position=prod_pos,
                    data={
                        "batch": batch_data,
                        "isSelected": False,
                        "isHighlighted": False,
                        "isCollapsed": False,
                        "hasUpstream": True,
                        "hasDownstream": get_loader(plant_sk).has_downstream(prod_batch.output_batch_no)
                    }
                ))
                new_edges.append(create_edge_with_metrics(
                    source=batch_no,
                    target=prod_batch.output_batch_no,
                    label=prod_category,
                    child_batch_size=batch.batch_size
                ))
    return {
        "nodes": new_nodes,
        "edges": new_edges
    }

@router.post("/trace-backward")
async def trace_backward_from_batch(request: dict):
    try:
        batch_no = request.get("batch_no")
        plant_sk = int(request.get("plant_sk", 3))
        batch = get_loader(plant_sk).get_batch_by_number(batch_no)
        if not batch:
            raise HTTPException(
                status_code=404, detail=f"Batch {batch_no} not found")
        tree = get_loader(plant_sk).get_full_upstream_tree(batch_no)
        upstream_batches = set()
        upstream_edges = []
        def extract_from_tree(node: Dict, parent_batch_no: str = None):
            if not node:
                return
            batch_obj = node['batch']
            current_batch_no = batch_obj.output_batch_no if not isinstance(batch_obj, dict) else batch_obj.get('output_batch_no')
            upstream_batches.add(current_batch_no)
            if parent_batch_no:
                upstream_edges.append(f"{current_batch_no}-{parent_batch_no}")
            for comp in node.get('components', []):
                extract_from_tree(comp, current_batch_no)
        if tree:
            extract_from_tree(tree)
        return {
            "batches": list(upstream_batches),
            "edges": upstream_edges
        }
    except Exception:
        logger.exception("Unhandled error in trace_backward_from_batch")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/categories", response_model=List[str])
async def get_available_categories(plant_sk: int = 3):
    return get_loader(plant_sk).get_available_categories()


@router.get("/batch-cpp/{batch_no}")
async def get_batch_cpp(batch_no: str, plant_sk: int = 3):
    """Return Critical Process Parameters for a batch from A&L-DT.xlsx (CPP sheet).

    Fields returned:
    - bmr_document_no
    - final_impeller_load_kw
    - product_temperature (min, max, avg, readings)
    - drying_time_min
    - lod_percent
    - uniformity_of_weight (min_wt, min_pct, max_wt, max_pct, avg_wt)
    - hardness_readings, hardness_avg
    - speed_rpm, pre_compression_force_kn, main_compression_force_kn
    - yield_blending_pct, yield_compression_pct, yield_inspection_pct
    - remarks
    """
    data = get_loader(plant_sk).get_batch_cpp_data(batch_no)
    if data is None:
        raise HTTPException(
            status_code=404,
            detail=f"CPP data not found for batch '{batch_no}'"
        )
    return data


@router.get("/batch-cqa/{batch_no}")
async def get_batch_cqa(batch_no: str, plant_sk: int = 3):
    """Return Critical Quality Attributes for a batch from A&L-DT.xlsx (CQA sheet).

    Fields returned:
    - inprocess_blend: assay_artemether_pct, assay_lumefantrine_pct, lod_pct
    - assay: artemether_pct, lumefantrine_pct
    - lod_pct
    - dissolution: artemether_1hr (min/max/avg), artemether_3hr (min/max/avg), lumefantrine (min/max/avg)
    - related_substances_hplc: 4 impurity columns
    """
    data = get_loader(plant_sk).get_batch_cqa_data(batch_no)
    if data is None:
        raise HTTPException(
            status_code=404,
            detail=f"CQA data not found for batch '{batch_no}'"
        )
    return data


@router.get("/dashboard/{product_code}")
async def get_product_dashboard(
    product_code: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    only_failed: bool = False,
    only_with_deviations: bool = False,
    only_with_capas: bool = False,
    only_with_recalls: bool = False,
    plant_sk: int = 3,
):
    batches = get_loader(plant_sk).get_batches_for_product(product_code, start_date, end_date)
    if not batches:
        return {
            "product_code": product_code,
            "total_batches": 0,
            "page": page,
            "page_size": page_size,
            "total_pages": 0,
            "batches": [],
            "aggregate_stats": {
                "avg_pass_rate": 0,
                "total_deviations": 0,
                "total_capas": 0,
                "total_recalls": 0,
                "total_change_controls": 0,
                "batches_with_issues": 0
            }
        }
    test_results_by_batch = get_loader(plant_sk).get_test_results_for_batches(
        [batch['batch_no'] for batch in batches]
    )
    issue_counts_by_batch = get_loader(plant_sk).get_qams_issue_counts_for_batches(
        [batch['batch_no'] for batch in batches]
    )
    batch_metrics = []
    for batch in batches:
        test_results = test_results_by_batch.get(batch['batch_no'], {
            'total_tests': 0,
            'passed_tests': 0,
            'failed_tests': 0,
            'pass_rate': 0.0,
        })
        issue_counts = issue_counts_by_batch.get(batch['batch_no'], {
            'deviations': 0,
            'capas': 0,
            'recalls': 0,
            'change_controls': 0,
        })
        metrics = {
            "batch_no": batch['batch_no'],
            "production_date": batch['production_date'],
            "batch_date": batch['batch_date'],
            "status": batch['status'],
            "test_pass_rate": test_results['pass_rate'],
            "tests_passed": test_results['passed_tests'],
            "tests_total": test_results['total_tests'],
            "tests_failed": test_results['failed_tests'],
            "lot_size": batch['batch_size'],
            "deviations": issue_counts['deviations'],
            "capas": issue_counts['capas'],
            "recalls": issue_counts['recalls'],
            "change_controls": issue_counts['change_controls']
        }
        batch_metrics.append(metrics)
    if only_failed:
        batch_metrics = [b for b in batch_metrics if b['tests_failed'] > 0]
    if only_with_deviations:
        batch_metrics = [b for b in batch_metrics if b['deviations'] > 0]
    if only_with_capas:
        batch_metrics = [b for b in batch_metrics if b['capas'] > 0]
    if only_with_recalls:
        batch_metrics = [b for b in batch_metrics if b['recalls'] > 0]
    total_batches = len(batch_metrics)
    if total_batches > 0:
        tested_batches = [b for b in batch_metrics if b['tests_total'] > 0]
        aggregate_stats = {
            "avg_pass_rate": (
                sum(b['test_pass_rate'] for b in tested_batches) / len(tested_batches)
                if tested_batches else 0
            ),
            "total_deviations": sum(b['deviations'] for b in batch_metrics),
            "total_capas": sum(b['capas'] for b in batch_metrics),
            "total_recalls": sum(b['recalls'] for b in batch_metrics),
            "total_change_controls": sum(b['change_controls'] for b in batch_metrics),
            "batches_with_issues": len([
                b for b in batch_metrics
                if b['tests_failed'] > 0 or b['deviations'] > 0 or b['capas'] > 0 or b['recalls'] > 0
            ])
        }
    else:
        aggregate_stats = {
            "avg_pass_rate": 0,
            "total_deviations": 0,
            "total_capas": 0,
            "total_recalls": 0,
            "total_change_controls": 0,
            "batches_with_issues": 0
        }
    total_pages = (total_batches + page_size - 1) // page_size if total_batches > 0 else 0
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    paginated_batches = batch_metrics[start_idx:end_idx]
    return {
        "product_code": product_code,
        "total_batches": total_batches,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "batches": paginated_batches,
        "aggregate_stats": aggregate_stats
    }

@router.get("/genealogy/downstream-tree", response_model=GenealogyGraph)
async def get_full_downstream_tree(batch_no: str, plant_sk: int = 3):
    batch = get_loader(plant_sk).get_batch_by_number(batch_no)
    if not batch:
        raise HTTPException(
            status_code=404, detail=f"Batch {batch_no} not found")
    category = get_loader(plant_sk).get_batch_category(batch_no)
    tree = get_loader(plant_sk).get_full_downstream_tree(batch_no, category=category)
    if not tree:
        raise HTTPException(
            status_code=404, detail=f"Could not build downstream tree for {batch_no}")
    return build_downstream_graph_from_tree(tree)

@router.post("/trace-forward")
async def trace_forward_from_batch(request: dict):
    try:
        batch_no = request.get("batch_no")
        plant_sk = int(request.get("plant_sk", 3))
        batch = get_loader(plant_sk).get_batch_by_number(batch_no)
        if not batch:
            raise HTTPException(
                status_code=404, detail=f"Batch {batch_no} not found")
        tree = get_loader(plant_sk).get_full_downstream_tree(batch_no)
        downstream_batches = set()
        downstream_edges = []
        def extract_from_tree(node: Dict, parent_batch_no: str = None):
            if not node:
                return
            batch_obj = node['batch']
            current_batch_no = batch_obj.output_batch_no if not isinstance(batch_obj, dict) else batch_obj.get('output_batch_no')
            downstream_batches.add(current_batch_no)
            if parent_batch_no:
                downstream_edges.append(f"{parent_batch_no}-{current_batch_no}")
            for prod in node.get('products', []):
                extract_from_tree(prod, current_batch_no)
        if tree:
            extract_from_tree(tree)
        return {
            "batches": list(downstream_batches),
            "edges": downstream_edges
        }
    except Exception:
        logger.exception("Unhandled error in trace_forward_from_batch")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/analytics/{batch_no}")
async def get_batch_analytics(batch_no: str, plant_sk: int = 3):
    analytics = get_loader(plant_sk).get_batch_analytics(batch_no)
    if 'error' in analytics and 'not found' in analytics['error']:
        raise HTTPException(status_code=404, detail=analytics['error'])
    return analytics

@router.get("/test-results/{batch_no}")
async def get_test_results(batch_no: str, plant_sk: int = 3):
    batch = get_loader(plant_sk).get_batch_by_number(batch_no)
    if not batch:
        raise HTTPException(
            status_code=404, detail=f"Batch {batch_no} not found")
    return get_loader(plant_sk).get_test_results_for_batch(batch_no)

@router.get("/genealogy-analytics/{batch_no}")
async def get_genealogy_analytics(batch_no: str, plant_sk: int = 3):
    batch = get_loader(plant_sk).get_batch_by_number(batch_no)
    if not batch:
        raise HTTPException(
            status_code=404, detail=f"Batch {batch_no} not found")
    tree = get_loader(plant_sk).get_full_upstream_tree(batch_no)
    if not tree:
        return {
            'batch_no': batch_no,
            'total_components': 0,
            'total_batches': 1,
            'category_summary': {},
            'manufacturer_summary': {},
            'quality_summary': {'total_tests': 0, 'pass_rate': 0}
        }
    all_batches = set()
    category_counts = {}
    manufacturer_counts = {}
    total_tests = 0
    passed_tests = 0
    def aggregate_tree(node: Dict):
        nonlocal total_tests, passed_tests
        if not node:
            return
        batch = node['batch']
        batch_no_local = batch['output_batch_no'] if isinstance(batch, dict) else batch.output_batch_no
        all_batches.add(batch_no_local)
        cat = node.get('category', batch.get('category', 'Unknown') if isinstance(batch, dict) else (batch.category or 'Unknown'))
        category_counts[cat] = category_counts.get(cat, 0) + 1
        manufacturer = batch.get('manufacturer') if isinstance(batch, dict) else batch.manufacturer
        if manufacturer:
            manufacturer_counts[manufacturer] = manufacturer_counts.get(
                manufacturer, 0) + 1
        test_results = get_loader(plant_sk).get_test_results_for_batch(batch_no_local)
        total_tests += test_results['total_tests']
        passed_tests += test_results['passed_tests']
        for comp in node.get('components', []):
            aggregate_tree(comp)
    aggregate_tree(tree)
    return {
        'batch_no': batch_no,
        'total_batches': len(all_batches),
        'total_components': len(all_batches) - 1,
        'category_summary': category_counts,
        'manufacturer_summary': manufacturer_counts,
        'quality_summary': {
            'total_tests': total_tests,
            'passed_tests': passed_tests,
            'failed_tests': total_tests - passed_tests,
            'pass_rate': round(passed_tests / total_tests * 100, 1) if total_tests > 0 else 0
        },
        'supply_chain': {
            'unique_manufacturers': len(manufacturer_counts),
            'single_source_categories': [
                cat for cat, count in category_counts.items()
                if count == 1 and cat not in ['TABLETS', 'COATED MATERIAL']
            ]
        }
    }


@router.get("/batch-trends")
async def get_batch_trends(plant_sk: int = 3):
    """Return trend data across all batches from A&L-DT.xlsx (CPP, CQA, CMA sheets)."""
    data = get_loader(plant_sk).get_all_trends_data()
    if data is None:
        raise HTTPException(status_code=404, detail="A&L-DT.xlsx not found")
    return data
