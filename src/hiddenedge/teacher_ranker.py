from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from .trendline import TrendlineBreak


BASE_WINDOWS = (30, 45, 60, 90, 120, 180, 240, 360, 480, 600, 720, 960, 1200, 1440)
FEATURE_NAMES = (
    "direction_buy",
    "window",
    "span_bars",
    "first_anchor_bars_ago",
    "last_anchor_bars_ago",
    "slope_atr",
    "angle_degrees",
    "anchor_ma_margin_atr",
    "containment",
    "contacts",
    "effective_contact_clusters",
    "contact_span_ratio",
    "contact_spacing_score",
    "contact_error_range",
    "ma_side_ratio",
    "min_ma_margin_atr",
    "span_window_ratio",
    "early_anchor_ratio",
    "contact_density",
    "structure_count",
    "structure_span_ratio",
    "opposite_swing_prominence_atr",
    "length_contact_prior",
    "break_distance_atr",
    "ma_change_60_atr",
    "ma_change_240_atr",
    "ma_crossings_60",
    "ma_crossings_240",
    "directional_efficiency_60",
    "directional_efficiency_240",
    "near_ma_ratio_120",
)


@dataclass(frozen=True)
class RankedCandidate:
    candidate: TrendlineBreak
    probability: float
    angle_degrees: float


def _atr_scale(frame: pd.DataFrame) -> float:
    value = float((frame["high"] - frame["low"]).tail(60).median())
    return value if np.isfinite(value) and value > 0 else 0.25


def candidate_angle(candidate: TrendlineBreak, frame: pd.DataFrame) -> float:
    data = frame.tail(max(20, candidate.window))
    price_range = float(data["high"].max() - data["low"].min())
    if len(data) < 2 or not np.isfinite(price_range) or price_range <= 0:
        return 0.0
    normalized = abs(candidate.slope_points_per_bar) * (len(data) - 1) / price_range * (7 / 15)
    acute = float(np.degrees(np.arctan(normalized)))
    return acute if candidate.slope_points_per_bar >= 0 else 360.0 - acute


def candidate_features(candidate: TrendlineBreak, frame: pd.DataFrame) -> dict[str, float]:
    data = frame.reset_index(drop=True)
    current = len(data) - 1
    scale = _atr_scale(data)
    first = max(0, current - candidate.first_anchor_bars_ago)
    last = max(0, current - candidate.last_anchor_bars_ago)
    price_column = "high" if candidate.direction == "BUY" else "low"
    anchor_prices = data.iloc[[first, last]][price_column].to_numpy(dtype=float)
    anchor_ma = data.iloc[[first, last]]["ma200_m1"].to_numpy(dtype=float)
    signed_ma_margin = (
        float(np.nanmean(anchor_prices - anchor_ma))
        if candidate.direction == "BUY"
        else float(np.nanmean(anchor_ma - anchor_prices))
    )
    history = data.iloc[first : current + 1]
    offsets = np.arange(first, current + 1) - current
    line = candidate.line_at_break + candidate.slope_points_per_bar * offsets
    if candidate.direction == "BUY":
        containment = float(np.mean(history["high"].to_numpy(dtype=float) <= line + scale * 1.2))
        break_distance = float(data.iloc[current]["close"] - candidate.line_at_break)
    else:
        containment = float(np.mean(history["low"].to_numpy(dtype=float) >= line - scale * 1.2))
        break_distance = float(candidate.line_at_break - data.iloc[current]["close"])
    history_ma = history["ma200_m1"].to_numpy(dtype=float)
    valid_ma = np.isfinite(history_ma)
    if np.any(valid_ma):
        if candidate.direction == "BUY":
            ma_side_ratio = float(np.mean(line[valid_ma] > history_ma[valid_ma]))
            signed_ma_distances = line[valid_ma] - history_ma[valid_ma]
        else:
            ma_side_ratio = float(np.mean(line[valid_ma] < history_ma[valid_ma]))
            signed_ma_distances = history_ma[valid_ma] - line[valid_ma]
        min_ma_margin_atr = float(np.min(signed_ma_distances) / scale)
    else:
        ma_side_ratio = 0.0
        min_ma_margin_atr = -9.0
    contact_indices = sorted(
        current - bars_ago
        for bars_ago in candidate.contact_bars_ago
        if first <= current - bars_ago <= current
    )
    span = max(1, candidate.first_anchor_bars_ago - candidate.last_anchor_bars_ago)
    if len(contact_indices) >= 2:
        contact_span_ratio = (contact_indices[-1] - contact_indices[0]) / span
        gaps = np.diff(contact_indices).astype(float)
        contact_spacing_score = float(np.mean(gaps) / (np.std(gaps) + np.mean(gaps) + 1e-9))
    else:
        contact_span_ratio = 0.0
        contact_spacing_score = 0.0
    effective_contact_clusters = 0
    previous_contact = None
    for contact_index in contact_indices:
        if previous_contact is None or contact_index - previous_contact > 6:
            effective_contact_clusters += 1
        previous_contact = contact_index
    if contact_indices:
        contact_offsets = np.asarray(contact_indices) - current
        contact_line = candidate.line_at_break + candidate.slope_points_per_bar * contact_offsets
        contact_prices = data.iloc[contact_indices][price_column].to_numpy(dtype=float)
        contact_error_range = float(np.mean(np.abs(contact_prices - contact_line)) / scale)
    else:
        contact_error_range = 9.0
    structure_indices = sorted(
        current - bars_ago
        for bars_ago in candidate.structure_bars_ago
        if first <= current - bars_ago <= current
    )
    structure_span_ratio = (
        (structure_indices[-1] - structure_indices[0]) / span
        if len(structure_indices) >= 2
        else 0.0
    )
    anchor_segment = data.iloc[first : last + 1]
    if len(anchor_segment) >= 5:
        opposite_signal = (
            -anchor_segment["low"].to_numpy(dtype=float)
            if candidate.direction == "BUY"
            else anchor_segment["high"].to_numpy(dtype=float)
        )
        _, opposite_properties = find_peaks(
            opposite_signal,
            distance=max(2, len(anchor_segment) // 12),
            prominence=max(scale * 0.20, 0.05),
        )
        prominences = opposite_properties.get("prominences", np.asarray([], dtype=float))
        opposite_swing_prominence_atr = (
            float(np.max(prominences) / scale) if len(prominences) else 0.0
        )
    else:
        opposite_swing_prominence_atr = 0.0
    length_score = 1.0 - np.exp(-span / 240.0)
    contact_score = 1.0 - np.exp(-max(0, candidate.anchors - 1) / 2.0)
    length_contact_prior = float(
        0.50 * length_score
        + 0.25 * contact_score
        + 0.15 * np.clip(contact_span_ratio, 0, 1)
        + 0.10 * np.clip(contact_spacing_score, 0, 1)
    )

    def context_metrics(length: int) -> tuple[float, float, float]:
        segment = data.tail(length)
        close_values = segment["close"].to_numpy(dtype=float)
        ma_values = segment["ma200_m1"].to_numpy(dtype=float)
        if len(segment) < 2:
            return 0.0, 0.0, 0.0
        ma_change = float((ma_values[-1] - ma_values[0]) / scale)
        distance = close_values - ma_values
        band = 0.25 * scale
        state = 0
        crossings = 0
        for value in distance:
            new_state = 1 if value > band else -1 if value < -band else state
            if state and new_state and new_state != state:
                crossings += 1
            state = new_state
        path = float(np.sum(np.abs(np.diff(close_values))))
        efficiency = float(abs(close_values[-1] - close_values[0]) / max(path, 1e-9))
        return ma_change, float(crossings), efficiency

    ma_change_60, ma_crossings_60, efficiency_60 = context_metrics(60)
    ma_change_240, ma_crossings_240, efficiency_240 = context_metrics(240)
    near_segment = data.tail(120)
    near_ma_ratio_120 = float(
        np.mean(
            np.abs(
                near_segment["close"].to_numpy(dtype=float)
                - near_segment["ma200_m1"].to_numpy(dtype=float)
            )
            <= scale
        )
    )
    return {
        "direction_buy": float(candidate.direction == "BUY"),
        "window": float(candidate.window),
        "span_bars": float(candidate.first_anchor_bars_ago - candidate.last_anchor_bars_ago),
        "first_anchor_bars_ago": float(candidate.first_anchor_bars_ago),
        "last_anchor_bars_ago": float(candidate.last_anchor_bars_ago),
        "slope_atr": float(candidate.slope_points_per_bar / scale),
        "angle_degrees": candidate_angle(candidate, data),
        "anchor_ma_margin_atr": signed_ma_margin / scale,
        "containment": containment,
        "contacts": float(candidate.anchors),
        "effective_contact_clusters": float(effective_contact_clusters),
        "contact_span_ratio": float(contact_span_ratio),
        "contact_spacing_score": contact_spacing_score,
        "contact_error_range": contact_error_range,
        "ma_side_ratio": ma_side_ratio,
        "min_ma_margin_atr": min_ma_margin_atr,
        "span_window_ratio": float(span / max(1, candidate.window - 1)),
        "early_anchor_ratio": float(candidate.first_anchor_bars_ago / max(1, len(data) - 1)),
        "contact_density": float(len(contact_indices) / max(1, span)),
        "structure_count": float(len(structure_indices)),
        "structure_span_ratio": float(structure_span_ratio),
        "opposite_swing_prominence_atr": opposite_swing_prominence_atr,
        "length_contact_prior": length_contact_prior,
        "break_distance_atr": break_distance / scale,
        "ma_change_60_atr": ma_change_60,
        "ma_change_240_atr": ma_change_240,
        "ma_crossings_60": ma_crossings_60,
        "ma_crossings_240": ma_crossings_240,
        "directional_efficiency_60": efficiency_60,
        "directional_efficiency_240": efficiency_240,
        "near_ma_ratio_120": near_ma_ratio_120,
    }


def candidate_on_correct_ma_side(candidate: TrendlineBreak, frame: pd.DataFrame) -> bool:
    """Hard teacher rule for the entire drawn LT, not only its anchors."""
    data = frame.reset_index(drop=True)
    if data.empty:
        return False
    current = len(data) - 1
    first = max(0, current - candidate.first_anchor_bars_ago)
    indices = np.arange(first, current + 1)
    line = candidate.line_at_break + candidate.slope_points_per_bar * (indices - current)
    ma = data.iloc[first : current + 1]["ma200_m1"].to_numpy(dtype=float)
    valid = np.isfinite(ma)
    if not np.any(valid):
        return False
    return bool(
        np.all(line[valid] > ma[valid])
        if candidate.direction == "BUY"
        else np.all(line[valid] < ma[valid])
    )


def candidate_windows(length: int) -> tuple[int, ...]:
    values = [window for window in BASE_WINDOWS if window <= length]
    if length >= 20:
        values.append(length)
    return tuple(sorted(set(values)))


def prefer_coherent_extensions(
    features: pd.DataFrame,
    probabilities: np.ndarray,
) -> np.ndarray:
    """Promote a longer version only when it is the same LT and adds evidence."""
    adjusted = np.asarray(probabilities, dtype=float).copy()
    if len(features) < 2:
        return adjusted
    rows = features.reset_index(drop=True)
    base = adjusted.copy()
    for short_index, short in rows.iterrows():
        short_span = float(short["span_bars"])
        for long_index, long in rows.iterrows():
            if long_index == short_index:
                continue
            if float(long["direction_buy"]) != float(short["direction_buy"]):
                continue
            if float(long["span_bars"]) < short_span + 45:
                continue
            if float(long["first_anchor_bars_ago"]) < float(short["first_anchor_bars_ago"]) + 30:
                continue
            angle_error = abs(
                (float(long["angle_degrees"]) - float(short["angle_degrees"]) + 180.0)
                % 360.0
                - 180.0
            )
            if angle_error > 3.0:
                continue
            break_delta = float(long["break_distance_atr"]) - float(
                short["break_distance_atr"]
            )
            signed_line_difference = -break_delta if float(short["direction_buy"]) else break_delta
            break_line_error = abs(signed_line_difference)
            slope_error = float(long["slope_atr"]) - float(short["slope_atr"])
            overlap_error = abs(
                signed_line_difference
                - slope_error * float(short["first_anchor_bars_ago"])
            )
            if break_line_error > 1.0 or overlap_error > 1.25:
                continue
            if float(long["contacts"]) < float(short["contacts"]):
                continue
            if float(long["contact_span_ratio"]) + 0.05 < float(short["contact_span_ratio"]):
                continue
            if base[long_index] < base[short_index] - 0.18:
                continue
            adjusted[long_index] = max(adjusted[long_index], base[short_index] + 0.01)
    return adjusted


def _multiscale_pivots(values: np.ndarray, scale: float, *, maxima: bool) -> np.ndarray:
    found: set[int] = set()
    signal = values if maxima else -values
    for distance in (2, 4, 7, 11):
        for factor in (0.15, 0.30, 0.55, 0.85):
            pivots, _ = find_peaks(
                signal,
                distance=distance,
                prominence=max(scale * factor, 0.10),
            )
            found.update(int(index) for index in pivots)
    return np.asarray(sorted(found), dtype=int)


def _diverse_pivots(pivots: np.ndarray, limit: int = 44) -> np.ndarray:
    """Keep old and recent structure instead of silently discarding old extrema."""
    if len(pivots) <= limit:
        return pivots
    positions = np.linspace(0, len(pivots) - 1, limit, dtype=int)
    return pivots[np.unique(positions)]


def _structural_pivots(
    values: np.ndarray,
    scale: float,
    *,
    maxima: bool,
) -> np.ndarray:
    """Select meaningful swings, not every M1 miniswing."""
    if len(values) < 5:
        return np.asarray([], dtype=int)
    signal = values if maxima else -values
    distance = max(8, len(values) // 14)
    price_range = float(np.nanmax(values) - np.nanmin(values))
    prominence = max(scale * 1.25, price_range * 0.035, 0.10)
    pivots, _ = find_peaks(signal, distance=distance, prominence=prominence)
    return pivots.astype(int)


def generate_broad_candidates(
    frame: pd.DataFrame,
    direction: str,
    *,
    limit: int = 300,
) -> list[TrendlineBreak]:
    """Generate permissive causal LT proposals; the learned model performs selection."""
    normalized = "BUY" if direction.upper() in {"B", "BUY"} else "SELL"
    data = frame.reset_index(drop=True)
    scale = _atr_scale(data)
    candidates: list[TrendlineBreak] = []
    seen: set[tuple[int, int, str]] = set()
    for window in candidate_windows(len(data)):
        window_data = data.tail(window).reset_index(drop=True)
        if len(window_data) < 20:
            continue
        current = len(window_data) - 1
        history = window_data.iloc[:-1]
        if normalized == "BUY":
            pivots = _multiscale_pivots(
                history["high"].to_numpy(dtype=float), scale, maxima=True
            )
            price_column = "high"
        else:
            pivots = _multiscale_pivots(
                history["low"].to_numpy(dtype=float), scale, maxima=False
            )
            price_column = "low"
        pivots = _diverse_pivots(pivots)
        prices = history.iloc[pivots][price_column].to_numpy(dtype=float)
        ma_values = history.iloc[pivots]["ma200_m1"].to_numpy(dtype=float)
        allowed = prices > ma_values if normalized == "BUY" else prices < ma_values
        pivots, prices = pivots[allowed], prices[allowed]
        for left in range(len(pivots) - 1):
            for right in range(left + 1, len(pivots)):
                first, second = int(pivots[left]), int(pivots[right])
                span = second - first
                if span < 8:
                    continue
                slope = float((prices[right] - prices[left]) / span)
                if (normalized == "BUY" and slope >= 0) or (normalized == "SELL" and slope <= 0):
                    continue
                first_ago, last_ago = current - first, current - second
                key = (first_ago, last_ago, normalized)
                if key in seen:
                    continue
                seen.add(key)
                intercept = float(prices[left] - slope * first)
                expected = intercept + slope * pivots
                contacts = pivots[np.abs(prices - expected) <= scale * 1.15]
                # A teacher LT is a narrow interaction zone, not a line forced
                # through two exact ticks. Center it cheaply on nearby contacts;
                # the slope still comes from a real pair of causal pivots.
                if len(contacts) >= 3:
                    contact_mask = np.isin(pivots, contacts)
                    residual_shift = float(
                        np.median(prices[contact_mask] - expected[contact_mask])
                    )
                    intercept += residual_shift
                    expected = intercept + slope * pivots
                    contacts = pivots[np.abs(prices - expected) <= scale * 1.15]
                line_at_break = intercept + slope * current
                # Regla dura del profesor: la LT completa, desde su primer
                # anclaje hasta el punto evaluado, debe permanecer en el lado
                # correcto de la MA200. No basta con que solo sus dos pivotes
                # estén en ese lado.
                structure_values = window_data.iloc[first : current + 1][
                    "low" if normalized == "BUY" else "high"
                ].to_numpy(dtype=float)
                structure = _structural_pivots(
                    structure_values,
                    scale,
                    maxima=normalized != "BUY",
                ) + first
                close = float(window_data.iloc[current]["close"])
                margin = close - line_at_break if normalized == "BUY" else line_at_break - close
                candidate = TrendlineBreak(
                        found=True,
                        direction=normalized,
                        window=window,
                        slope_points_per_bar=slope,
                        anchors=max(2, int(len(contacts))),
                        first_anchor_bars_ago=first_ago,
                        last_anchor_bars_ago=last_ago,
                        line_at_break=line_at_break,
                        close_at_break=close,
                        break_margin=margin,
                        score=0.0,
                        contact_bars_ago=tuple(int(current - index) for index in contacts),
                        structure_bars_ago=tuple(int(current - index) for index in structure),
                    )
                if candidate_on_correct_ma_side(candidate, window_data):
                    candidates.append(candidate)
    candidates.sort(
        key=lambda item: (
            item.first_anchor_bars_ago - item.last_anchor_bars_ago,
            item.anchors,
            item.first_anchor_bars_ago,
        ),
        reverse=True,
    )
    return candidates[:limit]


def teacher_candidate(
    frame: pd.DataFrame,
    direction: str,
    first_timestamp: pd.Timestamp,
    first_price: float,
    second_timestamp: pd.Timestamp,
    second_price: float,
) -> TrendlineBreak | None:
    data = frame.reset_index(drop=True)
    if len(data) < 20:
        return None
    timestamps = data["timestamp"].astype("int64").to_numpy()
    first = int(np.argmin(np.abs(timestamps - pd.Timestamp(first_timestamp).value)))
    second = int(np.argmin(np.abs(timestamps - pd.Timestamp(second_timestamp).value)))
    if second <= first:
        return None
    current = len(data) - 1
    slope = float((second_price - first_price) / (second - first))
    line_at_break = float(second_price + slope * (current - second))
    scale = _atr_scale(data)
    price_column = "high" if direction == "BUY" else "low"
    segment = data.iloc[first : second + 1][price_column].to_numpy(dtype=float)
    line_segment = first_price + slope * np.arange(len(segment))
    contacts = np.flatnonzero(np.abs(segment - line_segment) <= scale * 0.9) + first
    close = float(data.iloc[current]["close"])
    margin = close - line_at_break if direction == "BUY" else line_at_break - close
    return TrendlineBreak(
        found=True,
        direction=direction,
        window=min(360, max(30, current - first + 1)),
        slope_points_per_bar=slope,
        anchors=max(2, int(len(contacts))),
        first_anchor_bars_ago=current - first,
        last_anchor_bars_ago=current - second,
        line_at_break=line_at_break,
        close_at_break=close,
        break_margin=margin,
        score=0.0,
        contact_bars_ago=tuple(int(current - index) for index in contacts),
    )


def rank_candidates(model: object, frame: pd.DataFrame, candidates: list[TrendlineBreak]) -> list[RankedCandidate]:
    if not candidates:
        return []
    features = pd.DataFrame([candidate_features(candidate, frame) for candidate in candidates])
    model_features = tuple(getattr(model, "feature_names_in_", FEATURE_NAMES))
    probabilities = model.predict_proba(features[list(model_features)])[:, 1]
    # Regla explícita del profesor: a igualdad de calidad, más longitud y más
    # contactos distribuidos aumentan la fiabilidad, sin convertirlo en filtro duro.
    probabilities = 0.90 * probabilities + 0.10 * features["length_contact_prior"].to_numpy()
    probabilities = prefer_coherent_extensions(features, probabilities)
    ranked = [
        RankedCandidate(candidate, float(probability), candidate_angle(candidate, frame))
        for candidate, probability in zip(candidates, probabilities)
    ]
    ordered = sorted(ranked, key=lambda item: item.probability, reverse=True)
    diverse: list[RankedCandidate] = []
    deferred: list[RankedCandidate] = []
    scale = _atr_scale(frame)
    for item in ordered:
        duplicate = any(
            abs(item.angle_degrees - selected.angle_degrees) <= 3.0
            and abs(item.candidate.line_at_break - selected.candidate.line_at_break) <= scale
            and abs(
                item.candidate.first_anchor_bars_ago
                - selected.candidate.first_anchor_bars_ago
            ) <= 20
            for selected in diverse
        )
        (deferred if duplicate else diverse).append(item)
    return diverse + deferred
