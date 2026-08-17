from __future__ import annotations

import numpy as np
import pandas as pd

from hiddenedge.teacher_ranker import FEATURE_NAMES, candidate_features, generate_broad_candidates
from hiddenedge.trendline_engine import consolidate_line_families


def synthetic_market(length: int = 520) -> pd.DataFrame:
    x = np.arange(length, dtype=float)
    base = 5000 + 0.01 * x
    wave = 3.0 * np.sin(x / 17.0) + 1.2 * np.sin(x / 5.0)
    close = base + wave
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2025-01-01", periods=length, freq="min"),
            "open": close,
            "high": close + 0.65,
            "low": close - 0.65,
            "close": close,
            "volume": 1.0,
            "ma200_m1": base - 1.0,
        }
    )


def test_generator_keeps_long_candidates() -> None:
    frame = synthetic_market()
    candidates = generate_broad_candidates(frame, "BUY", limit=2500)
    assert candidates
    assert max(item.first_anchor_bars_ago for item in candidates) > 360


def test_v5_features_are_finite_and_complete() -> None:
    frame = synthetic_market()
    candidate = generate_broad_candidates(frame, "BUY", limit=2500)[0]
    features = candidate_features(candidate, frame)
    assert set(FEATURE_NAMES) == set(features)
    assert all(np.isfinite(features[name]) for name in FEATURE_NAMES)
    assert 0.0 <= features["ma_side_ratio"] <= 1.0
    assert 0.0 <= features["span_window_ratio"] <= 1.0
    assert features["effective_contact_clusters"] >= 1.0
    assert features["opposite_swing_prominence_atr"] >= 0.0


def test_every_generated_line_stays_on_the_correct_ma_side() -> None:
    frame = synthetic_market()
    for direction in ("BUY", "SELL"):
        for candidate in generate_broad_candidates(frame, direction, limit=2500):
            current = len(frame) - 1
            first = current - candidate.first_anchor_bars_ago
            indices = np.arange(first, current + 1)
            line = candidate.line_at_break + candidate.slope_points_per_bar * (indices - current)
            ma = frame.iloc[first : current + 1]["ma200_m1"].to_numpy(dtype=float)
            valid = np.isfinite(ma)
            if direction == "BUY":
                assert np.all(line[valid] > ma[valid])
            else:
                assert np.all(line[valid] < ma[valid])


def test_structure_swings_start_at_first_lt_anchor() -> None:
    frame = synthetic_market()
    candidates = generate_broad_candidates(frame, "BUY", limit=2500)
    assert candidates
    for candidate in candidates:
        assert all(
            bars_ago <= candidate.first_anchor_bars_ago
            for bars_ago in candidate.structure_bars_ago
        )
        # Structural filtering should not reproduce every M1 miniswing.
        span = max(1, candidate.first_anchor_bars_ago)
        assert len(candidate.structure_bars_ago) <= span // 8 + 2


def test_same_line_extensions_are_consolidated() -> None:
    frame = synthetic_market(200)
    events = pd.DataFrame(
        [
            {
                "break_timestamp": pd.Timestamp("2025-01-01 02:00"),
                "direction": "BUY",
                "selector_score": 0.61,
                "teacher_score": 0.61,
                "angle_degrees": 340.0,
                "contacts": 3,
                "first_timestamp": pd.Timestamp("2025-01-01 00:10"),
                "line_at_break": 5000.0,
                "slope_points_per_bar": -0.02,
            },
            {
                "break_timestamp": pd.Timestamp("2025-01-01 02:20"),
                "direction": "BUY",
                "selector_score": 0.72,
                "teacher_score": 0.72,
                "angle_degrees": 341.0,
                "contacts": 5,
                "first_timestamp": pd.Timestamp("2025-01-01 00:10"),
                "line_at_break": 4999.6,
                "slope_points_per_bar": -0.02,
            },
        ]
    )
    timeline, selected = consolidate_line_families(events, frame)
    assert timeline["family_id"].nunique() == 1
    assert len(selected) == 1
    assert selected.iloc[0]["family_detections"] == 2
