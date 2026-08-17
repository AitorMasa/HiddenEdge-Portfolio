from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
LABELS_PATH = PROJECT_ROOT / "labels+info" / "All_labels.csv"
VISION_DIR = PROJECT_ROOT / "dataset_vision_multi"
CANONICAL_PNG_DIR = PROJECT_ROOT / "dataset_png_tricolor"
PERFECT_ENTRIES_DIR = PROJECT_ROOT / "perfect_entryes"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
ML_DIR = ARTIFACTS_DIR / "ml"

# Reglas establecidas por los dos flujos que forman All_labels.csv.
# 2024 procede del flujo de operaciones V1; 2025 del generador de labels.
LABEL_TIME_OFFSETS_BY_YEAR = {2024: -7, 2025: -14}

VISION_VARIANTS = ("raw", "ma", "trico", "trico_ma")
VISION_RENDERER_VERSION = "v1"
PERFECT_ENTRIES_RENDERER_VERSION = "v2"

TRAIN_END = "2024-09-30 23:59:59"
VALIDATION_END = "2024-12-31 23:59:59"

NUMERIC_FEATURES = (
    "close",
    "ma200_m1",
    "ma200_m5",
    "ma200_m15",
    "ma200_h1",
    "ma200_h4",
    "dist_m1",
    "dist_m5",
    "dist_m15",
    "dist_h1",
    "dist_h4",
    "dist_m1_pct",
    "dist_m5_pct",
    "dist_m15_pct",
    "dist_h1_pct",
    "dist_h4_pct",
    "trico_code",
    "minute_sin",
    "minute_cos",
)
