"""Causal v5 selection and consolidation for teacher-style trendlines."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .teacher_ranker import RankedCandidate, candidate_features, rank_candidates


MIN_SPAN_BARS = 40


def rank_candidates_v5(
    base_model: object,
    selector_bundle: dict[str, object],
    frame: pd.DataFrame,
    candidates: list,
) -> list[RankedCandidate]:
    """Rerank causal proposals using direct unseen-session teacher reviews."""
    eligible = [
        candidate
        for candidate in candidates
        if candidate.first_anchor_bars_ago - candidate.last_anchor_bars_ago >= MIN_SPAN_BARS
    ]
    if not eligible:
        return []
    base_ranked = rank_candidates(base_model, frame, eligible)
    base_scores = {id(item.candidate): item.probability for item in base_ranked}
    rows = []
    for candidate in eligible:
        row = {f"feature_{name}": value for name, value in candidate_features(candidate, frame).items()}
        row["teacher_score"] = base_scores[id(candidate)]
        rows.append(row)
    selector = selector_bundle["model"]
    feature_names = selector_bundle["feature_names"]
    probabilities = selector.predict_proba(pd.DataFrame(rows)[feature_names])[:, 1]
    ranked = [
        RankedCandidate(candidate, float(probability), next(
            item.angle_degrees for item in base_ranked if item.candidate is candidate
        ))
        for candidate, probability in zip(eligible, probabilities)
    ]
    return sorted(ranked, key=lambda item: item.probability, reverse=True)


def _angle_error(first: float, second: float) -> float:
    return abs((first - second + 180.0) % 360.0 - 180.0)


def _line_value(event: pd.Series, timestamp: pd.Timestamp) -> float:
    minutes = (timestamp - pd.Timestamp(event["break_timestamp"])).total_seconds() / 60.0
    return float(event["line_at_break"]) + float(event["slope_points_per_bar"]) * minutes


def same_line_family(first: pd.Series, second: pd.Series, tolerance: float) -> bool:
    """Decide if two detections are repaint/extensions of one active LT."""
    if str(first["direction"]) != str(second["direction"]):
        return False
    # Teacher LT are interaction zones, not tick-perfect rays. Nearby repaintings
    # with a slightly different slope still belong to the same evolving setup.
    if _angle_error(float(first["angle_degrees"]), float(second["angle_degrees"])) > 5.5:
        return False
    overlap_start = max(pd.Timestamp(first["first_timestamp"]), pd.Timestamp(second["first_timestamp"]))
    overlap_end = min(pd.Timestamp(first["break_timestamp"]), pd.Timestamp(second["break_timestamp"]))
    if overlap_end < overlap_start:
        return False
    errors = [
        abs(_line_value(first, timestamp) - _line_value(second, timestamp))
        for timestamp in (overlap_start, overlap_end)
    ]
    return max(errors) <= tolerance


def consolidate_line_families(events: pd.DataFrame, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Keep one evolving identity for repeated detections of the same LT."""
    if events.empty:
        return events.copy(), events.copy()
    scale = float((frame["high"] - frame["low"]).median())
    scale = scale if np.isfinite(scale) and scale > 0 else 0.25
    tolerance = 3.0 * scale
    chronological = events.sort_values("break_timestamp").reset_index(drop=True).copy()
    families: list[list[int]] = []
    representatives: list[int] = []
    for index, event in chronological.iterrows():
        family_index = next(
            (
                position
                for position, representative in enumerate(representatives)
                if same_line_family(chronological.iloc[representative], event, tolerance)
            ),
            None,
        )
        if family_index is None:
            families.append([index])
            representatives.append(index)
        else:
            families[family_index].append(index)
            current = chronological.iloc[representatives[family_index]]
            # Prefer the version with more historical context and distributed
            # contacts; score only breaks a near tie.
            current_key = (
                pd.Timestamp(current["break_timestamp"]) - pd.Timestamp(current["first_timestamp"]),
                int(current["contacts"]),
                float(current.get("selector_score", current.get("teacher_score", 0.0))),
            )
            event_key = (
                pd.Timestamp(event["break_timestamp"]) - pd.Timestamp(event["first_timestamp"]),
                int(event["contacts"]),
                float(event.get("selector_score", event.get("teacher_score", 0.0))),
            )
            if event_key > current_key:
                representatives[family_index] = index
    chronological["family_id"] = ""
    chronological["family_occurrence"] = 0
    for number, members in enumerate(families, start=1):
        chronological.loc[members, "family_id"] = f"LT-{number:03d}"
        chronological.loc[members, "family_occurrence"] = np.arange(1, len(members) + 1)
    selected = chronological.iloc[representatives].copy().sort_values("break_timestamp")
    family_sizes = {f"LT-{number:03d}": len(members) for number, members in enumerate(families, start=1)}
    selected["family_detections"] = selected["family_id"].map(family_sizes).astype(int)
    return chronological, selected.reset_index(drop=True)
