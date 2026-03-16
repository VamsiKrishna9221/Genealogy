"""Pydantic schemas for Manufacturing Genealogy API."""
from pydantic import BaseModel
from typing import Optional, List
from enum import Enum
from datetime import datetime


class LotStatus(str, Enum):
    QUARANTINE = "quarantine"
    RELEASED = "released"
    REJECTED = "rejected"
    IN_PROCESS = "in_process"


class Batch(BaseModel):
    """Represents a single batch in the manufacturing genealogy"""
    # Core identification fields
    order_no: str
    product_code: str
    output_batch_no: str

    # Category from ParentChild Column 10 (TABLETS, LABEL, API, etc.)
    category: str = "UNKNOWN"
    # Description from ParentChild Column 9 (detailed product name)
    description: Optional[str] = None

    # Product classification based on product_code prefix
    # 5xx = FG (Finished Goods), 4xx = SFG (Semi-Finished), others = Raw Materials
    is_finished_good: bool = False   # True if product_code starts with 5
    is_semi_finished: bool = False   # True if product_code starts with 4

    # NEW: Product type and flow direction constraints
    product_type: str = "RAW_MATERIAL"  # "FG", "SFG", or "RAW_MATERIAL"
    can_trace_upstream: bool = True     # Whether upstream tracing is allowed
    can_trace_downstream: bool = True   # Whether downstream tracing is allowed

    # Batch metadata
    batch_size: float
    # Only populated for packaging/raw materials
    manufacturer: Optional[str] = None
    production_date: Optional[datetime] = None
    batch_date: Optional[datetime] = None

    # Status tracking
    status: LotStatus = LotStatus.RELEASED

    # Test metrics (optional - populated on node expansion)
    test_total: Optional[int] = None
    test_passed: Optional[int] = None
    test_failed: Optional[int] = None
    test_pass_rate: Optional[float] = None

    # Placeholder node fields (for product-level nodes when batch data unavailable)
    is_placeholder: Optional[bool] = False
    missing_batch_reason: Optional[str] = None


class BatchRelationship(BaseModel):
    """Represents a parent-child relationship between batches in manufacturing"""
    # Parent batch (input material / component)
    parent_order_no: str
    parent_product_code: str
    parent_batch_no: str
    parent_category: str  # Category from Column 10

    # Child batch (output / finished product)
    child_order_no: str
    child_product_code: str
    child_batch_no: str
    child_category: str  # Category from Column 10
    child_description: Optional[str] = None  # Description from Column 9

    # Optional metadata
    quantity_used: Optional[float] = None
    process_step: Optional[str] = None


class GenealogyNode(BaseModel):
    """Node representation for React Flow visualization"""
    id: str
    type: str  # 'batchNode'
    position: dict  # {x: number, y: number}
    # Will contain: {batch: Batch, isSelected: bool, isHighlighted: bool}
    data: dict


class GenealogyEdge(BaseModel):
    """Edge representation for React Flow visualization"""
    id: str
    source: str
    target: str
    label: Optional[str] = None
    animated: bool = False
    # Edge data for quality metrics (child batch's test results)
    data: Optional[dict] = None  # Contains: childBatchNo, testsPassed, testsFailed, totalTests, passRate, lotSize, qualityLevel


class GenealogyGraph(BaseModel):
    """Complete genealogy graph structure for React Flow"""
    nodes: List[GenealogyNode]
    edges: List[GenealogyEdge]


class TraceRequest(BaseModel):
    """Request model for tracing a batch"""
    batch_no: str
    direction: str = "backward"  # "forward", "backward"
    max_depth: int = 10


class BatchSummary(BaseModel):
    """Lightweight batch info for dropdown lists"""
    batch_no: str
    product_code: str
    production_date: datetime
    batch_date: datetime
    status: str
    batch_size: float


class ExpandRequest(BaseModel):
    """Request model for expanding a node in the genealogy graph"""
    batch_no: str
    direction: str  # "upstream" | "downstream" | "both"
    current_nodes: List[str]  # Nodes already in graph (to avoid duplicates)
