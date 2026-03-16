from pathlib import Path
import yaml

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR.parent / "CONFIG11.yaml"

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

DATA_DIR = BASE_DIR.parent / config["data"]["data_dir"]

BATCH_DETAIL_PATH = DATA_DIR / config["data"]["batch_detail"]
PARENT_CHILD_PATH = DATA_DIR / config["data"]["parent_child"]
TEST_RESULT_PATH = DATA_DIR / config["data"]["test_result"]
AL_DT_PATH = DATA_DIR / config["data"]["al_dt"]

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
