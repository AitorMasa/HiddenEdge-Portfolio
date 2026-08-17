import numpy as np
import pandas as pd

from hiddenedge.exit_management import (
    ExitPolicy,
    apply_outcome_audit,
    assign_temporal_splits,
    _percentile_features,
    add_decision_targets,
    simulate_policy,
    simulate_percentile_exit,
)
from hiddenedge.exit_model import FEATURE_COLUMNS


def _event(direction="BUY"):
    return pd.Series(
        {
            "event_key": "HE-X|lt-1",
            "sample_id": "HE-X",
            "line_id": "lt-1",
            "event_order": 1,
            "split": "test",
            "direction": direction,
            "direction_sign": 1.0 if direction == "BUY" else -1.0,
            "break_timestamp": pd.Timestamp("2025-01-01 00:00"),
            "effective_entry_price": 100.0,
            "effective_stop_price": 99.0 if direction == "BUY" else 101.0,
            "effective_risk_points": 1.0,
        }
    )


def _path(bars):
    frame = pd.DataFrame(bars)
    frame["timestamp"] = pd.date_range("2025-01-01 00:01", periods=len(frame), freq="min")
    return frame


def test_audit_corrections_are_effective_and_rejections_are_excluded():
    outcomes = pd.DataFrame(
        [{"sample_id": "HE-X", "line_id": "lt-1", "direction": "BUY", "entry_price": 100, "stop_price": 99}]
    )
    audit = pd.DataFrame(
        [{
            "event_key": "HE-X|lt-1",
            "review": "corrected",
            "corrected_entry_price": 100.25,
            "corrected_stop_price": 98.0,
            "reviewed_at_utc": "2025-01-01T00:00:00Z",
        }]
    )
    result = apply_outcome_audit(outcomes, audit).iloc[0]
    assert result["effective_entry_price"] == 100.25
    assert result["effective_stop_price"] == 98.0
    assert np.isclose(result["effective_risk_points"], 2.25)
    assert bool(result["eligible_for_exit_model"])


def test_temporal_split_never_splits_events_from_one_sample():
    rows = []
    for day in range(1, 11):
        for event in range(2):
            rows.append({"sample_id": f"HE-{day}", "break_timestamp": f"2025-01-{day:02d} 00:0{event}"})
    split, _ = assign_temporal_splits(pd.DataFrame(rows))
    assert split.groupby("sample_id")["split"].nunique().max() == 1
    assert set(split["split"]) == {"train", "validation", "test"}


def test_target_policy_closes_at_target():
    path = _path(
        [
            {"open": 100, "high": 100.7, "low": 99.5, "close": 100.5},
            {"open": 100.5, "high": 102.2, "low": 100.2, "close": 102.0},
        ]
    )
    result = simulate_policy(_event(), path, ExitPolicy("target_2R", target_r=2.0))
    assert result["result_r"] == 2.0
    assert result["exit_reason"] == "target"


def test_break_even_activates_only_after_trigger_bar():
    path = _path(
        [
            {"open": 100, "high": 100.6, "low": 99.4, "close": 100.4},
            {"open": 100.4, "high": 100.5, "low": 99.9, "close": 100.0},
        ]
    )
    result = simulate_policy(_event(), path, ExitPolicy("BE", break_even_trigger_r=0.5))
    assert result["result_r"] == 0.0
    assert result["exit_reason"] == "break_even"


def test_percentile_feature_uses_only_prices_available_at_timestamp():
    timestamps = pd.date_range("2025-01-01 00:00", periods=250, freq="min")
    market = pd.DataFrame(
        {
            "close": np.linspace(100, 110, len(timestamps)),
            "ma200_m1": 100.0,
            "ma200_m5": 100.0,
            "ma200_m15": 100.0,
            "ma200_h1": 100.0,
            "ma200_h4": 100.0,
        },
        index=timestamps,
    )
    reference = pd.DataFrame(
        [
            {"tf": tf, "dir": direction, **{f"p{level}": sign * value for level, value in zip((50, 75, 90, 95, 99), (0.0001, 0.0002, 0.0003, 0.0004, 0.0005))}}
            for tf in ("M1", "M5", "M15", "H1", "H4")
            for direction, sign in (("UP", 1), ("DOWN", -1))
        ]
    )
    observed = pd.DatetimeIndex([timestamps[200]])
    before = _percentile_features(market, observed, 1.0, reference)
    market.loc[timestamps[201]:, "close"] = 1_000_000
    after = _percentile_features(market, observed, 1.0, reference)
    assert before["trade_distance_percentile_H1"][0] == 99
    assert before["trade_distance_percentile_H1"][0] == after["trade_distance_percentile_H1"][0]


def test_decision_targets_are_explicitly_separated_from_causal_state():
    frame = pd.DataFrame(
        {
            "event_key": ["x"] * 3,
            "initial_stop_hit": [False, False, False],
            "current_r": [0.6, 0.4, 0.8],
            "high": [100.6, 100.5, 100.8],
            "low": [100.2, 99.9, 100.3],
            "entry_price": [100.0] * 3,
            "direction": ["BUY"] * 3,
            "be_eligible_0_5r": [True] * 3,
        }
    )
    result = add_decision_targets(frame, horizon_minutes=2)
    assert result.loc[0, "target_be_30m_r"] == 0.0
    assert result.loc[0, "target_best_action_30m"] == "HOLD"
    assert all(column.startswith("target_") for column in result.columns if "30m" in column)


def test_exit_model_feature_contract_contains_no_future_targets():
    assert not any(column.startswith("target_") for column in FEATURE_COLUMNS)
    assert "max_rr_full_session" not in FEATURE_COLUMNS
    assert "initial_stop_hit" not in FEATURE_COLUMNS


def test_three_r_arms_break_even_for_non_be_policy():
    path = _path(
        [
            {"open": 100, "high": 103.2, "low": 100.2, "close": 103.0},
            {"open": 103, "high": 103.1, "low": 99.9, "close": 100.1},
        ]
    )
    result = simulate_policy(_event(), path, ExitPolicy("hold_session"))
    assert result["result_r"] == 0.0
    assert result["exit_reason"] == "break_even_after_3R"


def test_percentile_exit_uses_close_and_directional_m5_band():
    path = _path(
        [
            {"open": 100, "high": 101.2, "low": 99.8, "close": 100.8, "ma200_m5": 100.0},
            {"open": 100.8, "high": 101.3, "low": 100.5, "close": 101.1, "ma200_m5": 100.0},
        ]
    )
    reference = pd.DataFrame(
        [
            {"tf": "M5", "dir": "UP", "p90": 0.01, "p95": 0.02},
            {"tf": "M5", "dir": "DOWN", "p90": -0.01, "p95": -0.02},
        ]
    )
    result = simulate_percentile_exit(_event(), path, reference, 90)
    assert np.isclose(result["result_r"], 1.1)
    assert result["exit_reason"] == "close_p90"
    assert result["duration_minutes"] == 2


def test_sell_percentile_exit_uses_lower_band():
    event = _event("SELL")
    path = _path(
        [
            {"open": 100, "high": 100.2, "low": 99.2, "close": 99.2, "ma200_m5": 100.0},
            {"open": 99.2, "high": 99.4, "low": 98.7, "close": 98.9, "ma200_m5": 100.0},
        ]
    )
    reference = pd.DataFrame(
        [
            {"tf": "M5", "dir": "UP", "p90": 0.01, "p95": 0.02},
            {"tf": "M5", "dir": "DOWN", "p90": -0.01, "p95": -0.02},
        ]
    )
    result = simulate_percentile_exit(event, path, reference, 90)
    assert np.isclose(result["result_r"], 1.1)
    assert result["exit_reason"] == "close_p90"
