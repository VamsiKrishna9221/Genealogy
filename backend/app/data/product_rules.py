"""Product classification and validation utilities."""
import yaml
from typing import Any, Dict, Optional

from app.config import CONFIG_PATH, PLANT_MATERIAL_LOOKUP

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    CONFIG = yaml.safe_load(f) or {}

# Maps PARAM_NAME from the plant table to internal product type strings.
# Internal types must match keys in flow_rules (config yaml) and Batch schema.
_PARAM_NAME_TO_TYPE: Dict[str, str] = {
    "FG":  "FG",
    "SFG": "SFG",
    "RM":  "RAW_MATERIAL",
    "PM":  "PACKING_MATERIAL",
    "CB":  "CB",
}


# ── Internal helpers ──────────────────────────────────────────────────────────

def _product_type_from_material_type(material_type: Any, plant_sk: Optional[int] = None) -> str:
    """Map SAP PARAM_VALUE (e.g. FERT, ZAPI) → internal type using plant table.

    When plant_sk is supplied, only that plant's mapping is consulted.
    Falls back to searching all plants so existing calls without plant_sk still work.
    """
    mt = str(material_type).strip().upper() if material_type else ""
    if not mt:
        return "UNKNOWN"

    if plant_sk is not None and plant_sk in PLANT_MATERIAL_LOOKUP:
        param_name = PLANT_MATERIAL_LOOKUP[plant_sk].get(mt)
        return _PARAM_NAME_TO_TYPE.get(param_name, "UNKNOWN") if param_name else "UNKNOWN"

    # Fallback: search all plants (safe — same param_value maps to the same category
    # across plants where it appears)
    for lookup in PLANT_MATERIAL_LOOKUP.values():
        if mt in lookup:
            param_name = lookup[mt]
            return _PARAM_NAME_TO_TYPE.get(param_name, "UNKNOWN")

    return "UNKNOWN"


def _flow_for_type(product_type: str) -> Dict[str, bool]:
    flow_rules = CONFIG.get("flow_rules", {})
    cfg = flow_rules.get(product_type, flow_rules.get("UNKNOWN", {}))
    return {
        "upstream": cfg.get("allow_upstream", True),
        "downstream": cfg.get("allow_downstream", True),
    }


# ── Public API ────────────────────────────────────────────────────────────────

def classify_product_by_code(
    product_code: Any,
    material_type: Any = None,
    plant_sk: Optional[int] = None,
) -> tuple:
    """Return (is_finished_good, is_semi_finished, product_type).

    Uses material_type (SAP PARAM_VALUE) when provided, resolved against the
    plant table. plant_sk narrows the lookup to one plant.
    """
    if material_type and str(material_type).strip():
        product_type = _product_type_from_material_type(material_type, plant_sk=plant_sk)
    else:
        product_type = "UNKNOWN"
    return (product_type == "FG", product_type == "SFG", product_type)


def get_product_rule(
    product_code: Any,
    material_type: Any = None,
    plant_sk: Optional[int] = None,
) -> Dict:
    """Return classification rule dict for a product."""
    if material_type and str(material_type).strip():
        product_type = _product_type_from_material_type(material_type, plant_sk=plant_sk)
    else:
        product_type = "UNKNOWN"

    flow = _flow_for_type(product_type)
    return {
        "type": product_type,
        "is_finished_good": product_type == "FG",
        "is_semi_finished": product_type == "SFG",
        "flow": flow,
        "allowed_as_child": True,
    }


def get_allowed_flow_directions(
    product_code: Any,
    material_type: Any = None,
    plant_sk: Optional[int] = None,
) -> Dict[str, Any]:
    """Return allowed upstream/downstream booleans plus product_type."""
    rule = get_product_rule(product_code, material_type=material_type, plant_sk=plant_sk)
    return {
        "upstream": rule["flow"]["upstream"],
        "downstream": rule["flow"]["downstream"],
        "product_type": rule["type"],
        "description": (
            f"{rule['type']} — flow: upstream={rule['flow']['upstream']}, "
            f"downstream={rule['flow']['downstream']}"
        ),
    }


def validate_child_component(
    child_product_code: Any,
    parent_product_code: Any,
    child_material_type: Any = None,
    plant_sk: Optional[int] = None,
) -> Dict[str, Any]:
    """Check whether component is allowed per rules."""
    if not child_product_code:
        return {"valid": True, "warning": None}
    rule = get_product_rule(
        child_product_code, material_type=child_material_type, plant_sk=plant_sk
    )
    if not rule.get("allowed_as_child", True):
        return {
            "valid": False,
            "warning": (
                f"DATA INTEGRITY ISSUE: Product {child_product_code} "
                f"not allowed as child of {parent_product_code}."
            ),
        }
    return {"valid": True, "warning": None}
