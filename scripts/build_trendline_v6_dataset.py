"""Build the v6 selector dataset from every structured teacher review."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from build_unseen_review_dataset import enrich_with_geometry  # noqa: E402


REVIEW_PATHS = (
    ROOT / "artifacts" / "inference" / "trendline_teacher_v4" / "unseen_teacher_reviews.csv",
    ROOT / "artifacts" / "inference" / "trendline_teacher_v5" / "unseen_teacher_reviews.csv",
    ROOT / "artifacts" / "inference" / "trendline_teacher_v6" / "unseen_teacher_reviews.csv",
)
OUTPUT_DIR = ROOT / "artifacts" / "reports" / "trendline_teacher_v6"

POSITIVE = {
    "preferred_primary",
    "preferred_primary_adjust_angle",
    "preferred_over_event2",
    "preferred_valid_late_entry",
    "preferred_final_entry",
    "preferred_sell_family",
    "valid_family_primary",
    "valid_merge_with_event2",
    "valid_merge_with_event8",
    "valid_but_superseded_by_event17",
    "valid_with_anchor_adjustment",
    "valid_secondary_acceleration",
    "geometry_only_not_activated",
    "geometry_valid_not_activated",
    "geometry_preferred_context_only",
    "redraw_extend_preferred",
    "extension_of_event1",
    "extension_of_event9",
    "conditional_reentry",
    "optional_reentry",
}
NEGATIVE = {"reject", "duplicate_superseded", "redundant_superseded"}


def main() -> None:
    frames = []
    for path in REVIEW_PATHS:
        if not path.exists():
            continue
        frame = pd.read_csv(path)
        frame["review_source"] = path.parent.name
        frames.append(frame)
    if not frames:
        raise SystemExit("No hay revisiones estructuradas.")
    reviews = pd.concat(frames, ignore_index=True)
    reviews = reviews.drop_duplicates("annotation_id", keep="last")
    events = reviews.loc[reviews["scope"] == "event"].copy()
    events["selector_target"] = np.where(
        events["decision"].isin(POSITIVE),
        1.0,
        np.where(events["decision"].isin(NEGATIVE), 0.0, np.nan),
    )
    events = events.loc[events["selector_target"].notna()].copy()
    for column in (
        "event_order",
        "teacher_score",
        "angle_degrees",
        "window",
        "contacts",
        "observed_span_bars",
    ):
        events[column] = pd.to_numeric(events[column], errors="coerce")
    enriched = enrich_with_geometry(events)
    output = OUTPUT_DIR / "review_training_targets.csv"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    enriched.to_csv(output, index=False)
    summary = {
        "rows": int(len(enriched)),
        "sessions": int(enriched["session_day"].nunique()),
        "positive": int(enriched["selector_target"].sum()),
        "negative": int((enriched["selector_target"] == 0).sum()),
        "sources": enriched["review_source"].value_counts().to_dict(),
    }
    (OUTPUT_DIR / "dataset_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"[OK] {output}")


if __name__ == "__main__":
    main()
