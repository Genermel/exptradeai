from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field

from exptradeai.bots.base_bot import BaseBot
from exptradeai.feeds.events import Event, SignalEvent


@dataclass
class ReplayResult:
    """Summary produced by a completed synchronous replay run."""

    events_processed: int
    signals_generated: int
    signals: list[SignalEvent] = field(default_factory=list)


class HistoricalReplay:
    """Drives a bot through a fixed sequence of historical events.

    The bot's process_event() is the single shared entry point for both
    live and replay modes — no separate code path exists here.  That
    guarantee means a strategy that passes replay behaves identically
    when connected to a live feed.

    Usage (sync)
    ------------
    replay = HistoricalReplay(bot)
    replay.load(events)
    result = replay.run(on_signal=lambda s: print(s))

    Usage (async, streaming)
    ------------------------
    async for signal in replay.stream():
        await publish(signal)
    """

    def __init__(self, bot: BaseBot) -> None:
        self.bot = bot
        self._events: list[Event] = []

    def load(self, events: list[Event]) -> None:
        """Stage the event sequence to replay."""
        self._events = list(events)

    # --- synchronous replay -------------------------------------------

    def run(
        self,
        on_signal: Callable[[SignalEvent], None] | None = None,
    ) -> ReplayResult:
        """Process every loaded event; return an aggregated result.

        *on_signal* fires immediately each time a signal is emitted,
        which lets callers stream results without waiting for completion.
        """
        result = ReplayResult(events_processed=0, signals_generated=0)
        self.bot.on_start()
        try:
            for event in self._events:
                for emitted in self.bot.process_event(event):
                    if isinstance(emitted, SignalEvent):
                        result.signals.append(emitted)
                        result.signals_generated += 1
                        if on_signal is not None:
                            on_signal(emitted)
                result.events_processed += 1
        finally:
            # on_stop fires even if process_event raises mid-replay
            self.bot.on_stop()
        return result

    # --- async streaming replay ---------------------------------------

    async def stream(self) -> AsyncIterator[SignalEvent]:
        """Yield each signal the moment it is produced.

        The async generator guarantees on_stop() is called via
        try/finally even when the consumer breaks out of the loop early.
        """
        self.bot.on_start()
        try:
            for event in self._events:
                for emitted in self.bot.process_event(event):
                    if isinstance(emitted, SignalEvent):
                        yield emitted
        finally:
            self.bot.on_stop()
