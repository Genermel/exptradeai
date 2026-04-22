from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from exptradeai.feeds.events import BarClose, SignalEvent


@dataclass
class Fill:
    """Record of a simulated market-order entry."""

    symbol: str
    direction: str       # "long" | "short"
    entry_price: float
    stop_price: float
    target_price: float
    risk_points: float   # abs(entry - stop)
    quantity: int
    filled_at: datetime
    signal_score: float


@dataclass
class ClosedTrade:
    """A Fill that exited by hitting its stop or target."""

    fill: Fill
    exit_price: float
    exit_reason: str     # "target" | "stop"
    exited_at: datetime
    pnl_points: float    # positive = profit
    outcome_r: float     # pnl_points / risk_points  (2.0 = 2R winner)


class ExecutionSimulator:
    """Simulates market fills, ATR-based stop/target placement, and P&L.

    Contract parameters (defaults match ES mini)
    --------------------------------------------
    tick_size     : float   Minimum price increment.  ES = 0.25 pts.
    point_value   : float   Dollar value of one full point.  ES = $50.
    spread_ticks  : int     Half-spread added to fill price.
    slippage_ticks: int     Market-impact slippage beyond the spread.
    stop_atr_mult : float   Stop distance = stop_atr_mult × ATR.
    target_atr_mult: float  Target distance = target_atr_mult × ATR.
                            Default gives a 2:1 reward-to-risk (3 / 1.5).
    quantity      : int     Contracts per fill.

    Usage
    -----
    Call on_signal() when the bot emits a SignalEvent, then on_bar() for
    every subsequent bar to mark open positions against the bar's range.
    """

    def __init__(
        self,
        tick_size: float = 0.25,
        point_value: float = 50.0,
        spread_ticks: int = 1,
        slippage_ticks: int = 1,
        stop_atr_mult: float = 1.5,
        target_atr_mult: float = 3.0,
        quantity: int = 1,
    ) -> None:
        self.tick_size = tick_size
        self.point_value = point_value
        self._half_spread = spread_ticks * tick_size
        self._slippage = slippage_ticks * tick_size
        self.stop_atr_mult = stop_atr_mult
        self.target_atr_mult = target_atr_mult
        self.quantity = quantity
        self._open: list[Fill] = []
        self._closed: list[ClosedTrade] = []

    # ── properties ────────────────────────────────────────────────────────────

    @property
    def open_positions(self) -> list[Fill]:
        return list(self._open)

    @property
    def closed_trades(self) -> list[ClosedTrade]:
        return list(self._closed)

    @property
    def realized_pnl(self) -> float:
        """Total realised P&L in dollars."""
        return sum(
            t.pnl_points * self.point_value * t.fill.quantity
            for t in self._closed
        )

    # ── fill logic ────────────────────────────────────────────────────────────

    def on_signal(
        self,
        signal: SignalEvent,
        bar: BarClose,
        atr: float | None = None,
    ) -> Fill | None:
        """Attempt to fill a signal at the bar's close.

        One position per symbol is enforced; a second signal while a
        position is open is silently rejected.

        Parameters
        ----------
        signal    : SignalEvent  The signal to execute.
        bar       : BarClose     Bar on which the signal fired; close = mid.
        atr       : float | None ATR for computing stop/target.  Falls back
                                 to 1 % of price if None or zero.

        Returns
        -------
        Fill or None
        """
        if any(p.symbol == signal.symbol for p in self._open):
            return None

        mid = bar.close
        effective_atr = atr if (atr and atr > 0.0) else mid * 0.01

        if signal.direction == "long":
            entry = self._snap(mid + self._half_spread + self._slippage)
            stop = self._snap(entry - self.stop_atr_mult * effective_atr)
            target = self._snap(entry + self.target_atr_mult * effective_atr)
        else:
            entry = self._snap(mid - self._half_spread - self._slippage)
            stop = self._snap(entry + self.stop_atr_mult * effective_atr)
            target = self._snap(entry - self.target_atr_mult * effective_atr)

        risk = abs(entry - stop)
        if risk < self.tick_size:
            return None  # degenerate — stop too close

        fill = Fill(
            symbol=signal.symbol,
            direction=signal.direction,
            entry_price=entry,
            stop_price=stop,
            target_price=target,
            risk_points=risk,
            quantity=self.quantity,
            filled_at=bar.timestamp,
            signal_score=signal.score,
        )
        self._open.append(fill)
        return fill

    # ── bar marking ───────────────────────────────────────────────────────────

    def on_bar(self, bar: BarClose) -> list[ClosedTrade]:
        """Check every open position against the bar's range.

        When both stop and target fall within the bar's high–low range, the
        level whose price is closer to bar.open is assumed to have been
        reached first.  This is a standard intra-bar heuristic used in
        bar-resolution backtests.

        Returns a list of trades closed this bar (may be empty).
        """
        closed: list[ClosedTrade] = []
        still_open: list[Fill] = []

        for fill in self._open:
            if fill.symbol != bar.symbol:
                still_open.append(fill)
                continue

            trade = self._check_exit(fill, bar)
            if trade:
                self._closed.append(trade)
                closed.append(trade)
            else:
                still_open.append(fill)

        self._open = still_open
        return closed

    # ── internals ─────────────────────────────────────────────────────────────

    def _check_exit(self, fill: Fill, bar: BarClose) -> ClosedTrade | None:
        if fill.direction == "long":
            stop_hit = bar.low <= fill.stop_price
            target_hit = bar.high >= fill.target_price
        else:
            stop_hit = bar.high >= fill.stop_price
            target_hit = bar.low <= fill.target_price

        if not stop_hit and not target_hit:
            return None

        # Both breached — infer order from proximity to bar open
        if stop_hit and target_hit:
            stop_dist = abs(bar.open - fill.stop_price)
            target_dist = abs(bar.open - fill.target_price)
            stop_hit = stop_dist <= target_dist
            target_hit = not stop_hit

        if stop_hit:
            exit_price, reason = fill.stop_price, "stop"
        else:
            exit_price, reason = fill.target_price, "target"

        if fill.direction == "long":
            pnl = exit_price - fill.entry_price
        else:
            pnl = fill.entry_price - exit_price

        return ClosedTrade(
            fill=fill,
            exit_price=exit_price,
            exit_reason=reason,
            exited_at=bar.timestamp,
            pnl_points=round(pnl, 4),
            outcome_r=round(pnl / fill.risk_points, 4),
        )

    def _snap(self, price: float) -> float:
        """Round a price to the nearest tick."""
        return round(price / self.tick_size) * self.tick_size
