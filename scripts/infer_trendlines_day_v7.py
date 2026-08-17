"""Frozen V7 daily inference using the V6 causal engine and V7 selector."""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

import joblib
import pandas as pd

from infer_trendlines_day import (
    DEFAULT_ENTRY_END,
    DEFAULT_ENTRY_START,
    parse_date,
    render,
    session_bounds,
)
from infer_trendlines_day_v6 import scan_session_v6
from hiddenedge.trade_outcomes import load_market
from hiddenedge.trendline_engine_v6 import (
    apply_causal_execution_state,
    consolidate_evolving_families,
)


ROOT = Path(__file__).resolve().parents[1]
BASE_MODEL_PATH = ROOT / "artifacts" / "models" / "trendline_teacher_v4" / "ranker.joblib"
SELECTOR_PATH = ROOT / "artifacts" / "models" / "trendline_teacher_v7" / "selector.joblib"
DEFAULT_OUTPUT = ROOT / "artifacts" / "inference" / "trendline_teacher_v7"


def main() -> None:
    parser = argparse.ArgumentParser(description="Inferencia diaria congelada del profesor LT v7")
    parser.add_argument("--day", required=True, type=parse_date, help="Fin de sesión, YYYY-MM-DD")
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.55,
        help="Confianza mínima del selector V7.",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    for path in (BASE_MODEL_PATH, SELECTOR_PATH):
        if not path.exists():
            raise SystemExit(f"Falta el modelo: {path}")

    start, end = session_bounds(args.day)
    entry_start = pd.Timestamp(dt.datetime.combine(args.day, DEFAULT_ENTRY_START))
    entry_end = pd.Timestamp(dt.datetime.combine(args.day, DEFAULT_ENTRY_END))
    market = load_market(ROOT).reset_index()
    frame = market.loc[(market["timestamp"] >= start) & (market["timestamp"] < end)].reset_index(drop=True)
    base_bundle = joblib.load(BASE_MODEL_PATH)
    selector_bundle = joblib.load(SELECTOR_PATH)

    print(f"[SESSION] {start} -> {end} · {len(frame)} velas")
    raw = scan_session_v6(
        frame,
        base_bundle["model"],
        selector_bundle,
        args.threshold,
        entry_start,
        entry_end,
    )
    timeline, families = consolidate_evolving_families(raw, frame)
    execution_audit, executable = apply_causal_execution_state(families, frame)

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"SP500_{args.day:%Y-%m-%d}_teacher_v7_operating_window"
    timeline.to_csv(output_dir / f"{stem}_all_crossings.csv", index=False)
    families.to_csv(output_dir / f"{stem}_families.csv", index=False)
    execution_audit.to_csv(output_dir / f"{stem}_execution_audit.csv", index=False)
    executable.to_csv(output_dir / f"{stem}_events.csv", index=False)
    render(frame, executable, args.day, output_dir / f"{stem}.png", detector_name="Profesor v7")

    decisions = (
        execution_audit["execution_decision"].value_counts().to_dict()
        if not execution_audit.empty
        else {}
    )
    print(f"[OK] Cruces V7: {len(raw)}")
    print(f"[OK] Familias geométricas: {len(families)}")
    print(f"[OK] Operaciones ejecutables: {len(executable)}")
    print(f"[STATE] {decisions}")
    print(f"[OK] {output_dir / f'{stem}.png'}")


if __name__ == "__main__":
    main()
