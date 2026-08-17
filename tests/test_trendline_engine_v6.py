from __future__ import annotations

import numpy as np
import pandas as pd

from hiddenedge.trendline_engine_v6 import (
    apply_causal_execution_state,
    consolidate_evolving_families,
)


def market(length: int = 240) -> pd.DataFrame:
    close = 100.0 + np.linspace(0, 2, length)
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2025-01-01", periods=length, freq="min"),
            "open": close,
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "ma200_m1": close - 0.5,
        }
    )


def event(timestamp: str, *, first: str, line: float, score: float = 0.7) -> dict[str, object]:
    return {
        "break_timestamp": pd.Timestamp(timestamp),
        "direction": "BUY",
        "selector_score": score,
        "teacher_score": score,
        "angle_degrees": 340.0,
        "contacts": 4,
        "first_timestamp": pd.Timestamp(first),
        "first_price": line + 1.0,
        "last_contact_timestamp": pd.Timestamp(timestamp) - pd.Timedelta(minutes=10),
        "last_contact_price": line + 0.1,
        "break_price": line + 0.2,
        "line_at_break": line,
        "slope_points_per_bar": -0.01,
        "contact_timestamps": f"{first}|{pd.Timestamp(timestamp) - pd.Timedelta(minutes=20)}",
    }


def test_v6_merges_transitive_repaintings() -> None:
    frame = market()
    events = pd.DataFrame(
        [
            event("2025-01-01 01:40", first="2025-01-01 00:05", line=100.0),
            event("2025-01-01 01:50", first="2025-01-01 00:05", line=100.1),
            event("2025-01-01 02:00", first="2025-01-01 00:05", line=100.2),
        ]
    )
    timeline, selected = consolidate_evolving_families(events, frame)
    assert timeline["family_id"].nunique() == 1
    assert len(selected) == 1
    assert selected.iloc[0]["family_detections"] == 3


def test_v6_allows_only_one_open_position() -> None:
    frame = market()
    events = pd.DataFrame(
        [
            event("2025-01-01 01:00", first="2025-01-01 00:00", line=99.0),
            event("2025-01-01 01:20", first="2025-01-01 00:10", line=99.1),
        ]
    )
    audit, accepted = apply_causal_execution_state(events, frame)
    assert len(accepted) == 1
    assert list(audit["execution_decision"]) == ["accepted", "position_already_open"]
