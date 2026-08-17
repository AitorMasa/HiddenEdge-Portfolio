from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .settings import (
    CACHE_DIR,
    LABELS_PATH,
    LABEL_TIME_OFFSETS_BY_YEAR,
    ML_DIR,
    PERFECT_ENTRIES_DIR,
    PERFECT_ENTRIES_RENDERER_VERSION,
    PROJECT_ROOT,
    TRAIN_END,
    VALIDATION_END,
    VISION_DIR,
    VISION_RENDERER_VERSION,
    VISION_VARIANTS,
)
from .entry_rules import entry_allowed_series


DIRECT_IMAGE_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{2}-\d{2})_(?P<label>[BS])\.png$"
)
PERFECT_ENTRY_RE = re.compile(
    r"^FVX_(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{2}-\d{2})_(?P<direction>BUY|SELL)\.png$"
)


def _relative(path: Path) -> str:
    return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()


def discover_direct_images() -> pd.DataFrame:
    """Return the current, non-indexed image generation for every view."""
    rows: dict[tuple[pd.Timestamp, str], dict[str, object]] = {}
    for variant in VISION_VARIANTS:
        folder = VISION_DIR / variant
        for path in folder.glob("*.png"):
            match = DIRECT_IMAGE_RE.match(path.name)
            if not match:
                continue
            timestamp = pd.to_datetime(
                f"{match.group('date')} {match.group('time')}",
                format="%Y-%m-%d %H-%M",
            )
            label = match.group("label")
            row = rows.setdefault(
                (timestamp, label),
                {"label_timestamp": timestamp, "label": label},
            )
            row[f"image_{variant}"] = _relative(path)
    return pd.DataFrame(rows.values())


def build_perfect_entries_inventory(output_dir: Path) -> pd.DataFrame:
    """Inventory real entry charts while explicitly marking their leakage."""
    rows = []
    for path in sorted(PERFECT_ENTRIES_DIR.glob("*.png")):
        match = PERFECT_ENTRY_RE.match(path.name)
        if not match:
            continue
        rows.append(
            {
                "entry_timestamp": pd.to_datetime(
                    f"{match.group('date')} {match.group('time')}",
                    format="%Y-%m-%d %H-%M",
                ),
                "direction": match.group("direction"),
                "image_path": _relative(path),
                "renderer_version": PERFECT_ENTRIES_RENDERER_VERSION,
                "contains_future": True,
                "contains_entry_marker": True,
                "contains_direction_text": True,
                "safe_as_model_input": False,
            }
        )
    inventory = pd.DataFrame(rows)
    inventory.to_csv(output_dir / "perfect_entries_inventory.csv", index=False)
    return inventory


def load_clean_labels() -> tuple[pd.DataFrame, dict[str, int]]:
    labels = pd.read_csv(LABELS_PATH)
    original_rows = len(labels)
    labels["label_timestamp"] = pd.to_datetime(
        labels["date"].astype(str).str.strip()
        + " "
        + labels["time"].astype(str).str.strip(),
        errors="coerce",
    )
    labels["label"] = labels["label"].astype("string").str.upper().str.strip()
    invalid = labels["label_timestamp"].isna() | ~labels["label"].isin(["B", "S"])
    labels = labels.loc[~invalid, ["label_timestamp", "label"]].copy()
    exact_duplicates = int(labels.duplicated().sum())
    labels = labels.drop_duplicates()

    conflicts = labels.groupby("label_timestamp")["label"].nunique()
    conflict_times = set(conflicts[conflicts > 1].index)
    conflict_rows = int(labels["label_timestamp"].isin(conflict_times).sum())
    labels = labels.loc[~labels["label_timestamp"].isin(conflict_times)].copy()

    audit = {
        "original_label_rows": original_rows,
        "invalid_or_non_bs_rows": int(invalid.sum()),
        "exact_duplicate_rows_removed": exact_duplicates,
        "conflicting_timestamps_removed": len(conflict_times),
        "conflicting_rows_removed": conflict_rows,
        "clean_unique_labels": len(labels),
    }
    return labels, audit


def load_market_features() -> pd.DataFrame:
    tricolor = pd.read_parquet(CACHE_DIR / "tricolor.parquet")
    distances = pd.read_parquet(CACHE_DIR / "distances.parquet")

    tricolor = tricolor.drop_duplicates("timestamp", keep="last")
    distances = distances.drop_duplicates("timestamp", keep="last")

    tri_cols = [
        "timestamp", "close", "ma200_m1", "ma200_m5", "ma200_m15",
        "ma200_h1", "ma200_h4", "trico",
    ]
    dist_cols = [
        "timestamp", "dist_m1", "dist_m5", "dist_m15", "dist_h1", "dist_h4",
        "dist_m1_pct", "dist_m5_pct", "dist_m15_pct", "dist_h1_pct", "dist_h4_pct",
    ]
    return tricolor[tri_cols].merge(distances[dist_cols], on="timestamp", how="left")


def assign_split(timestamp: pd.Timestamp) -> str:
    if timestamp <= pd.Timestamp(TRAIN_END):
        return "train"
    if timestamp <= pd.Timestamp(VALIDATION_END):
        return "validation"
    return "test"


def build_manifest(output_dir: Path = ML_DIR) -> tuple[pd.DataFrame, dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    perfect_entries = build_perfect_entries_inventory(output_dir)
    labels, audit = load_clean_labels()
    images = discover_direct_images()
    image_columns = [f"image_{name}" for name in VISION_VARIANTS]
    complete_images = images[image_columns].notna().all(axis=1)
    images = images.loc[complete_images].copy()

    manifest = labels.merge(images, on=["label_timestamp", "label"], how="left")
    missing_images = int(manifest[image_columns].isna().any(axis=1).sum())
    manifest = manifest.dropna(subset=image_columns).copy()

    manifest["label_offset_hours"] = manifest["label_timestamp"].dt.year.map(
        LABEL_TIME_OFFSETS_BY_YEAR
    )
    if manifest["label_offset_hours"].isna().any():
        missing_years = sorted(manifest.loc[manifest["label_offset_hours"].isna(), "label_timestamp"].dt.year.unique())
        raise ValueError(f"No hay offset configurado para los años: {missing_years}")
    manifest["market_timestamp"] = manifest["label_timestamp"] + pd.to_timedelta(
        manifest["label_offset_hours"], unit="h"
    )
    features = load_market_features().rename(columns={"timestamp": "market_timestamp"})
    manifest = manifest.merge(features, on="market_timestamp", how="left")
    missing_features = int(manifest["close"].isna().sum())
    manifest = manifest.dropna(subset=["close"]).copy()

    # Correcciones humanas aplicadas después de emparejar los PNG originales:
    # los nombres de imagen siguen reflejando el label recibido, mientras que
    # el objetivo ML usa la dirección corregida sin tocar offsets ni archivos.
    corrections_path = PROJECT_ROOT / "labels+info" / "label_corrections.csv"
    if corrections_path.exists():
        corrections = pd.read_csv(corrections_path, parse_dates=["label_timestamp"])
        corrected = corrections.set_index("label_timestamp")["corrected_label"]
        correction_mask = manifest["label_timestamp"].isin(corrected.index)
        manifest.loc[correction_mask, "label"] = manifest.loc[
            correction_mask, "label_timestamp"
        ].map(corrected)

    manifest["target"] = manifest["label"].map({"S": 0, "B": 1}).astype(int)
    manifest["entry_allowed_by_ma200_m1"] = entry_allowed_series(manifest)
    manifest["renderer_version"] = VISION_RENDERER_VERSION
    manifest["trico_code"] = manifest["trico"].map({"red": -1, "green": 0, "blue": 1})
    minute = manifest["market_timestamp"].dt.hour * 60 + manifest["market_timestamp"].dt.minute
    manifest["minute_sin"] = np.sin(2 * np.pi * minute / 1440)
    manifest["minute_cos"] = np.cos(2 * np.pi * minute / 1440)
    manifest["split"] = manifest["label_timestamp"].map(assign_split)
    manifest = manifest.sort_values(["label_timestamp", "label"]).reset_index(drop=True)
    manifest.insert(0, "sample_id", [f"HE-{i:04d}" for i in range(len(manifest))])

    audit.update(
        {
            "direct_image_events_all_views": len(images),
            "labels_without_complete_images": missing_images,
            "labels_without_market_features": missing_features,
            "final_samples": len(manifest),
            "class_counts": manifest["label"].value_counts().sort_index().to_dict(),
            "split_counts": manifest["split"].value_counts().to_dict(),
            "entry_law_allowed": int(manifest["entry_allowed_by_ma200_m1"].sum()),
            "entry_law_review_required": int((~manifest["entry_allowed_by_ma200_m1"]).sum()),
            "label_offset_hours_by_year": LABEL_TIME_OFFSETS_BY_YEAR,
            "perfect_entries_inventory_rows": len(perfect_entries),
            "perfect_entries_safe_as_direct_input": False,
        }
    )
    manifest.to_csv(output_dir / "manifest.csv", index=False)
    review_columns = [
        "sample_id", "label_timestamp", "market_timestamp", "label",
        "close", "ma200_m1", "label_offset_hours", "renderer_version",
        "image_trico_ma",
    ]
    manifest.loc[~manifest["entry_allowed_by_ma200_m1"], review_columns].to_csv(
        output_dir / "entry_law_review.csv", index=False
    )
    (output_dir / "manifest_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest, audit
