"""Product classification and validation utilities."""
from pathlib import Path
import yaml
from typing import Any, Dict

# load the same CONFIG11.yaml used elsewhere
# compute path relative to workspace root (one level above app/)
CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "CONFIG11.yaml"

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    CONFIG = yaml.safe_load(f) or {}


# ---------------- PRODUCT RULE ENGINE ----------------

def get_product_rule(product_code):
    code_str = str(product_code).strip() if product_code else ""

    product_type = None

    # Classification rules
    for rule in CONFIG.get("classification", {}).get("rules", []):
        if rule.get("type") == "prefix":
            for prefix in rule.get("values", []):
                if code_str.startswith(prefix):
                    product_type = rule.get("name")
                    break
        if product_type:
            break

    if not product_type:
        product_type = CONFIG.get("classification", {}).get("default", "UNKNOWN")

    # Flow rules
    flow_rules = CONFIG.get("flow_rules", {})
    flow_config = flow_rules.get(product_type, flow_rules.get("UNKNOWN", {}))

    return {
        "type": product_type,
        "is_finished_good": product_type == "FG",
        "is_semi_finished": product_type == "SFG",
        "flow": {
            "upstream": flow_config.get("allow_upstream", False),
            "downstream": flow_config.get("allow_downstream", False)
        }
    }


def classify_product_by_code(product_code: Any) -> tuple:
    """Return (is_finished_good, is_semi_finished, product_type)"""
    rule = get_product_rule(product_code)
    return (
        rule["is_finished_good"],
        rule["is_semi_finished"],
        rule["type"]
    )


def get_allowed_flow_directions(product_code: Any) -> Dict[str, Any]:
    """Return allowed upstream/downstream booleans plus product_type."""
    is_fg, is_sfg, _ = classify_product_by_code(product_code)

    if is_fg:  # 5xx - FG: Only backward/upstream
        return {
            'upstream': True,
            'downstream': False,
            'product_type': 'FG',
            'description': 'Finished Good - can only trace backward/upstream'
        }
    elif is_sfg:  # 4xx - SFG: Both directions
        return {
            'upstream': True,
            'downstream': True,
            'product_type': 'SFG',
            'description': 'Semi-Finished Good - can trace both directions'
        }
    else:  # Raw Materials
        return {
            'upstream': False,
            'downstream': True,
            'product_type': 'RAW_MATERIAL',
            'description': 'Raw Material/Component - can only trace forward/downstream'
        }


def validate_child_component(child_product_code: Any, parent_product_code: Any) -> Dict[str, Any]:
    """Check whether component code is allowed per rules.

    Returns dict with `valid` and `warning`.
    """
    if not child_product_code:
        return {"valid": True, "warning": None}

    rule = get_product_rule(child_product_code)

    if not rule.get("allowed_as_child", True):
        warning_msg = (
            f"DATA INTEGRITY ISSUE: Product code {child_product_code} "
            f"is not allowed as child of {parent_product_code} "
            f"based on configuration rules."
        )
        return {"valid": False, "warning": warning_msg}

    return {"valid": True, "warning": None}
