from __future__ import annotations

from typing import Any

from exptradeai.bots.base_bot import BaseBot
from exptradeai.feeds.events import BarClose, Event, SignalEvent
from exptradeai.indicators.atr import ATR
from exptradeai.indicators.delta import Delta
from exptradeai.indicators.ema import EMA
from exptradeai.indicators.imbalance import Imbalance
from exptradeai.indicators.vwap import VWAP
from exptradeai.signals.breakout import BreakoutDetector
from exptradeai.signals.scorer import SignalScorer


class ESNQBot(BaseBot):
    """Specialist bot for ES/NQ-style equity-index futures.

    Indicator stack
    ---------------
    VWAP       – session VWAP with ±1σ and ±2σ bands
    EMA(9/21)  – fast/slow trend filter
    ATR(14)    – Wilder's ATR for stop sizing and breakout threshold
    Delta      – cumulative order-flow delta (bar proxy)
    Imbalance  – buy/sell volume imbalance (bar proxy)
    EMA(20)    – volume baseline for above-average-volume confirmation

    Signal logic
    ------------
    A breakout is detected when price moves more than BREAKOUT_ATR_MULT×ATR
    away from the slow EMA.  A SIGNAL_COOLDOWN_BARS blackout prevents the
    detector from firing again immediately after a signal.  Every signal is
    passed through SignalScorer to produce a 0–100 confluence score.

    Session management
    ------------------
    Call on_start() at each RTH open.  It resets VWAP, Delta, and Imbalance
    so they accumulate session-only data.  EMA and ATR are persistent across
    sessions because they require multi-session history to stay warm.
    """

    name = "es_nq_bot"
    BREAKOUT_ATR_MULT: float = 1.5
    SIGNAL_COOLDOWN_BARS: int = 3

    def __init__(self, symbol: str) -> None:
        super().__init__(symbol)
        self.vwap = VWAP()
        self.ema_fast = EMA(period=9)
        self.ema_slow = EMA(period=21)
        self.atr = ATR(period=14)
        self.delta = Delta()
        self.imbalance = Imbalance()
        self._vol_ema = EMA(period=20)   # tracks rolling average volume
        self.breakout_detector = BreakoutDetector(
            breakout_threshold=self.BREAKOUT_ATR_MULT
        )
        self.scorer = SignalScorer()
        self._cooldown: int = self.SIGNAL_COOLDOWN_BARS  # start ready

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def on_start(self) -> None:
        """Reset session-scoped indicators at RTH open."""
        self.vwap.reset()
        self.delta.reset()
        self.imbalance.reset()
        self._cooldown = self.SIGNAL_COOLDOWN_BARS

    # ── event processing ──────────────────────────────────────────────────────

    def process_event(self, event: Event) -> list[Event]:
        signals: list[Event] = []
        if isinstance(event, BarClose):
            self._process_bar(event)
            signals.extend(self._check_signals(event))
        return signals

    def _process_bar(self, bar: BarClose) -> None:
        self.vwap.update(bar.high, bar.low, bar.close, bar.volume)
        self.ema_fast.update(bar.close)
        self.ema_slow.update(bar.close)
        self.atr.update(bar.high, bar.low, bar.close)
        # Bar proxies: real tick data would call update_tick() instead
        self.delta.update_bar(bar.high, bar.low, bar.close, bar.volume)
        self.imbalance.update_bar(bar.high, bar.low, bar.close, bar.volume)
        self._vol_ema.update(float(bar.volume))
        self.update_state("avg_volume", self._vol_ema.value)
        self._cooldown = max(0, self._cooldown - 1)

    def _check_signals(self, bar: BarClose) -> list[SignalEvent]:
        if self._cooldown > 0:
            return []

        breakout = self.breakout_detector.detect(
            price=bar.close,
            atr=self.atr.value,
            reference_level=self.ema_slow.value,
        )
        if not breakout:
            return []

        direction: str = breakout["direction"]
        features = self._gather_features(bar, direction)
        score, label = self.scorer.score(features, direction)
        self._cooldown = self.SIGNAL_COOLDOWN_BARS

        return [
            SignalEvent(
                symbol=self.symbol,
                timestamp=bar.timestamp,
                direction=direction,
                score=score,
                label=label,
                features=features,
            )
        ]

    # ── feature extraction ────────────────────────────────────────────────────

    def _gather_features(self, bar: BarClose, direction: str) -> dict[str, Any]:
        avg_vol = self.get_state("avg_volume")
        room = self._room_to_vwap_band(bar.close, direction)

        return {
            "vwap_alignment": bool(
                self.vwap.is_ready
                and (
                    (direction == "long" and bar.close > self.vwap.value)
                    or (direction == "short" and bar.close < self.vwap.value)
                )
            ),
            "ema_alignment": bool(
                self.ema_fast.is_ready
                and self.ema_slow.is_ready
                and (
                    (direction == "long" and self.ema_fast.value > self.ema_slow.value)
                    or (direction == "short" and self.ema_fast.value < self.ema_slow.value)
                )
            ),
            "breakout_strength": (
                abs(bar.close - (self.ema_slow.value or bar.close))
                / (self.atr.value or 1.0)
            ),
            "volume_confirmation": bool(
                avg_vol and bar.volume > avg_vol * 1.1
            ),
            "delta_confirmation": self.delta.value > 0
            if direction == "long"
            else self.delta.value < 0,
            "imbalance": self.imbalance.value if self.imbalance.is_ready else 0.0,
            "room_to_next_level": room,
            "session_quality": 0.8,  # placeholder — replace with session-time filter
        }

    def _room_to_vwap_band(self, price: float, direction: str) -> float:
        """Return the fractional distance from price to the outer VWAP band.

        Uses the 2σ band as the 'next level'.  Returns a small fallback
        value while VWAP is still warming up.
        """
        if not self.vwap.is_ready:
            return 0.01
        upper, lower = self.vwap.band(n_sigma=2.0)
        ref = upper if direction == "long" else lower
        distance = abs(ref - price)
        return min(distance / price, 0.05)  # cap at 5 % to keep score bounded
