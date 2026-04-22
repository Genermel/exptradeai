from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from exptradeai.feeds.events import BarClose, Event, QuoteUpdate, Side, TradeTick


class FeedNormalizer(ABC):
    """Contract for converting a raw provider payload into typed events.

    One raw message may expand into multiple events (e.g. a snapshot that
    contains both a trade and a quote update).
    """

    @abstractmethod
    def normalize(self, raw: dict[str, Any]) -> list[Event]:
        ...


class GenericNormalizer(FeedNormalizer):
    """Dispatch-table normalizer for common feed shapes.

    Expected keys in *raw*:
        type       – "trade" | "quote" | "bar"
        symbol     – instrument identifier
        timestamp  – datetime object or ISO-8601 string

    Unknown ``type`` values are silently dropped and return [].
    """

    def normalize(self, raw: dict[str, Any]) -> list[Event]:
        symbol: str = raw["symbol"]
        timestamp = raw["timestamp"]

        match raw.get("type"):
            case "trade":
                return [
                    TradeTick(
                        symbol=symbol,
                        timestamp=timestamp,
                        price=float(raw["price"]),
                        volume=int(raw["volume"]),
                        # Pydantic coerces plain str → Side for str enums
                        side=raw.get("side", Side.BUY),
                    )
                ]
            case "quote":
                return [
                    QuoteUpdate(
                        symbol=symbol,
                        timestamp=timestamp,
                        bid_price=float(raw["bid_price"]),
                        ask_price=float(raw["ask_price"]),
                        bid_size=int(raw["bid_size"]),
                        ask_size=int(raw["ask_size"]),
                    )
                ]
            case "bar":
                return [
                    BarClose(
                        symbol=symbol,
                        timestamp=timestamp,
                        open=float(raw["open"]),
                        high=float(raw["high"]),
                        low=float(raw["low"]),
                        close=float(raw["close"]),
                        volume=int(raw["volume"]),
                    )
                ]
            case _:
                return []
