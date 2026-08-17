from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable

import numpy as np
import pandas as pd
from scipy.signal import find_peaks


ProgressCallback = Callable[[int, int, str], None]


@dataclass(frozen=True)
class TeacherEvent:
    sample_id: str
    line_id: str
    event_order: int
    direction: str
    first_timestamp: pd.Timestamp
    activation_timestamp: pd.Timestamp
    break_timestamp: pd.Timestamp
    first_price: float
    break_price: float
    markers: tuple[dict[str, object], ...]
    source: str


def parse_json(value: object, default: object) -> object:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return default
    try:
        return json.loads(str(value))
    except (TypeError, ValueError, json.JSONDecodeError):
        return default


def _line_key(line: dict[str, object]) -> tuple[object, ...] | None:
    points = sorted(line.get("points", []), key=lambda point: point.get("timestamp", ""))
    if len(points) != 2:
        return None
    return (
        str(points[0].get("timestamp")),
        round(float(points[0].get("price", np.nan)), 6),
        str(points[1].get("timestamp")),
        round(float(points[1].get("price", np.nan)), 6),
    )


def _annotation_sets(row: pd.Series) -> list[tuple[list[dict], list[dict], str]]:
    sets: list[tuple[list[dict], list[dict], str]] = []
    lines = parse_json(row.get("manual_lines_json"), [])
    markers = parse_json(row.get("manual_markers_json"), [])
    if isinstance(lines, list) and lines:
        sets.append((lines, markers if isinstance(markers, list) else [], "manual_teacher"))

    snapshots = parse_json(row.get("manual_snapshots_json"), [])
    if isinstance(snapshots, list):
        for snapshot in snapshots:
            if not isinstance(snapshot, dict):
                continue
            snapshot_lines = snapshot.get("lines", [])
            snapshot_markers = snapshot.get("markers", [])
            if isinstance(snapshot_lines, list) and snapshot_lines:
                sets.append(
                    (
                        snapshot_lines,
                        snapshot_markers if isinstance(snapshot_markers, list) else [],
                        "manual_snapshot",
                    )
                )
    return sets


def _event_direction(line: dict[str, object], first_price: float, break_price: float) -> str:
    direction = str(line.get("direction", "")).upper()
    if direction in {"BUY", "SELL"}:
        return direction
    return "SELL" if break_price > first_price else "BUY"


def _activation_time(
    first_time: pd.Timestamp,
    break_time: pd.Timestamp,
    markers: Iterable[dict[str, object]],
) -> pd.Timestamp:
    contacts = sorted(
        pd.Timestamp(marker["timestamp"])
        for marker in markers
        if marker.get("shape") == "circle"
        and marker.get("timestamp")
        and first_time <= pd.Timestamp(marker["timestamp"]) <= break_time
    )
    # La LT no puede estar activa hasta disponer de dos contactos causales.
    return contacts[1] if len(contacts) >= 2 else break_time


def teacher_events(row: pd.Series) -> list[TeacherEvent]:
    events: list[TeacherEvent] = []
    seen: set[tuple[object, ...]] = set()
    for lines, markers, source in _annotation_sets(row):
        only_line_id = str(lines[0].get("id")) if len(lines) == 1 else None
        for line in lines:
            key = _line_key(line)
            if key is None or key in seen:
                continue
            seen.add(key)
            points = sorted(line["points"], key=lambda point: point.get("timestamp", ""))
            first_time = pd.Timestamp(points[0]["timestamp"])
            break_time = pd.Timestamp(points[1]["timestamp"])
            first_price = float(points[0]["price"])
            break_price = float(points[1]["price"])
            line_id = str(line.get("id") or f"teacher-{len(events) + 1}")
            linked = tuple(
                marker
                for marker in markers
                if marker.get("line_id") in {line_id, None}
                and (marker.get("line_id") == line_id or only_line_id == line_id)
            )
            events.append(
                TeacherEvent(
                    sample_id=str(row["sample_id"]),
                    line_id=line_id,
                    event_order=int(line.get("event_order") or len(events) + 1),
                    direction=_event_direction(line, first_price, break_price),
                    first_timestamp=first_time,
                    activation_timestamp=_activation_time(first_time, break_time, linked),
                    break_timestamp=break_time,
                    first_price=first_price,
                    break_price=break_price,
                    markers=linked,
                    source=source,
                )
            )
    if not events and str(row.get("teacher_review", "")).startswith("Correcta"):
        numeric = {
            name: pd.to_numeric(pd.Series([row.get(name)]), errors="coerce").iloc[0]
            for name in (
                "selected_candidate_slope",
                "selected_candidate_line_at_break",
                "selected_candidate_first_anchor_bars_ago",
            )
        }
        if all(np.isfinite(value) for value in numeric.values()):
            break_time = pd.to_datetime(row.get("selection_end_timestamp"), errors="coerce")
            if pd.isna(break_time):
                break_time = pd.Timestamp(row["market_timestamp"])
            first_ago = int(numeric["selected_candidate_first_anchor_bars_ago"])
            slope = float(numeric["selected_candidate_slope"])
            break_price = float(numeric["selected_candidate_line_at_break"])
            first_time = break_time - pd.Timedelta(minutes=first_ago)
            label = str(row.get("label", "")).upper()
            events.append(
                TeacherEvent(
                    sample_id=str(row["sample_id"]),
                    line_id="accepted-detector-line",
                    event_order=1,
                    direction="BUY" if label in {"B", "BUY"} else "SELL",
                    first_timestamp=first_time,
                    activation_timestamp=break_time,
                    break_timestamp=break_time,
                    first_price=break_price - slope * first_ago,
                    break_price=break_price,
                    markers=(),
                    source="accepted_detector",
                )
            )
    return sorted(events, key=lambda event: (event.break_timestamp, event.event_order))


def load_market(project_root: Path) -> pd.DataFrame:
    columns = ["timestamp", "open", "high", "low", "close", "volume"]
    frames = []
    for path in sorted((project_root / "data" / "raw" / "sp500").glob("ES_1m_*.csv")):
        frames.append(pd.read_csv(path, usecols=columns, parse_dates=["timestamp"]))
    if not frames:
        raise FileNotFoundError("No se encontraron históricos ES_1m_*.csv")
    market = pd.concat(frames, ignore_index=True).drop_duplicates("timestamp", keep="last")
    market = market.sort_values("timestamp").set_index("timestamp")
    ma_path = project_root / "data" / "cache" / "MA_multi.parquet"
    if ma_path.exists():
        ma_columns = ["timestamp", "ma200_m1", "ma200_m5", "ma200_m15", "ma200_h1", "ma200_h4"]
        ma = pd.read_parquet(ma_path, columns=ma_columns)
        ma["timestamp"] = pd.to_datetime(ma["timestamp"])
        market = market.join(ma.drop_duplicates("timestamp").set_index("timestamp"), how="left")
    return market


def _significant_pivots(values: np.ndarray) -> np.ndarray:
    finite = values[np.isfinite(values)]
    if len(finite) < 5:
        return np.array([], dtype=int)
    price_range = float(np.ptp(finite))
    distance = max(6, len(values) // 18)
    prominence = max(0.10, price_range * 0.035)
    indices, _ = find_peaks(values, distance=distance, prominence=prominence)
    return indices


def _stop_from_markers(
    event: TeacherEvent,
    history: pd.DataFrame,
    break_timestamp: pd.Timestamp,
) -> tuple[float, pd.Timestamp, str, int] | None:
    squares = []
    for marker in event.markers:
        if marker.get("shape") != "square" or not marker.get("timestamp"):
            continue
        timestamp = pd.Timestamp(marker["timestamp"])
        if event.first_timestamp <= timestamp < break_timestamp:
            squares.append((timestamp, float(marker["price"])))
    if not squares:
        return None
    squares.sort()
    last_time = squares[-1][0]
    cluster = [item for item in squares[-3:] if last_time - item[0] <= pd.Timedelta(minutes=90)]
    chosen = min(cluster, key=lambda item: item[1]) if event.direction == "BUY" else max(
        cluster, key=lambda item: item[1]
    )
    return chosen[1], chosen[0], "teacher_squares", len(cluster)


def _stop_from_market(
    event: TeacherEvent,
    history: pd.DataFrame,
    entry: float,
) -> tuple[float, pd.Timestamp, str, int] | None:
    column = "low" if event.direction == "BUY" else "high"
    values = history[column].to_numpy(dtype=float)
    pivot_values = -values if event.direction == "BUY" else values
    pivots = _significant_pivots(pivot_values)
    if not len(pivots):
        return None
    pivots = np.asarray(
        [
            int(index)
            for index in pivots
            if (values[int(index)] < entry if event.direction == "BUY" else values[int(index)] > entry)
        ],
        dtype=int,
    )
    if not len(pivots):
        return None
    last = int(pivots[-1])
    cluster_indices = [int(index) for index in pivots[-3:] if last - int(index) <= 90]
    chosen_index = (
        min(cluster_indices, key=lambda index: values[index])
        if event.direction == "BUY"
        else max(cluster_indices, key=lambda index: values[index])
    )
    return (
        float(values[chosen_index]),
        pd.Timestamp(history.iloc[chosen_index]["timestamp"]),
        "market_structure",
        len(cluster_indices),
    )


def _session_bounds(
    canonical_day: pd.Timestamp,
    reference_timestamp: pd.Timestamp,
) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Return the 24h M1 session containing the event (10:00 -> 10:00)."""
    del canonical_day  # Kept in the signature as provenance; offsets are never recalculated.
    end = reference_timestamp.normalize() + pd.Timedelta(hours=10)
    if reference_timestamp >= end:
        end += pd.Timedelta(days=1)
    return end - pd.Timedelta(days=1), end


def resolve_price_crossing(
    event: TeacherEvent,
    market: pd.DataFrame,
) -> tuple[pd.Timestamp, float, str]:
    """Locate the final confirmed close crossing before the teacher's endpoint.

    The teacher's second endpoint limits the search and defines the line geometry;
    it is only used as the entry when no earlier crossing can be demonstrated.
    """
    if event.source == "accepted_detector":
        return event.break_timestamp, event.break_price, "detector_event"
    elapsed_minutes = (event.break_timestamp - event.first_timestamp) / pd.Timedelta(minutes=1)
    if elapsed_minutes <= 0:
        return event.break_timestamp, event.break_price, "teacher_endpoint_fallback"
    slope = (event.break_price - event.first_price) / elapsed_minutes
    contacts = sorted(
        pd.Timestamp(marker["timestamp"])
        for marker in event.markers
        if marker.get("shape") == "circle"
        and marker.get("timestamp")
        and event.first_timestamp <= pd.Timestamp(marker["timestamp"]) < event.break_timestamp
    )
    if len(contacts) >= 2:
        search_start = contacts[-1]
    else:
        minimum_formation = min(
            max(30, int(elapsed_minutes * 0.25)),
            max(1, int(elapsed_minutes * 0.50)),
        )
        search_start = event.first_timestamp + pd.Timedelta(minutes=minimum_formation)
    frame = market.loc[search_start:event.break_timestamp].reset_index()
    if frame.empty or len(frame) < 2:
        return event.break_timestamp, event.break_price, "teacher_endpoint_fallback"
    if "timestamp" not in frame.columns and "index" in frame.columns:
        frame = frame.rename(columns={"index": "timestamp"})
    minutes = (frame["timestamp"] - event.first_timestamp) / pd.Timedelta(minutes=1)
    line = event.first_price + slope * minutes.to_numpy(dtype=float)
    close = frame["close"].to_numpy(dtype=float)
    ma = (
        frame["ma200_m1"].to_numpy(dtype=float)
        if "ma200_m1" in frame
        else np.full(len(frame), np.nan)
    )
    broken = close > line if event.direction == "BUY" else close < line
    ma_allowed = close > ma if event.direction == "BUY" else close < ma
    # Read causally: a break can wait for MA confirmation, but recovering the LT
    # cancels that attempt. A corrected teacher endpoint identifies the intended
    # occurrence, so retain the last valid attempt before that endpoint.
    break_active = False
    position = None
    for index in range(1, len(frame)):
        if broken[index] and not broken[index - 1]:
            break_active = True
        elif not broken[index]:
            break_active = False
        if break_active and (ma_allowed[index] or not np.isfinite(ma[index])):
            position = index
            break_active = False
    if position is None:
        return event.break_timestamp, event.break_price, "teacher_endpoint_fallback"
    entry = float(line[position])
    if np.isfinite(ma[position]) and not (
        entry > ma[position] if event.direction == "BUY" else entry < ma[position]
    ):
        # LT broke first; execution happens when price subsequently crosses MA.
        entry = float(ma[position])
        source = "trendline_then_ma_crossing"
    else:
        source = "price_crossing"
    return pd.Timestamp(frame.iloc[position]["timestamp"]), entry, source


def _first_level_time(path: pd.DataFrame, direction: str, entry: float, risk: float, level: float):
    target = entry + risk * level if direction == "BUY" else entry - risk * level
    reached = path["high"] >= target if direction == "BUY" else path["low"] <= target
    if not bool(reached.any()):
        return pd.NaT
    return pd.Timestamp(path.loc[reached].iloc[0]["timestamp"])


def calculate_event(
    event: TeacherEvent,
    market: pd.DataFrame,
    canonical_day: pd.Timestamp,
) -> dict[str, object]:
    session_start, session_end = _session_bounds(canonical_day, event.break_timestamp)
    line_end_timestamp = event.break_timestamp
    line_end_price = event.break_price
    break_timestamp, entry, break_source = resolve_price_crossing(event, market)
    elapsed_minutes = (event.break_timestamp - event.first_timestamp) / pd.Timedelta(minutes=1)
    if elapsed_minutes > 0:
        line_slope = (event.break_price - event.first_price) / elapsed_minutes
        minutes_to_break = (break_timestamp - event.first_timestamp) / pd.Timedelta(minutes=1)
        line_price_at_break = event.first_price + line_slope * minutes_to_break
    else:
        line_price_at_break = event.break_price
    history = market.loc[
        max(session_start, event.first_timestamp) : break_timestamp
    ].reset_index()
    future = market.loc[
        (market.index > break_timestamp) & (market.index < session_end)
    ].reset_index()
    if "timestamp" not in history.columns and "index" in history.columns:
        history = history.rename(columns={"index": "timestamp"})
    if "timestamp" not in future.columns and "index" in future.columns:
        future = future.rename(columns={"index": "timestamp"})
    base = {
        **{key: value for key, value in asdict(event).items() if key != "markers"},
        "line_end_timestamp": line_end_timestamp,
        "line_end_price": line_end_price,
        "break_timestamp": break_timestamp,
        # Keep LT geometry independent from the executable entry. When the LT
        # breaks first and MA200 confirms later, these are deliberately different.
        "break_price": line_price_at_break,
        "entry_price": entry,
        "break_source": break_source,
        "canonical_day": canonical_day.normalize(),
        "session_end": session_end,
        "bars_after_break": len(future),
    }
    if history.empty:
        return {**base, "calculation_status": "missing_break_history"}
    if future.empty:
        return {**base, "calculation_status": "right_horizon_unavailable"}

    marker_stop = _stop_from_markers(event, history, break_timestamp)
    marker_valid = marker_stop is not None and (
        marker_stop[0] < entry if event.direction == "BUY" else marker_stop[0] > entry
    )
    stop_data = marker_stop if marker_valid else _stop_from_market(event, history, entry)
    if stop_data is None:
        return {**base, "entry_price": entry, "calculation_status": "stop_not_found"}
    stop, stop_time, stop_source, stop_cluster_count = stop_data
    risk = entry - stop if event.direction == "BUY" else stop - entry
    if not np.isfinite(risk) or risk <= 0:
        return {
            **base,
            "entry_price": entry,
            "stop_price": stop,
            "stop_timestamp": stop_time,
            "stop_source": stop_source,
            "calculation_status": "stop_wrong_side",
        }

    favorable = (
        future["high"].to_numpy(dtype=float) - entry
        if event.direction == "BUY"
        else entry - future["low"].to_numpy(dtype=float)
    )
    adverse = (
        entry - future["low"].to_numpy(dtype=float)
        if event.direction == "BUY"
        else future["high"].to_numpy(dtype=float) - entry
    )
    stop_mask = future["low"] <= stop if event.direction == "BUY" else future["high"] >= stop
    stop_position = int(np.flatnonzero(stop_mask.to_numpy())[0]) if bool(stop_mask.any()) else None
    evaluable = future.iloc[: stop_position + 1] if stop_position is not None else future
    favorable_before_stop = favorable[: len(evaluable)]
    max_position = int(np.nanargmax(favorable))
    max_before_stop_position = int(np.nanargmax(favorable_before_stop))
    result = {
        **base,
        "entry_price": entry,
        "stop_price": float(stop),
        "stop_timestamp": stop_time,
        "stop_source": stop_source,
        "stop_cluster_count": stop_cluster_count,
        "risk_points": float(risk),
        "stop_hit": stop_position is not None,
        "stop_hit_timestamp": (
            pd.Timestamp(future.iloc[stop_position]["timestamp"])
            if stop_position is not None
            else pd.NaT
        ),
        "max_rr_full_session": float(np.nanmax(favorable) / risk),
        "max_rr_timestamp": pd.Timestamp(future.iloc[max_position]["timestamp"]),
        "minutes_to_max_rr": int(
            (pd.Timestamp(future.iloc[max_position]["timestamp"]) - break_timestamp)
            / pd.Timedelta(minutes=1)
        ),
        "max_rr_before_stop": float(favorable_before_stop[max_before_stop_position] / risk),
        "max_adverse_rr": float(max(0.0, np.nanmax(adverse)) / risk),
        "calculation_status": "ok",
    }
    for level in (0.5, 1.0, 1.5, 2.0, 3.0, 5.0):
        result[f"time_{str(level).replace('.', '_')}r"] = _first_level_time(
            future, event.direction, entry, risk, level
        )
    return result


def build_outcomes(
    feedback: pd.DataFrame,
    manifest: pd.DataFrame,
    market: pd.DataFrame,
    progress: ProgressCallback | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    canonical = manifest.set_index("sample_id")["label_timestamp"].map(pd.Timestamp).to_dict()
    outcome_rows: list[dict[str, object]] = []
    state_rows: list[dict[str, object]] = []
    rows = feedback.sort_values("market_timestamp").reset_index(drop=True)
    total = len(rows)
    for index, row in rows.iterrows():
        events = teacher_events(row)
        canonical_day = canonical.get(str(row["sample_id"]))
        if canonical_day is not None:
            for event in events:
                outcome = calculate_event(event, market, canonical_day)
                outcome_rows.append(outcome)
                resolved_break = pd.Timestamp(outcome["break_timestamp"])
                state_rows.extend(
                    [
                        {
                            "sample_id": event.sample_id,
                            "line_id": event.line_id,
                            "timestamp": event.first_timestamp,
                            "state": "forming",
                            "event_order": event.event_order,
                        },
                        {
                            "sample_id": event.sample_id,
                            "line_id": event.line_id,
                            "timestamp": event.activation_timestamp,
                            "state": "active",
                            "event_order": event.event_order,
                        },
                        {
                            "sample_id": event.sample_id,
                            "line_id": event.line_id,
                            "timestamp": resolved_break,
                            "state": "broken",
                            "event_order": event.event_order,
                        },
                    ]
                )
        if progress:
            progress(index + 1, total, f"{row['sample_id']} · {len(outcome_rows)} eventos")
    outcomes = pd.DataFrame(outcome_rows)
    states = pd.DataFrame(state_rows)
    if not states.empty:
        states = states.sort_values(["timestamp", "sample_id", "event_order", "state"])
    return outcomes, states
