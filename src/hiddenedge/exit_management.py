from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ExitPolicy:
    name: str
    target_r: float | None = None
    break_even_trigger_r: float | None = None
    max_minutes: int | None = None


def event_key(frame: pd.DataFrame) -> pd.Series:
    return frame["sample_id"].astype(str) + "|" + frame["line_id"].astype(str)


def apply_outcome_audit(outcomes: pd.DataFrame, audit: pd.DataFrame) -> pd.DataFrame:
    """Apply the latest human review without changing the source outcome file."""
    result = outcomes.copy()
    result["event_key"] = event_key(result)
    result["review"] = "unreviewed"
    result["effective_entry_price"] = pd.to_numeric(result["entry_price"], errors="coerce").astype(float)
    result["effective_stop_price"] = pd.to_numeric(result["stop_price"], errors="coerce").astype(float)
    if not audit.empty:
        reviews = audit.copy()
        reviews["reviewed_at_utc"] = pd.to_datetime(reviews["reviewed_at_utc"], errors="coerce")
        reviews = reviews.sort_values("reviewed_at_utc").drop_duplicates("event_key", keep="last")
        reviews = reviews.set_index("event_key")
        result["review"] = result["event_key"].map(reviews["review"]).fillna("unreviewed")
        corrected_entry = pd.to_numeric(
            result["event_key"].map(reviews["corrected_entry_price"]), errors="coerce"
        )
        corrected_stop = pd.to_numeric(
            result["event_key"].map(reviews["corrected_stop_price"]), errors="coerce"
        )
        reviewed = result["review"].isin(["correct", "corrected"])
        result.loc[reviewed & corrected_entry.notna(), "effective_entry_price"] = corrected_entry
        result.loc[reviewed & corrected_stop.notna(), "effective_stop_price"] = corrected_stop
    result["direction_sign"] = np.where(result["direction"].eq("BUY"), 1.0, -1.0)
    result["effective_risk_points"] = result["direction_sign"] * (
        result["effective_entry_price"] - result["effective_stop_price"]
    )
    result["eligible_for_exit_model"] = (
        result["review"].ne("not_an_operation")
        & result["effective_entry_price"].notna()
        & result["effective_stop_price"].notna()
        & result["effective_risk_points"].gt(0)
    )
    return result


def assign_temporal_splits(
    outcomes: pd.DataFrame,
    train_fraction: float = 0.60,
    validation_fraction: float = 0.20,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split whole samples chronologically; events from one chart never leak across splits."""
    frame = outcomes.copy()
    frame["break_timestamp"] = pd.to_datetime(frame["break_timestamp"])
    samples = (
        frame.groupby("sample_id", as_index=False)["break_timestamp"]
        .min()
        .sort_values(["break_timestamp", "sample_id"])
        .reset_index(drop=True)
    )
    count = len(samples)
    train_end = max(1, min(count, int(np.floor(count * train_fraction))))
    validation_end = max(train_end, min(count, int(np.floor(count * (train_fraction + validation_fraction)))))
    samples["split"] = "test"
    samples.loc[: train_end - 1, "split"] = "train"
    if validation_end > train_end:
        samples.loc[train_end : validation_end - 1, "split"] = "validation"
    frame["split"] = frame["sample_id"].map(samples.set_index("sample_id")["split"])
    return frame, samples


def _path_for_event(row: pd.Series, market: pd.DataFrame) -> pd.DataFrame:
    start = pd.Timestamp(row["break_timestamp"])
    end = pd.Timestamp(row["session_end"])
    path = market.loc[(market.index > start) & (market.index < end)].reset_index()
    if "timestamp" not in path.columns and "index" in path.columns:
        path = path.rename(columns={"index": "timestamp"})
    return path


def _r_close(close: np.ndarray, entry: float, risk: float, sign: float) -> np.ndarray:
    return sign * (close - entry) / risk


def _stop_mask(path: pd.DataFrame, direction: str, stop: float) -> np.ndarray:
    return (
        path["low"].to_numpy(dtype=float) <= stop
        if direction == "BUY"
        else path["high"].to_numpy(dtype=float) >= stop
    )


def build_sequential_dataset(
    outcomes: pd.DataFrame,
    market: pd.DataFrame,
    percentile_reference: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Create causal M1 states. Columns prefixed target_ deliberately use future data."""
    rows: list[pd.DataFrame] = []
    eligible = outcomes.loc[outcomes["eligible_for_exit_model"]].copy()
    for _, event in eligible.iterrows():
        path = _path_for_event(event, market)
        if path.empty:
            continue
        entry = float(event["effective_entry_price"])
        stop = float(event["effective_stop_price"])
        risk = float(event["effective_risk_points"])
        sign = float(event["direction_sign"])
        direction = str(event["direction"])
        stop_hits = _stop_mask(path, direction, stop)
        if stop_hits.any():
            path = path.iloc[: int(np.flatnonzero(stop_hits)[0]) + 1].copy()
            stop_hits = _stop_mask(path, direction, stop)
        else:
            path = path.copy()

        close = path["close"].to_numpy(dtype=float)
        favorable = (
            path["high"].to_numpy(dtype=float) - entry
            if direction == "BUY"
            else entry - path["low"].to_numpy(dtype=float)
        ) / risk
        adverse = (
            entry - path["low"].to_numpy(dtype=float)
            if direction == "BUY"
            else path["high"].to_numpy(dtype=float) - entry
        ) / risk
        current_r = _r_close(close, entry, risk, sign)
        running_mfe = np.maximum.accumulate(favorable)
        running_mae = np.maximum.accumulate(adverse)
        close_series = pd.Series(close)
        ma = (
            path["ma200_m1"].to_numpy(dtype=float)
            if "ma200_m1" in path
            else np.full(len(path), np.nan)
        )
        frame = pd.DataFrame(
            {
                "event_key": event["event_key"],
                "sample_id": event["sample_id"],
                "line_id": event["line_id"],
                "event_order": event["event_order"],
                "split": event["split"],
                "timestamp": pd.to_datetime(path["timestamp"]),
                "direction": direction,
                "source": event["source"],
                "break_source": event["break_source"],
                "minutes_since_entry": np.arange(1, len(path) + 1),
                "entry_price": entry,
                "initial_stop_price": stop,
                "initial_risk_points": risk,
                "open": path["open"].to_numpy(dtype=float),
                "high": path["high"].to_numpy(dtype=float),
                "low": path["low"].to_numpy(dtype=float),
                "close": close,
                "volume": path["volume"].to_numpy(dtype=float),
                "ma200_m1": ma,
                "current_r": current_r,
                "running_mfe_r": running_mfe,
                "running_mae_r": running_mae,
                "drawdown_from_mfe_r": running_mfe - current_r,
                "distance_to_ma_r": sign * (close - ma) / risk,
                "ma_slope_5_r": sign * (pd.Series(ma) - pd.Series(ma).shift(5)) / risk,
                "return_1_risk": sign * close_series.diff().fillna(close[0] - entry) / risk,
                "return_5_risk": sign * (close_series - close_series.shift(5).fillna(entry)) / risk,
                "return_15_risk": sign * (close_series - close_series.shift(15).fillna(entry)) / risk,
                "range_5_risk": (
                    path["high"].rolling(5, min_periods=1).max()
                    - path["low"].rolling(5, min_periods=1).min()
                ) / risk,
                "range_15_risk": (
                    path["high"].rolling(15, min_periods=1).max()
                    - path["low"].rolling(15, min_periods=1).min()
                ) / risk,
                "be_eligible_0_5r": running_mfe >= 0.5,
                "initial_stop_hit": stop_hits,
            }
        )
        if percentile_reference is not None and not percentile_reference.empty:
            percentile_features = _percentile_features(
                market, pd.DatetimeIndex(frame["timestamp"]), sign, percentile_reference
            )
            for name, values in percentile_features.items():
                frame[name] = values
        # Targets are kept visibly separate from causal features.
        terminal_r = -1.0 if bool(stop_hits[-1]) else float(current_r[-1])
        frame["target_hold_to_session_r"] = terminal_r
        frame["target_future_max_r"] = np.maximum.accumulate(favorable[::-1])[::-1]
        rows.append(frame)
    sequential = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    return add_decision_targets(sequential) if not sequential.empty else sequential


def add_decision_targets(
    sequential: pd.DataFrame,
    horizon_minutes: int = 30,
) -> pd.DataFrame:
    """Add hindsight action values for training; none are valid model inputs."""
    frame = sequential.copy()
    frame["decision_available"] = ~frame["initial_stop_hit"].astype(bool)
    frame["target_close_now_r"] = frame["current_r"].astype(float)
    frame["target_hold_30m_r"] = np.nan
    frame["target_be_30m_r"] = np.nan
    for _, positions in frame.groupby("event_key", sort=False).groups.items():
        indices = np.asarray(list(positions), dtype=int)
        group = frame.loc[indices]
        current_r = group["current_r"].to_numpy(dtype=float)
        stop_hits = group["initial_stop_hit"].to_numpy(dtype=bool)
        highs = group["high"].to_numpy(dtype=float)
        lows = group["low"].to_numpy(dtype=float)
        entry = float(group["entry_price"].iloc[0])
        direction = str(group["direction"].iloc[0])
        be_eligible = group["be_eligible_0_5r"].to_numpy(dtype=bool)
        hold_values = np.empty(len(group), dtype=float)
        be_values = np.full(len(group), np.nan, dtype=float)
        for position in range(len(group)):
            if stop_hits[position]:
                hold_values[position] = -1.0
                continue
            end = min(len(group) - 1, position + horizon_minutes)
            future = slice(position + 1, end + 1)
            hold_values[position] = -1.0 if stop_hits[future].any() else current_r[end]
            if be_eligible[position]:
                be_hit = (
                    (lows[future] <= entry).any()
                    if direction == "BUY"
                    else (highs[future] >= entry).any()
                )
                be_values[position] = 0.0 if be_hit else current_r[end]
        frame.loc[indices, "target_hold_30m_r"] = hold_values
        frame.loc[indices, "target_be_30m_r"] = be_values
    values = frame[["target_hold_30m_r", "target_be_30m_r", "target_close_now_r"]].to_numpy(float)
    safe_values = np.where(np.isfinite(values), values, -np.inf)
    actions = np.array(["HOLD", "MOVE_TO_BE", "CLOSE"])[np.argmax(safe_values, axis=1)]
    frame["target_best_action_30m"] = actions
    return frame


def _percentile_features(
    market: pd.DataFrame,
    timestamps: pd.DatetimeIndex,
    direction_sign: float,
    reference: pd.DataFrame,
) -> dict[str, np.ndarray]:
    """Locate current close-to-MA200 distance in its historical percentile regime."""
    ma_columns = {
        "M1": "ma200_m1",
        "M5": "ma200_m5",
        "M15": "ma200_m15",
        "H1": "ma200_h1",
        "H4": "ma200_h4",
    }
    levels = (50, 75, 90, 95, 99)
    lookup = reference.copy()
    lookup["tf"] = lookup["tf"].astype(str).str.upper()
    lookup["dir"] = lookup["dir"].astype(str).str.upper()
    lookup = lookup.set_index(["tf", "dir"])
    current = market.reindex(timestamps)
    close = current["close"].to_numpy(dtype=float)
    output: dict[str, np.ndarray] = {}
    for timeframe, ma_column in ma_columns.items():
        ma = current[ma_column].to_numpy(dtype=float)
        distance_points = close - ma
        distance_ratio = distance_points / ma
        buckets = np.zeros(len(distance_ratio), dtype=float)
        for position, value in enumerate(distance_ratio):
            if not np.isfinite(value):
                buckets[position] = np.nan
                continue
            move_direction = "UP" if value >= 0 else "DOWN"
            if (timeframe, move_direction) not in lookup.index:
                buckets[position] = np.nan
                continue
            thresholds = np.abs(
                np.array([lookup.loc[(timeframe, move_direction), f"p{level}"] for level in levels], dtype=float)
            )
            magnitude = abs(value)
            bucket = 0.0
            for level, threshold in zip(levels, thresholds):
                if magnitude >= threshold:
                    bucket = float(level)
            buckets[position] = bucket if value >= 0 else -bucket
        output[f"distance_ma_{timeframe}_points"] = distance_points
        output[f"distance_ma_{timeframe}_pct"] = distance_ratio * 100.0
        output[f"market_distance_percentile_{timeframe}"] = buckets
        output[f"trade_distance_percentile_{timeframe}"] = buckets * direction_sign
    return output


def default_policies() -> list[ExitPolicy]:
    policies = [ExitPolicy("hold_session")]
    policies.extend(ExitPolicy(f"target_{target:g}R", target_r=target) for target in (0.5, 1, 1.5, 2, 3, 5))
    policies.extend(ExitPolicy(f"time_{minutes}m", max_minutes=minutes) for minutes in (30, 60, 120, 240))
    for trigger in (0.5, 1.0, 1.5):
        policies.append(ExitPolicy(f"BE_{trigger:g}R_hold", break_even_trigger_r=trigger))
        for target in (1.0, 1.5, 2.0, 3.0, 5.0):
            if target > trigger:
                policies.append(
                    ExitPolicy(
                        f"BE_{trigger:g}R_target_{target:g}R",
                        target_r=target,
                        break_even_trigger_r=trigger,
                    )
                )
    return policies


def simulate_policy(event: pd.Series, path: pd.DataFrame, policy: ExitPolicy) -> dict[str, object]:
    entry = float(event["effective_entry_price"])
    initial_stop = float(event["effective_stop_price"])
    risk = float(event["effective_risk_points"])
    direction = str(event["direction"])
    sign = float(event["direction_sign"])
    active_stop = initial_stop
    be_armed = False
    safety_be_armed = False
    entry_time = pd.Timestamp(event["break_timestamp"])
    if path.empty:
        return _policy_result(event, policy, np.nan, pd.NaT, 0, "no_horizon")
    timestamps = pd.to_datetime(path["timestamp"]).to_numpy()
    highs = path["high"].to_numpy(dtype=float)
    lows = path["low"].to_numpy(dtype=float)
    closes = path["close"].to_numpy(dtype=float)
    minutes_array = ((pd.DatetimeIndex(timestamps) - entry_time) / pd.Timedelta(minutes=1)).astype(int)
    for index in range(len(path)):
        minutes = int(minutes_array[index])
        stop_hit = lows[index] <= active_stop if direction == "BUY" else highs[index] >= active_stop
        target_price = entry + sign * risk * policy.target_r if policy.target_r is not None else None
        target_hit = False
        if target_price is not None:
            target_hit = highs[index] >= target_price if direction == "BUY" else lows[index] <= target_price
        # M1 does not reveal intrabar ordering. Stop-first is deliberately conservative.
        if stop_hit:
            result_r = sign * (active_stop - entry) / risk
            reason = "break_even_after_3R" if safety_be_armed else "break_even" if be_armed else "stop"
            return _policy_result(event, policy, result_r, timestamps[index], minutes, reason)
        if target_hit:
            return _policy_result(event, policy, float(policy.target_r), timestamps[index], minutes, "target")
        if policy.max_minutes is not None and minutes >= policy.max_minutes:
            result_r = sign * (closes[index] - entry) / risk
            return _policy_result(event, policy, result_r, timestamps[index], minutes, "time_exit")
        if policy.break_even_trigger_r is not None and not be_armed:
            trigger_price = entry + sign * risk * policy.break_even_trigger_r
            trigger_hit = highs[index] >= trigger_price if direction == "BUY" else lows[index] <= trigger_price
            if trigger_hit:
                active_stop = entry
                be_armed = True
        if not be_armed and not safety_be_armed:
            safety_price = entry + sign * risk * 3.0
            safety_hit = highs[index] >= safety_price if direction == "BUY" else lows[index] <= safety_price
            if safety_hit:
                active_stop = entry
                safety_be_armed = True
    result_r = sign * (closes[-1] - entry) / risk
    return _policy_result(event, policy, result_r, timestamps[-1], int(minutes_array[-1]), "session_mark")


def _policy_result(
    event: pd.Series,
    policy: ExitPolicy,
    result_r: float,
    exit_timestamp: object,
    duration_minutes: int,
    exit_reason: str,
) -> dict[str, object]:
    return {
        "event_key": event["event_key"],
        "sample_id": event["sample_id"],
        "line_id": event["line_id"],
        "event_order": event["event_order"],
        "split": event["split"],
        "direction": event["direction"],
        "break_timestamp": event["break_timestamp"],
        "policy": policy.name,
        "result_r": result_r,
        "exit_timestamp": exit_timestamp,
        "duration_minutes": duration_minutes,
        "exit_reason": exit_reason,
    }


def simulate_policies(
    outcomes: pd.DataFrame,
    market: pd.DataFrame,
    policies: Iterable[ExitPolicy] | None = None,
    percentile_reference: pd.DataFrame | None = None,
) -> pd.DataFrame:
    results: list[dict[str, object]] = []
    policy_list = list(policies or default_policies())
    for _, event in outcomes.loc[outcomes["eligible_for_exit_model"]].iterrows():
        path = _path_for_event(event, market)
        for policy in policy_list:
            results.append(simulate_policy(event, path, policy))
        if percentile_reference is not None and not percentile_reference.empty:
            for percentile in (90, 95):
                results.append(
                    simulate_percentile_exit(event, path, percentile_reference, percentile)
                )
    return pd.DataFrame(results)


def simulate_percentile_exit(
    event: pd.Series,
    path: pd.DataFrame,
    percentile_reference: pd.DataFrame,
    percentile: int,
) -> dict[str, object]:
    """Close on the first close reaching the direction-specific M5 MA200 band."""
    entry = float(event["effective_entry_price"])
    stop = float(event["effective_stop_price"])
    risk = float(event["effective_risk_points"])
    direction = str(event["direction"])
    sign = float(event["direction_sign"])
    entry_time = pd.Timestamp(event["break_timestamp"])
    direction_label = "UP" if direction == "BUY" else "DOWN"
    reference = percentile_reference.copy()
    reference["tf"] = reference["tf"].astype(str).str.upper()
    reference["dir"] = reference["dir"].astype(str).str.upper()
    selected = reference.loc[reference["tf"].eq("M5") & reference["dir"].eq(direction_label)]
    if selected.empty:
        return _policy_result(event, ExitPolicy(f"exit_p{percentile}"), np.nan, pd.NaT, 0, "missing_percentile")
    ratio = float(selected.iloc[0][f"p{percentile}"])
    # percentiles_summary.csv stores ratios; percentiles_summary_pct.csv stores percentages.
    if abs(ratio) > 0.10:
        ratio /= 100.0
    active_stop = stop
    safety_be_armed = False
    last = None
    for _, bar in path.iterrows():
        last = bar
        timestamp = pd.Timestamp(bar["timestamp"])
        minutes = int((timestamp - entry_time) / pd.Timedelta(minutes=1))
        stop_hit = float(bar["low"]) <= active_stop if direction == "BUY" else float(bar["high"]) >= active_stop
        if stop_hit:
            result_r = sign * (active_stop - entry) / risk
            reason = "break_even_after_3R" if safety_be_armed else "stop"
            return _policy_result(event, ExitPolicy(f"exit_p{percentile}"), result_r, timestamp, minutes, reason)
        band = float(bar["ma200_m5"]) * (1.0 + ratio)
        band_hit = float(bar["close"]) >= band if direction == "BUY" else float(bar["close"]) <= band
        if band_hit:
            result_r = sign * (float(bar["close"]) - entry) / risk
            result = _policy_result(event, ExitPolicy(f"exit_p{percentile}"), result_r, timestamp, minutes, f"close_p{percentile}")
            result["percentile_band_price"] = band
            result["percentile_ratio"] = ratio
            return result
        if not safety_be_armed:
            safety_price = entry + sign * risk * 3.0
            safety_hit = float(bar["high"]) >= safety_price if direction == "BUY" else float(bar["low"]) <= safety_price
            if safety_hit:
                active_stop = entry
                safety_be_armed = True
    if last is None:
        return _policy_result(event, ExitPolicy(f"exit_p{percentile}"), np.nan, pd.NaT, 0, "no_horizon")
    result_r = sign * (float(last["close"]) - entry) / risk
    minutes = int((pd.Timestamp(last["timestamp"]) - entry_time) / pd.Timedelta(minutes=1))
    return _policy_result(event, ExitPolicy(f"exit_p{percentile}"), result_r, last["timestamp"], minutes, "percentile_not_reached")


def summarize_policies(results: pd.DataFrame) -> pd.DataFrame:
    rows = []
    expanded = pd.concat([results, results.assign(direction="ALL")], ignore_index=True)
    for (split, direction, policy), group in expanded.groupby(["split", "direction", "policy"], dropna=False):
        values = group.sort_values(["break_timestamp", "event_key"])["result_r"].dropna().to_numpy(float)
        if not len(values):
            continue
        equity = np.cumsum(values)
        drawdown = np.maximum.accumulate(np.r_[0.0, equity])[1:] - equity
        positives = values[values > 0].sum()
        negatives = -values[values < 0].sum()
        rows.append(
            {
                "split": split,
                "direction": direction,
                "policy": policy,
                "trades": len(values),
                "mean_r": float(np.mean(values)),
                "median_r": float(np.median(values)),
                "win_rate": float(np.mean(values > 1e-9)),
                "break_even_rate": float(np.mean(np.abs(values) <= 1e-9)),
                "loss_rate": float(np.mean(values < -1e-9)),
                "profit_factor": float(positives / negatives) if negatives > 0 else np.inf,
                "total_r": float(values.sum()),
                "max_drawdown_r": float(drawdown.max(initial=0.0)),
                "mean_duration_minutes": float(group["duration_minutes"].mean()),
            }
        )
    return pd.DataFrame(rows)
