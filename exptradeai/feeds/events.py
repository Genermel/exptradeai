from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"


class _BaseEvent(BaseModel, frozen=True):
    """Immutable base carried by every event in the pipeline."""

    symbol: str
    timestamp: datetime


class TradeTick(_BaseEvent):
    """Single executed trade at a given price and volume."""

    kind: Literal["trade"] = "trade"
    price: float
    volume: int
    side: Side


class QuoteUpdate(_BaseEvent):
    """Top-of-book bid/ask snapshot."""

    kind: Literal["quote"] = "quote"
    bid_price: float
    ask_price: float
    bid_size: int
    ask_size: int


class BarClose(_BaseEvent):
    """Completed OHLCV bar for any resolution."""

    kind: Literal["bar"] = "bar"
    open: float
    high: float
    low: float
    close: float
    volume: int


class SignalEvent(_BaseEvent):
    """Trading signal emitted by a bot after scoring."""

    kind: Literal["signal"] = "signal"
    direction: str  # "long" | "short"
    score: float  # 0–100
    label: str  # "low" | "medium" | "high"
    features: dict[str, Any] = Field(default_factory=dict)


# Structural union used for type hints throughout the pipeline.
# isinstance() checks against the concrete types still work normally.
Event = TradeTick | QuoteUpdate | BarClose | SignalEvent
