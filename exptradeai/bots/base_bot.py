from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from exptradeai.feeds.events import Event


class BaseBot(ABC):
    """Abstract base for all trading bots.

    Lifecycle
    ---------
    on_start()  → called once before the first event arrives
    process_event() → called for every event; returns emitted signals
    on_stop()   → called once after the last event is delivered

    State
    -----
    Use update_state / get_state rather than touching _state directly so
    subclasses stay readable and future serialisation works out-of-the-box.
    """

    name: ClassVar[str] = ""

    def __init__(self, symbol: str) -> None:
        self.symbol = symbol
        self._state: dict[str, Any] = {}

    # --- lifecycle hooks -----------------------------------------------

    def on_start(self) -> None:
        """Override to reset indicators or load warm-up data."""

    def on_stop(self) -> None:
        """Override to flush positions or write final state."""

    # --- core contract -------------------------------------------------

    @abstractmethod
    def process_event(self, event: Event) -> list[Event]:
        """Consume one event; return any signal events produced.

        Both live and replay paths call this method identically, so all
        indicator updates and signal logic must live here.
        """
        ...

    # --- state helpers -------------------------------------------------

    def update_state(self, key: str, value: Any) -> None:
        self._state[key] = value

    def get_state(self, key: str, default: Any = None) -> Any:
        return self._state.get(key, default)
