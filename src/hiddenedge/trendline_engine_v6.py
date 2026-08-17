"""V6 trendline selection, evolving families and causal execution state."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .teacher_ranker import RankedCandidate, candidate_features, rank_candidates


MIN_SPAN_BARS = 40


def rank_candidates_v6(
    base_model: object,
    selector_bundle: dict[str, object],
    frame: pd.DataFrame,
    candidates: list,
) -> list[RankedCandidate]:
    eligible = [
        candidate
        for candidate in candidates
        if candidate.first_anchor_bars_ago - candidate.last_anchor_bars_ago >= MIN_SPAN_BARS
    ]
    if not eligible:
        return []
    base_ranked = rank_candidates(base_model, frame, eligible)
    base_scores = {id(item.candidate): item.probability for item in base_ranked}
    base_angles = {id(item.candidate): item.angle_degrees for item in base_ranked}
    rows = []
    raw_features = []
    for candidate in eligible:
        features = candidate_features(candidate, frame)
        raw_features.append(features)
        row = {f"feature_{name}": value for name, value in features.items()}
        row["teacher_score"] = base_scores[id(candidate)]
        rows.append(row)
    selector = selector_bundle["model"]
    names = selector_bundle["feature_names"]
    probabilities = selector.predict_proba(pd.DataFrame(rows)[names])[:, 1]

    # Causal priors taught repeatedly by the professor. The model still ranks
    # geometry; these small adjustments break ties in favour of long, supported
    # structures and against lines formed inside a choppy MA regime.
    adjusted = []
    for probability, features, candidate in zip(probabilities, raw_features, eligible):
        span_bonus = 0.035 * min(1.0, float(features["span_bars"]) / 480.0)
        cluster_bonus = 0.018 * min(3.0, max(0.0, float(features["effective_contact_clusters"]) - 2.0))
        choppy = (
            float(features["ma_crossings_240"]) >= 8
            and float(features["directional_efficiency_240"]) < 0.035
        )
        trend_conflict = (
            candidate.direction == "BUY" and float(features["ma_change_240_atr"]) < -4.0
        ) or (
            candidate.direction == "SELL" and float(features["ma_change_240_atr"]) > 4.0
        )
        penalty = 0.08 * choppy + 0.06 * trend_conflict
        adjusted.append(float(np.clip(probability + span_bonus + cluster_bonus - penalty, 0.0, 1.0)))
    ranked = [
        RankedCandidate(candidate, probability, base_angles[id(candidate)])
        for candidate, probability in zip(eligible, adjusted)
    ]
    return sorted(ranked, key=lambda item: item.probability, reverse=True)


def _angle_error(first: float, second: float) -> float:
    return abs((first - second + 180.0) % 360.0 - 180.0)


def _line_value(event: pd.Series, timestamp: pd.Timestamp) -> float:
    minutes = (timestamp - pd.Timestamp(event["break_timestamp"])).total_seconds() / 60.0
    return float(event["line_at_break"]) + float(event["slope_points_per_bar"]) * minutes


def _contact_set(event: pd.Series) -> set[pd.Timestamp]:
    return {
        pd.Timestamp(value)
        for value in str(event.get("contact_timestamps", "")).split("|")
        if value and value != "nan"
    }


def _contact_clusters(event: pd.Series) -> int:
    values = sorted(_contact_set(event))
    clusters = 0
    previous = None
    for value in values:
        if previous is None or value - previous > pd.Timedelta(minutes=6):
            clusters += 1
        previous = value
    return clusters


def same_evolving_family(first: pd.Series, second: pd.Series, scale: float) -> bool:
    if str(first["direction"]) != str(second["direction"]):
        return False
    overlap_start = max(pd.Timestamp(first["first_timestamp"]), pd.Timestamp(second["first_timestamp"]))
    overlap_end = min(pd.Timestamp(first["break_timestamp"]), pd.Timestamp(second["break_timestamp"]))
    if overlap_end < overlap_start:
        return False
    shared_contacts = len(_contact_set(first) & _contact_set(second))
    angle_error = _angle_error(float(first["angle_degrees"]), float(second["angle_degrees"]))
    errors = [
        abs(_line_value(first, timestamp) - _line_value(second, timestamp))
        for timestamp in (overlap_start, overlap_end)
    ]
    nearby_zone = max(errors) <= 4.0 * scale and angle_error <= 8.0
    shared_structure = shared_contacts >= 1 and angle_error <= 11.0 and min(errors) <= 5.0 * scale
    return bool(nearby_zone or shared_structure)


def consolidate_evolving_families(
    events: pd.DataFrame, frame: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Union transitive repaintings and keep the strongest long representation."""
    if events.empty:
        return events.copy(), events.copy()
    scale = float((frame["high"] - frame["low"]).median())
    scale = scale if np.isfinite(scale) and scale > 0 else 0.25
    chronological = events.sort_values("break_timestamp").reset_index(drop=True).copy()
    parent = list(range(len(chronological)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    for right in range(len(chronological)):
        for left in range(right):
            if same_evolving_family(chronological.iloc[left], chronological.iloc[right], scale):
                union(left, right)

    groups: dict[int, list[int]] = {}
    for index in range(len(chronological)):
        groups.setdefault(find(index), []).append(index)
    ordered = sorted(groups.values(), key=lambda members: min(members))
    chronological["family_id"] = ""
    chronological["family_occurrence"] = 0
    representatives = []
    for number, members in enumerate(ordered, start=1):
        family_id = f"LT-{number:03d}"
        chronological.loc[members, "family_id"] = family_id
        chronological.loc[members, "family_occurrence"] = np.arange(1, len(members) + 1)

        def quality(index: int) -> tuple[float, ...]:
            event = chronological.iloc[index]
            span = (
                pd.Timestamp(event["break_timestamp"]) - pd.Timestamp(event["first_timestamp"])
            ).total_seconds() / 60.0
            return (
                # The v6 selector already combines length, contacts and human
                # preference. Use it first so an old noisy crossing cannot
                # replace the later clean trigger merely by having more raw
                # M1 touches.
                float(event.get("selector_score", event.get("teacher_score", 0.0))),
                float(_contact_clusters(event)),
                span,
                float(event.get("contacts", 0)),
            )

        representatives.append(max(members, key=quality))
    selected = chronological.iloc[representatives].copy()
    family_sizes = {
        f"LT-{number:03d}": len(members) for number, members in enumerate(ordered, start=1)
    }
    selected["family_detections"] = selected["family_id"].map(family_sizes).astype(int)
    # Display/order by the earliest anchor, as requested by the professor.
    selected = selected.sort_values(["first_timestamp", "break_timestamp"]).reset_index(drop=True)
    return chronological, selected


@dataclass
class TradeState:
    event: pd.Series
    exit_timestamp: pd.Timestamp | None
    failed_fast: bool


def _trade_exit(event: pd.Series, frame: pd.DataFrame) -> TradeState:
    start = pd.Timestamp(event["break_timestamp"])
    future = frame.loc[frame["timestamp"] > start]
    entry = float(event["break_price"])
    scale = float((frame["high"] - frame["low"]).median())
    scale = scale if np.isfinite(scale) and scale > 0 else 0.25
    best = 0.0
    wrong_ma_closes = 0
    for _, candle in future.iterrows():
        timestamp = pd.Timestamp(candle["timestamp"])
        elapsed = (timestamp - start).total_seconds() / 60.0
        close = float(candle["close"])
        if str(event["direction"]) == "BUY":
            best = max(best, float(candle["high"]) - entry)
            wrong_ma_closes = wrong_ma_closes + 1 if close < float(candle["ma200_m1"]) else 0
        else:
            best = max(best, entry - float(candle["low"]))
            wrong_ma_closes = wrong_ma_closes + 1 if close > float(candle["ma200_m1"]) else 0
        # The broken LT is an entry trigger, not the permanent stop. Require a
        # sustained loss of the MA context; a one-candle recross is common and
        # must not manufacture extra entries later in a trend.
        invalid = wrong_ma_closes >= 3
        if invalid:
            fast = elapsed <= 30.0 and best < scale
            return TradeState(event, timestamp, fast)
    return TradeState(event, None, False)


def apply_causal_execution_state(
    families: pd.DataFrame, frame: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Allow one position, suppress retries and lock after three fast failures."""
    if families.empty:
        return families.copy(), families.copy()
    candidates = families.sort_values("break_timestamp").reset_index(drop=True)
    accepted = []
    audit = []
    active: TradeState | None = None
    failures = 0
    locked = False
    for _, event in candidates.iterrows():
        timestamp = pd.Timestamp(event["break_timestamp"])
        if active is not None and active.exit_timestamp is not None and active.exit_timestamp <= timestamp:
            failures += int(active.failed_fast)
            locked = failures >= 3
            active = None
        reason = "accepted"
        if locked:
            reason = "range_lock"
        elif active is not None:
            reason = "position_already_open"
        if reason == "accepted":
            accepted.append(event)
            active = _trade_exit(event, frame)
        row = event.to_dict()
        row["execution_decision"] = reason
        row["failures_before_event"] = failures
        audit.append(row)
    return pd.DataFrame(audit), pd.DataFrame(accepted).reset_index(drop=True)
