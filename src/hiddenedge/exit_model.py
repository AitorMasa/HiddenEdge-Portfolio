from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score


BASE_FEATURES = [
    "minutes_since_entry",
    "current_r",
    "running_mfe_r",
    "running_mae_r",
    "drawdown_from_mfe_r",
    "distance_to_ma_r",
    "ma_slope_5_r",
    "return_1_risk",
    "return_5_risk",
    "return_15_risk",
    "range_5_risk",
    "range_15_risk",
    "be_eligible_0_5r",
]
# Written explicitly to make a leakage audit straightforward.
PERCENTILE_FEATURES = [
    column
    for timeframe in ("M1", "M5", "M15", "H1", "H4")
    for column in (
        f"distance_ma_{timeframe}_pct",
        f"market_distance_percentile_{timeframe}",
        f"trade_distance_percentile_{timeframe}",
    )
]
FEATURE_COLUMNS = BASE_FEATURES + PERCENTILE_FEATURES


@dataclass
class ExitValueModels:
    hold: HistGradientBoostingRegressor
    break_even: HistGradientBoostingRegressor
    feature_columns: tuple[str, ...]


def _weights(frame: pd.DataFrame) -> np.ndarray:
    counts = frame.groupby("event_key")["event_key"].transform("size").to_numpy(dtype=float)
    weights = 1.0 / counts
    return weights / np.mean(weights)


def train_value_models(
    sequential: pd.DataFrame,
    feature_columns: list[str] | tuple[str, ...] = FEATURE_COLUMNS,
) -> ExitValueModels:
    train = sequential.loc[
        sequential["split"].eq("train") & sequential["decision_available"].astype(bool)
    ].copy()
    hold = HistGradientBoostingRegressor(
        learning_rate=0.06,
        max_iter=160,
        max_leaf_nodes=15,
        min_samples_leaf=80,
        l2_regularization=1.0,
        random_state=42,
    )
    hold.fit(
        train[list(feature_columns)],
        train["target_hold_30m_r"].clip(-1, 5),
        sample_weight=_weights(train),
    )
    be_train = train.loc[train["target_be_30m_r"].notna()].copy()
    break_even = HistGradientBoostingRegressor(
        learning_rate=0.06,
        max_iter=160,
        max_leaf_nodes=15,
        min_samples_leaf=60,
        l2_regularization=1.0,
        random_state=43,
    )
    break_even.fit(
        be_train[list(feature_columns)],
        be_train["target_be_30m_r"].clip(-1, 5),
        sample_weight=_weights(be_train),
    )
    return ExitValueModels(hold=hold, break_even=break_even, feature_columns=tuple(feature_columns))


def evaluate_value_models(models: ExitValueModels, sequential: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for split in ("validation", "test"):
        frame = sequential.loc[
            sequential["split"].eq(split) & sequential["decision_available"].astype(bool)
        ]
        for action, model, target in (
            ("HOLD", models.hold, "target_hold_30m_r"),
            ("MOVE_TO_BE", models.break_even, "target_be_30m_r"),
        ):
            subset = frame.loc[frame[target].notna()]
            prediction = model.predict(subset[list(models.feature_columns)])
            truth = subset[target].clip(-1, 5).to_numpy(dtype=float)
            rows.append(
                {
                    "split": split,
                    "value_model": action,
                    "rows": len(subset),
                    "events": subset["event_key"].nunique(),
                    "mae_r": mean_absolute_error(truth, prediction),
                    "r2": r2_score(truth, prediction),
                }
            )
    return pd.DataFrame(rows)


def simulate_model_policy(
    models: ExitValueModels,
    sequential: pd.DataFrame,
    minimum_minutes: int = 5,
    decision_margin_r: float = 0.10,
    allow_break_even: bool = True,
    safety_break_even_trigger_r: float | None = 3.0,
) -> pd.DataFrame:
    rows = []
    for event_key, group in sequential.sort_values("timestamp").groupby("event_key", sort=False):
        group = group.sort_values("timestamp")
        first = group.iloc[0]
        direction = str(first["direction"])
        entry = float(first["entry_price"])
        original_stop = float(first["initial_stop_price"])
        risk = float(first["initial_risk_points"])
        sign = 1.0 if direction == "BUY" else -1.0
        active_stop = original_stop
        be_armed = False
        safety_be_armed = False
        result = None
        for _, bar in group.iterrows():
            stop_hit = float(bar["low"]) <= active_stop if direction == "BUY" else float(bar["high"]) >= active_stop
            if stop_hit:
                reason = "break_even_after_3R" if safety_be_armed else "break_even" if be_armed else "stop"
                result = (0.0 if be_armed or safety_be_armed else -1.0, bar["timestamp"], reason)
                break
            if safety_break_even_trigger_r is not None and not be_armed and not safety_be_armed:
                safety_price = entry + sign * risk * safety_break_even_trigger_r
                safety_hit = (
                    float(bar["high"]) >= safety_price
                    if direction == "BUY"
                    else float(bar["low"]) <= safety_price
                )
                if safety_hit:
                    active_stop = entry
                    safety_be_armed = True
            if int(bar["minutes_since_entry"]) < minimum_minutes:
                continue
            x = bar[list(models.feature_columns)].to_frame().T
            hold_value = float(models.hold.predict(x)[0])
            be_value = (
                float(models.break_even.predict(x)[0])
                if allow_break_even and bool(bar["be_eligible_0_5r"]) and not be_armed and not safety_be_armed
                else -np.inf
            )
            close_value = float(bar["current_r"])
            if close_value >= max(hold_value, be_value) + decision_margin_r:
                result = (close_value, bar["timestamp"], "model_close")
                break
            if be_value >= hold_value + decision_margin_r:
                active_stop = entry
                be_armed = True
        if result is None:
            last = group.iloc[-1]
            result = (float(last["current_r"]), last["timestamp"], "session_mark")
        rows.append(
            {
                "event_key": event_key,
                "sample_id": first["sample_id"],
                "line_id": first["line_id"],
                "split": first["split"],
                "direction": direction,
                "break_timestamp": first["timestamp"] - pd.Timedelta(minutes=int(first["minutes_since_entry"])),
                "policy": "exit_value_model_v0" if allow_break_even else "exit_value_model_no_early_be_v1",
                "result_r": result[0],
                "exit_timestamp": result[1],
                "duration_minutes": int(
                    (pd.Timestamp(result[1]) - (pd.Timestamp(first["timestamp"]) - pd.Timedelta(minutes=1)))
                    / pd.Timedelta(minutes=1)
                ),
                "exit_reason": result[2],
            }
        )
    return pd.DataFrame(rows)
