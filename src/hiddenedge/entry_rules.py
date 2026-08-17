from __future__ import annotations

import pandas as pd


def entry_allowed(direction: str, close: float, ma200_m1: float) -> bool:
    """Hard M1 entry admission rule. It never changes or closes a position."""
    normalized = direction.upper().strip()
    if normalized in {"B", "BUY"}:
        return bool(close > ma200_m1)
    if normalized in {"S", "SELL"}:
        return bool(close < ma200_m1)
    raise ValueError(f"Dirección desconocida: {direction}")


def entry_allowed_series(frame: pd.DataFrame) -> pd.Series:
    buy = frame["label"].eq("B") & frame["close"].gt(frame["ma200_m1"])
    sell = frame["label"].eq("S") & frame["close"].lt(frame["ma200_m1"])
    return buy | sell
