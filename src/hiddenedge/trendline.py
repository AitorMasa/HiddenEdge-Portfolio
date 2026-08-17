from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy.signal import find_peaks


@dataclass
class TrendlineBreak:
    found: bool = False
    direction: str = ""
    window: int = 0
    slope_points_per_bar: float = 0.0
    anchors: int = 0
    first_anchor_bars_ago: int = 0
    last_anchor_bars_ago: int = 0
    line_at_break: float = 0.0
    close_at_break: float = 0.0
    break_margin: float = 0.0
    score: float = float("-inf")
    contact_bars_ago: tuple[int, ...] = ()
    structure_bars_ago: tuple[int, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _candidates_for_window(frame: pd.DataFrame, direction: str, window: int) -> list[TrendlineBreak]:
    data = frame.tail(window).reset_index(drop=True)
    if len(data) < 20:
        return []

    current = len(data) - 1
    previous = current - 1
    history = data.iloc[:-1]
    typical_range = float((history["high"] - history["low"]).tail(60).median())
    if not np.isfinite(typical_range) or typical_range <= 0:
        return []
    contact_tolerance = max(typical_range * 0.80, 0.25)
    containment_tolerance = contact_tolerance * 1.5
    prominence = max(typical_range * 0.35, 0.25)

    if direction == "BUY":
        pivot_indices, _ = find_peaks(history["high"].to_numpy(), distance=3, prominence=prominence)
        pivot_prices = history.loc[pivot_indices, "high"].to_numpy()
        pivot_allowed = pivot_prices > history.loc[pivot_indices, "ma200_m1"].to_numpy()
        desired_slope = lambda value: value < 0
    else:
        pivot_indices, _ = find_peaks(-history["low"].to_numpy(), distance=3, prominence=prominence)
        pivot_prices = history.loc[pivot_indices, "low"].to_numpy()
        pivot_allowed = pivot_prices < history.loc[pivot_indices, "ma200_m1"].to_numpy()
        desired_slope = lambda value: value > 0

    pivot_indices = pivot_indices[pivot_allowed]
    pivot_prices = pivot_prices[pivot_allowed]
    if len(pivot_indices) < 2:
        return []

    # Limitar combinaciones manteniendo longitudes variables.
    pivot_indices = pivot_indices[-16:]
    if direction == "BUY":
        pivot_prices = history.loc[pivot_indices, "high"].to_numpy()
    else:
        pivot_prices = history.loc[pivot_indices, "low"].to_numpy()

    candidates: list[TrendlineBreak] = []
    for left in range(len(pivot_indices) - 1):
        for right in range(left + 1, len(pivot_indices)):
            i, j = int(pivot_indices[left]), int(pivot_indices[right])
            if j - i < 8:
                continue
            slope = float((pivot_prices[right] - pivot_prices[left]) / (j - i))
            if not desired_slope(slope):
                continue
            intercept = float(pivot_prices[left] - slope * i)
            line_previous = intercept + slope * previous
            line_current = intercept + slope * current

            if direction == "BUY":
                crossed = data.loc[previous, "close"] <= line_previous + contact_tolerance and data.loc[current, "close"] > line_current
                correct_ma_side = data.loc[current, "close"] > data.loc[current, "ma200_m1"]
                segment = history.loc[i:previous, "high"].to_numpy()
                line_segment = intercept + slope * np.arange(i, previous + 1)
                containment = float(np.mean(segment <= line_segment + containment_tolerance))
                break_margin = float(data.loc[current, "close"] - line_current)
            else:
                crossed = data.loc[previous, "close"] >= line_previous - contact_tolerance and data.loc[current, "close"] < line_current
                correct_ma_side = data.loc[current, "close"] < data.loc[current, "ma200_m1"]
                segment = history.loc[i:previous, "low"].to_numpy()
                line_segment = intercept + slope * np.arange(i, previous + 1)
                containment = float(np.mean(segment >= line_segment - containment_tolerance))
                break_margin = float(line_current - data.loc[current, "close"])
            if not crossed or not correct_ma_side or containment < 0.70:
                continue

            expected = intercept + slope * pivot_indices
            contacts = np.abs(pivot_prices - expected) <= contact_tolerance
            contact_ids = pivot_indices[contacts]
            if len(contact_ids) < 2:
                continue
            # Todos los puntos realmente usados deben respetar la MA200 M1.
            if direction == "BUY":
                points_allowed = history.loc[contact_ids, "high"].to_numpy() > history.loc[contact_ids, "ma200_m1"].to_numpy()
            else:
                points_allowed = history.loc[contact_ids, "low"].to_numpy() < history.loc[contact_ids, "ma200_m1"].to_numpy()
            if not bool(np.all(points_allowed)):
                continue

            # La estructura opuesta es la secuencia contextual que el profesor
            # representa con cuadrados: mínimos para BUY y máximos para SELL.
            structure_span = max(1, previous - contact_ids[0] + 1)
            structure_distance = max(8, structure_span // 14)
            structure_prominence = max(prominence * 1.25, 0.10)
            if direction == "BUY":
                structure_ids, _ = find_peaks(
                    -history["low"].to_numpy(),
                    distance=structure_distance,
                    prominence=structure_prominence,
                )
            else:
                structure_ids, _ = find_peaks(
                    history["high"].to_numpy(),
                    distance=structure_distance,
                    prominence=structure_prominence,
                )
            structure_ids = structure_ids[
                (structure_ids >= contact_ids[0]) & (structure_ids <= previous)
            ]

            span = int(contact_ids[-1] - contact_ids[0])
            score = float(len(contact_ids) * 2 + containment + min(span / 60, 3) + min(break_margin / contact_tolerance, 3))
            candidates.append(
                TrendlineBreak(
                    found=True,
                    direction=direction,
                    window=window,
                    slope_points_per_bar=slope,
                    anchors=int(len(contact_ids)),
                    first_anchor_bars_ago=int(current - contact_ids[0]),
                    last_anchor_bars_ago=int(current - contact_ids[-1]),
                    line_at_break=line_current,
                    close_at_break=float(data.loc[current, "close"]),
                    break_margin=break_margin,
                    score=score,
                    contact_bars_ago=tuple(int(current - index) for index in contact_ids),
                    structure_bars_ago=tuple(int(current - index) for index in structure_ids),
                )
            )
    return candidates


def _candidate_for_window(frame: pd.DataFrame, direction: str, window: int) -> TrendlineBreak:
    candidates = _candidates_for_window(frame, direction, window)
    if not candidates:
        return TrendlineBreak(direction=direction)
    return max(candidates, key=lambda candidate: candidate.score)


def detect_trendline_break(
    frame: pd.DataFrame,
    direction: str,
    windows: tuple[int, ...] = (30, 45, 60, 90, 120, 180, 240, 360),
) -> TrendlineBreak:
    """Detect a causal M1 trendline break at the final row of ``frame``."""
    normalized = direction.upper().strip()
    if normalized in {"B", "BUY"}:
        normalized = "BUY"
    elif normalized in {"S", "SELL"}:
        normalized = "SELL"
    else:
        raise ValueError(f"Dirección desconocida: {direction}")
    candidates = [_candidate_for_window(frame, normalized, window) for window in windows]
    return max(candidates, key=lambda candidate: candidate.score)


def detect_trendline_break_candidates(
    frame: pd.DataFrame,
    direction: str,
    windows: tuple[int, ...] = (30, 45, 60, 90, 120, 180, 240, 360),
    limit: int = 3,
) -> list[TrendlineBreak]:
    """Return the best visually distinct causal candidates at the final row."""
    normalized = direction.upper().strip()
    if normalized in {"B", "BUY"}:
        normalized = "BUY"
    elif normalized in {"S", "SELL"}:
        normalized = "SELL"
    else:
        raise ValueError(f"Dirección desconocida: {direction}")

    all_candidates: list[TrendlineBreak] = []
    for window in windows:
        all_candidates.extend(_candidates_for_window(frame, normalized, window))
    ranked = sorted(all_candidates, key=lambda candidate: candidate.score, reverse=True)
    if not ranked:
        return []

    typical_range = float((frame["high"] - frame["low"]).tail(60).median())
    price_tolerance = max(typical_range * 0.80, 0.25)
    selected: list[TrendlineBreak] = []
    for candidate in ranked:
        distinct = True
        for existing in selected:
            lookback = min(
                120,
                candidate.first_anchor_bars_ago,
                existing.first_anchor_bars_ago,
            )
            candidate_back = candidate.line_at_break - candidate.slope_points_per_bar * lookback
            existing_back = existing.line_at_break - existing.slope_points_per_bar * lookback
            same_projection = (
                abs(candidate.line_at_break - existing.line_at_break) <= price_tolerance
                and abs(candidate_back - existing_back) <= price_tolerance * 1.5
            )
            same_origin = abs(
                candidate.first_anchor_bars_ago - existing.first_anchor_bars_ago
            ) <= 15
            if same_projection and same_origin:
                distinct = False
                break
        if distinct:
            selected.append(candidate)
        if len(selected) >= limit:
            break
    return selected
