import json

import numpy as np
import pandas as pd

from hiddenedge.trade_outcomes import (
    _session_bounds,
    build_outcomes,
    calculate_event,
    resolve_price_crossing,
    teacher_events,
)


def test_session_end_is_after_evening_event():
    start, end = _session_bounds(
        pd.Timestamp("2024-01-15"), pd.Timestamp("2024-01-15 20:00")
    )
    assert start == pd.Timestamp("2024-01-15 10:00")
    assert end == pd.Timestamp("2024-01-16 10:00")


def test_events_are_ordered_and_activate_on_second_contact():
    row = pd.Series(
        {
            "sample_id": "HE-X",
            "manual_lines_json": json.dumps(
                [
                    {
                        "id": "late",
                        "points": [
                            {"timestamp": "2025-01-01 01:00", "price": 105},
                            {"timestamp": "2025-01-01 01:30", "price": 100},
                        ],
                    },
                    {
                        "id": "early",
                        "points": [
                            {"timestamp": "2025-01-01 00:00", "price": 100},
                            {"timestamp": "2025-01-01 00:30", "price": 105},
                        ],
                    },
                ]
            ),
            "manual_markers_json": json.dumps(
                [
                    {"line_id": "early", "shape": "circle", "timestamp": "2025-01-01 00:02", "price": 100},
                    {"line_id": "early", "shape": "circle", "timestamp": "2025-01-01 00:12", "price": 102},
                ]
            ),
            "manual_snapshots_json": "[]",
        }
    )
    events = teacher_events(row)
    assert [event.line_id for event in events] == ["early", "late"]
    assert events[0].direction == "SELL"
    assert events[0].activation_timestamp == pd.Timestamp("2025-01-01 00:12")


def test_buy_uses_lowest_of_latest_teacher_stop_cluster():
    row = pd.Series(
        {
            "sample_id": "HE-X",
            "manual_lines_json": json.dumps(
                [
                    {
                        "id": "buy",
                        "direction": "BUY",
                        "points": [
                            {"timestamp": "2025-01-01 00:00", "price": 104},
                            {"timestamp": "2025-01-01 00:20", "price": 100},
                        ],
                    }
                ]
            ),
            "manual_markers_json": json.dumps(
                [
                    {"line_id": "buy", "shape": "square", "timestamp": "2025-01-01 00:10", "price": 98},
                    {"line_id": "buy", "shape": "square", "timestamp": "2025-01-01 00:15", "price": 97},
                    {"line_id": "buy", "shape": "square", "timestamp": "2025-01-01 00:18", "price": 98.5},
                ]
            ),
            "manual_snapshots_json": "[]",
        }
    )
    event = teacher_events(row)[0]
    timestamps = pd.date_range("2025-01-01 00:00", "2025-01-01 01:00", freq="min")
    close = np.linspace(99, 106, len(timestamps))
    market = pd.DataFrame(
        {"open": close, "high": close + 0.5, "low": close - 0.5, "close": close, "volume": 1},
        index=timestamps,
    )
    result = calculate_event(event, market, pd.Timestamp("2025-01-01"))
    assert result["calculation_status"] == "ok"
    assert result["stop_price"] == 97
    # The third square occurs after the detected crossing and cannot inform the stop.
    assert result["stop_cluster_count"] == 2
    assert result["risk_points"] == result["entry_price"] - result["stop_price"]


def test_build_outcomes_keeps_multiple_lines_from_one_sample():
    lines = [
        {
            "id": f"lt-{number}",
            "direction": "BUY",
            "points": [
                {"timestamp": f"2025-01-01 0{number}:00", "price": 102},
                {"timestamp": f"2025-01-01 0{number}:20", "price": 100},
            ],
        }
        for number in (1, 2)
    ]
    markers = [
        {"line_id": f"lt-{number}", "shape": "square", "timestamp": f"2025-01-01 0{number}:10", "price": 98}
        for number in (1, 2)
    ]
    feedback = pd.DataFrame(
        [{"sample_id": "HE-X", "market_timestamp": "2025-01-01 02:20", "manual_lines_json": json.dumps(lines), "manual_markers_json": json.dumps(markers), "manual_snapshots_json": "[]"}]
    )
    manifest = pd.DataFrame([{"sample_id": "HE-X", "label_timestamp": pd.Timestamp("2025-01-01")}])
    timestamps = pd.date_range("2024-12-31 10:00", "2025-01-01 09:59", freq="min")
    market = pd.DataFrame({"open": 101, "high": 104, "low": 99, "close": 101, "volume": 1}, index=timestamps)
    outcomes, states = build_outcomes(feedback, manifest, market)
    assert len(outcomes) == 2
    assert len(states) == 6
    assert outcomes["line_id"].tolist() == ["lt-1", "lt-2"]


def test_entry_is_price_crossing_before_teacher_endpoint():
    row = pd.Series(
        {
            "sample_id": "HE-X",
            "manual_lines_json": json.dumps(
                [
                    {
                        "id": "sell",
                        "direction": "SELL",
                        "points": [
                            {"timestamp": "2025-01-01 00:00", "price": 100},
                            {"timestamp": "2025-01-01 00:10", "price": 110},
                        ],
                    }
                ]
            ),
            "manual_markers_json": json.dumps(
                [
                    {"line_id": "sell", "shape": "circle", "timestamp": "2025-01-01 00:01", "price": 101},
                    {"line_id": "sell", "shape": "circle", "timestamp": "2025-01-01 00:03", "price": 103},
                ]
            ),
            "manual_snapshots_json": "[]",
        }
    )
    event = teacher_events(row)[0]
    timestamps = pd.date_range("2025-01-01 00:00", periods=11, freq="min")
    # The line is 100 + one point/minute. Price first closes below it at 00:06.
    closes = [101, 102, 103, 104, 105, 106, 105, 104, 103, 102, 101]
    market = pd.DataFrame(
        {"open": closes, "high": np.array(closes) + 0.25, "low": np.array(closes) - 0.25, "close": closes, "volume": 1},
        index=timestamps,
    )
    timestamp, price, source = resolve_price_crossing(event, market)
    assert timestamp == pd.Timestamp("2025-01-01 00:06")
    assert price == 106
    assert source == "price_crossing"
