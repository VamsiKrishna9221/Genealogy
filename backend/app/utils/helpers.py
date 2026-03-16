"""Utility helpers shared across routers and services."""
from typing import Dict, List

from app.config import CATEGORY_LEVELS
from app.models.schemas import GenealogyGraph, GenealogyNode, GenealogyEdge


def _get_loader():
    from app.routers import api
    return api.loader


def get_category_level(category: str) -> int:
    return CATEGORY_LEVELS.get(category.upper() if category else "", 3)


def create_edge_with_metrics(source: str, target: str, label: str, child_batch_size: float = 0) -> GenealogyEdge:
    edge_id = f"{source}-{target}"
    source_batch = _get_loader().get_batch_by_number(source)
    product_code = source_batch.product_code if source_batch else ''
    from app.utils.mock_data import generate_mock_test_results

    test_results = generate_mock_test_results(source, product_code)
    test_total = test_results['total_tests']
    test_passed = test_results['passed_tests']
    test_failed = test_total - test_passed
    pass_rate = test_results['pass_rate']

    if pass_rate >= 95:
        quality_level = "good"
    elif pass_rate >= 80:
        quality_level = "warning"
    else:
        quality_level = "critical"

    edge_data = None
    if test_total > 0:
        edge_data = {
            "childBatchNo": source,
            "testsPassed": test_passed,
            "testsFailed": test_failed,
            "totalTests": test_total,
            "passRate": pass_rate,
            "lotSize": child_batch_size,
            "qualityLevel": quality_level
        }

    return GenealogyEdge(
        id=edge_id,
        source=source,
        target=target,
        label=label,
        animated=False,
        data=edge_data
    )


def build_graph_from_tree(tree: Dict, depth: int = 0,
                          nodes: List = None, edges: List = None,
                          y_offset: Dict = None) -> GenealogyGraph:
    """Convert recursive tree structure to flat nodes/edges for React Flow."""
    if nodes is None:
        nodes = []
    if edges is None:
        edges = []
    if y_offset is None:
        y_offset = {}

    if tree is None:
        return GenealogyGraph(nodes=[], edges=[])

    batch = tree['batch']
    batch_no = batch['output_batch_no'] if isinstance(batch, dict) else batch.output_batch_no
    category = tree.get('category', 'UNKNOWN')

    level = get_category_level(category)
    if level not in y_offset:
        y_offset[level] = 0

    position = {
        "x": level * 350,
        "y": y_offset[level] * 160
    }
    y_offset[level] += 1

    existing_ids = {n.id for n in nodes}
    if batch_no not in existing_ids:
        has_upstream = len(tree.get('components', [])) > 0
        has_downstream = _get_loader().has_downstream(batch_no)
        product_code = batch['product_code'] if isinstance(batch, dict) else batch.product_code
        from app.utils.mock_data import generate_mock_test_results
        test_results = generate_mock_test_results(batch_no, product_code)
        batch_dict = batch if isinstance(batch, dict) else batch.model_dump()
        batch_dict['test_total'] = test_results['total_tests']
        batch_dict['test_passed'] = test_results['passed_tests']
        batch_dict['test_failed'] = test_results['total_tests'] - test_results['passed_tests']
        batch_dict['test_pass_rate'] = test_results['pass_rate']
        node = GenealogyNode(
            id=batch_no,
            type="batchNode",
            position=position,
            data={
                "batch": batch_dict,
                "isSelected": depth == 0,
                "isHighlighted": False,
                "isCollapsed": False,
                "hasUpstream": has_upstream,
                "hasDownstream": has_downstream
            }
        )
        nodes.append(node)

    for comp_tree in tree.get('components', []):
        comp_batch = comp_tree['batch']
        comp_batch_no = comp_batch['output_batch_no'] if isinstance(comp_batch, dict) else comp_batch.output_batch_no
        comp_category = comp_tree.get('category', 'UNKNOWN')
        build_graph_from_tree(comp_tree, depth + 1, nodes, edges, y_offset)
        edge_id = f"{comp_batch_no}-{batch_no}"
        existing_edge_ids = {e.id for e in edges}
        if edge_id not in existing_edge_ids:
            child_batch_size = comp_batch['batch_size'] if isinstance(comp_batch, dict) else comp_batch.batch_size
            edge = create_edge_with_metrics(
                source=comp_batch_no,
                target=batch_no,
                label=comp_category,
                child_batch_size=child_batch_size
            )
            edges.append(edge)

    return GenealogyGraph(nodes=nodes, edges=edges)


def build_downstream_graph_from_tree(tree: Dict, depth: int = 0,
                                     nodes: List = None, edges: List = None,
                                     y_offset: Dict = None) -> GenealogyGraph:
    """Convert recursive downstream tree to flat nodes/edges for React Flow."""
    if nodes is None:
        nodes = []
    if edges is None:
        edges = []
    if y_offset is None:
        y_offset = {}

    if tree is None:
        return GenealogyGraph(nodes=[], edges=[])

    batch = tree['batch']
    batch_no = batch.output_batch_no
    category = tree.get('category', 'UNKNOWN')

    level = depth
    if level not in y_offset:
        y_offset[level] = 0
    position = {"x": level * 350, "y": y_offset[level] * 160}
    y_offset[level] += 1

    existing_ids = {n.id for n in nodes}
    if batch_no not in existing_ids:
        has_upstream = _get_loader().has_upstream(batch_no)
        has_downstream = len(tree.get('products', [])) > 0
        product_code = batch.product_code
        from app.utils.mock_data import generate_mock_test_results
        test_results = generate_mock_test_results(batch_no, product_code)
        batch_dict = batch.model_dump()
        batch_dict['test_total'] = test_results['total_tests']
        batch_dict['test_passed'] = test_results['passed_tests']
        batch_dict['test_failed'] = test_results['total_tests'] - test_results['passed_tests']
        batch_dict['test_pass_rate'] = test_results['pass_rate']

        node = GenealogyNode(
            id=batch_no,
            type="batchNode",
            position=position,
            data={
                "batch": batch_dict,
                "isSelected": depth == 0,
                "isHighlighted": False,
                "isCollapsed": False,
                "hasUpstream": has_upstream,
                "hasDownstream": has_downstream
            }
        )
        nodes.append(node)

    for prod_tree in tree.get('products', []):
        prod_batch = prod_tree['batch']
        prod_batch_no = prod_batch.output_batch_no
        build_downstream_graph_from_tree(
            prod_tree, depth + 1, nodes, edges, y_offset)
        edge_id = f"{batch_no}-{prod_batch_no}"
        existing_edge_ids = {e.id for e in edges}
        if edge_id not in existing_edge_ids:
            batch_info = _get_loader().get_batch_by_number(batch_no)
            edge = create_edge_with_metrics(
                source=batch_no,
                target=prod_batch_no,
                label=prod_tree.get('category', ''),
                child_batch_size=batch_info.batch_size if batch_info else 0
            )
            edges.append(edge)

    return GenealogyGraph(nodes=nodes, edges=edges)

