from pathlib import Path
from typing import Dict, List
import yaml

BASE_DIR = Path(__file__).resolve().parent

# ── Plant Material Map ────────────────────────────────────────────────────────
# PARAM_VALUE = SAP material type code, PARAM_NAME = internal category
# plant_sk matches the suffix x in config_x.yaml
PLANT_MATERIAL_MAP: List[Dict] = [
    {"plant_name": "PHARMA-1",       "param_name": "RM",  "param_value": "ZAPI", "plant_sk": 1,  "counts": 317},
    {"plant_name": "PHARMA-1",       "param_name": "SFG", "param_value": "ZBLK", "plant_sk": 1,  "counts": 617},
    {"plant_name": "PHARMA-1",       "param_name": "FG",  "param_value": "ZFIN", "plant_sk": 1,  "counts": 1812},
    {"plant_name": "PHARMA-1",       "param_name": "CB",  "param_value": "ZINT", "plant_sk": 1,  "counts": 38},
    {"plant_name": "PHARMA-1",       "param_name": "FG",  "param_value": "ZJFG", "plant_sk": 1,  "counts": 177},
    {"plant_name": "PHARMA-1",       "param_name": "SFG", "param_value": "ZJSF", "plant_sk": 1,  "counts": 59},
    {"plant_name": "PHARMA-1",       "param_name": "PM",  "param_value": "ZPKG", "plant_sk": 1,  "counts": 5490},
    {"plant_name": "PHARMA-1",       "param_name": "RM",  "param_value": "ZRAW", "plant_sk": 1,  "counts": 556},
    {"plant_name": "PHARMA-1",       "param_name": "SFG", "param_value": "ZRBK", "plant_sk": 1,  "counts": 101},
    {"plant_name": "PHARMA-1",       "param_name": "FG",  "param_value": "ZRFG", "plant_sk": 1,  "counts": 266},
    {"plant_name": "PHARMA-2",                            "param_name": "FG",  "param_value": "ZFGE", "plant_sk": 2,  "counts": 2466},
    {"plant_name": "PHARMA-2",                            "param_name": "PM",  "param_value": "ZPKM", "plant_sk": 2,  "counts": 6141},
    {"plant_name": "PHARMA-2",                            "param_name": "RM",  "param_value": "ZROH", "plant_sk": 2,  "counts": 1394},
    {"plant_name": "PHARMA-2",                            "param_name": "SFG", "param_value": "ZSFG", "plant_sk": 2,  "counts": 1314},
    {"plant_name": "PHARMA-3", "param_name": "FG",  "param_value": "FERT", "plant_sk": 3,  "counts": 2622},
    {"plant_name": "PHARMA-3", "param_name": "SFG", "param_value": "HALB", "plant_sk": 3,  "counts": 913},
    {"plant_name": "PHARMA-3", "param_name": "RM",  "param_value": "ROH",  "plant_sk": 3,  "counts": 1845},
    {"plant_name": "PHARMA-3", "param_name": "PM",  "param_value": "VERP", "plant_sk": 3,  "counts": 10986},
    {"plant_name": "PHARMA-4",                         "param_name": "RM",  "param_value": "ZAPI", "plant_sk": 10, "counts": 107},
    {"plant_name": "PHARMA-4",                         "param_name": "SFG", "param_value": "ZSFG", "plant_sk": 10, "counts": 13},
    {"plant_name": "PHARMA-5",                      "param_name": "RM",  "param_value": "ZAPI", "plant_sk": 13, "counts": 107},
    {"plant_name": "PHARMA-5",                      "param_name": "SFG", "param_value": "ZSFG", "plant_sk": 13, "counts": 13},
    {"plant_name": "PHARMA-6",                        "param_name": "RM",  "param_value": "ZAPI", "plant_sk": 18, "counts": 152},
    {"plant_name": "PHARMA-6",                        "param_name": "SFG", "param_value": "ZSFG", "plant_sk": 18, "counts": 209},
]

# Derived lookups (built once at import time)
PLANT_SK_TO_NAME: Dict[int, str] = {}
PLANT_MATERIAL_LOOKUP: Dict[int, Dict[str, str]] = {}  # plant_sk → {param_value: param_name}

for _row in PLANT_MATERIAL_MAP:
    _sk = _row["plant_sk"]
    PLANT_SK_TO_NAME[_sk] = _row["plant_name"]
    PLANT_MATERIAL_LOOKUP.setdefault(_sk, {})[_row["param_value"]] = _row["param_name"]


def get_config_for_plant(plant_sk: int) -> dict:
    """Load and return the YAML config dict for the given plant_sk."""
    config_file = BASE_DIR.parent / f"config_{plant_sk}.yaml"
    with open(config_file, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_data_paths_for_plant(plant_sk: int) -> Dict[str, Path]:
    """Return resolved data file Paths for the given plant_sk."""
    cfg = get_config_for_plant(plant_sk)
    data_dir = BASE_DIR.parent / cfg["data"]["data_dir"]
    return {
        "batch_detail": data_dir / cfg["data"]["batch_detail"],
        "parent_child":  data_dir / cfg["data"]["parent_child"],
        "test_result":   data_dir / cfg["data"]["test_result"],
        "al_dt":         data_dir / cfg["data"]["al_dt"],
        "product_list":  data_dir / cfg["data"]["product_list"],
    }


# ── Default config (plant 3 — PHARMA-3) ─────────────
CONFIG_PATH = BASE_DIR.parent / "config_3.yaml"

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

DATA_DIR = BASE_DIR.parent / config["data"]["data_dir"]

BATCH_DETAIL_PATH = DATA_DIR / config["data"]["batch_detail"]
PARENT_CHILD_PATH = DATA_DIR / config["data"]["parent_child"]
TEST_RESULT_PATH  = DATA_DIR / config["data"]["test_result"]
PRODUCT_LIST      = DATA_DIR / config["data"]["product_list"]
AL_DT_PATH        = DATA_DIR / config["data"]["al_dt"]

# Hierarchical category levels for positioning in graphs
CATEGORY_LEVELS = {
    # Level 0: Raw inputs (leftmost)
    "API": 0,
    "BULK DRUG": 0,
    "EXEPIENTS": 0,
    # Level 1: Packaging materials
    "LABEL": 1,
    "SHIPPERS": 1,
    "PLASTIC BOTTLES": 1,
    "PLASTIC CAPS": 1,
    "CARTON": 1,
    "LEAFLETS": 1,
    "FOIL BLISTER": 1,
    "PVDC": 1,
    "MISCELLANEOUS PM": 1,
    # Level 2: Semi-finished goods
    "TABLETS": 2,
    "COATED MATERIAL": 2,
    # Level 3: Finished goods (rightmost) - default
}
