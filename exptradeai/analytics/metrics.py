from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from exptradeai.execution.simulator import ClosedTrade


class PerformanceMetrics:
    """Computes performance statistics from a stream of closed trades.

    All R-multiple metrics normalise profit/loss to the initial risk on
    each trade (1R = the distance from entry to stop at fill time), so
    results are comparable across instruments with different point values.

    Usage
    -----
    metrics = PerformanceMetrics()
    for trade in closed_trades:
        metrics.record(trade)
    print(metrics.summary())
    """

    def __init__(self) -> None:
        self._trades: list[ClosedTrade] = []

    # ── ingestion ─────────────────────────────────────────────────────────────

    def record(self, trade: ClosedTrade) -> None:
        """Add a closed trade to the performance record."""
        self._trades.append(trade)

    # ── accessors ─────────────────────────────────────────────────────────────

    @property
    def trades(self) -> list[ClosedTrade]:
        return list(self._trades)

    @property
    def total_trades(self) -> int:
        return len(self._trades)

    @property
    def wins(self) -> list[ClosedTrade]:
        return [t for t in self._trades if t.outcome_r > 0]

    @property
    def losses(self) -> list[ClosedTrade]:
        return [t for t in self._trades if t.outcome_r <= 0]

    # ── core metrics ──────────────────────────────────────────────────────────

    @property
    def win_rate(self) -> float:
        """Fraction of trades that closed with positive P&L."""
        return len(self.wins) / self.total_trades if self.total_trades else 0.0

    @property
    def total_r(self) -> float:
        """Sum of all outcome R-multiples."""
        return sum(t.outcome_r for t in self._trades)

    @property
    def avg_r(self) -> float:
        """Mean R per trade."""
        return self.total_r / self.total_trades if self.total_trades else 0.0

    @property
    def avg_win_r(self) -> float:
        """Mean R of winning trades only."""
        w = self.wins
        return sum(t.outcome_r for t in w) / len(w) if w else 0.0

    @property
    def avg_loss_r(self) -> float:
        """Mean R of losing trades only (negative number)."""
        l = self.losses
        return sum(t.outcome_r for t in l) / len(l) if l else 0.0

    @property
    def profit_factor(self) -> float:
        """Gross-profit R / gross-loss R.

        Returns float('inf') if there are no losses, and 0.0 if there
        are no wins at all.
        """
        gross_profit = sum(t.outcome_r for t in self.wins)
        gross_loss = abs(sum(t.outcome_r for t in self.losses))
        if gross_loss == 0.0:
            return float("inf") if gross_profit > 0.0 else 0.0
        return gross_profit / gross_loss

    @property
    def max_drawdown_r(self) -> float:
        """Maximum peak-to-trough decline in cumulative R."""
        if not self._trades:
            return 0.0
        peak = equity = max_dd = 0.0
        for t in self._trades:
            equity += t.outcome_r
            if equity > peak:
                peak = equity
            dd = peak - equity
            if dd > max_dd:
                max_dd = dd
        return max_dd

    @property
    def expectancy(self) -> float:
        """Expected R per trade: win_rate × avg_win + loss_rate × avg_loss."""
        return self.win_rate * self.avg_win_r + (1.0 - self.win_rate) * self.avg_loss_r

    @property
    def largest_win_r(self) -> float:
        return max((t.outcome_r for t in self.wins), default=0.0)

    @property
    def largest_loss_r(self) -> float:
        return min((t.outcome_r for t in self.losses), default=0.0)

    # ── serialisation ─────────────────────────────────────────────────────────

    def summary(self) -> dict[str, Any]:
        """Return all metrics as a JSON-serialisable dict."""
        pf = self.profit_factor
        return {
            "total_trades": self.total_trades,
            "wins": len(self.wins),
            "losses": len(self.losses),
            "win_rate": round(self.win_rate, 4),
            "total_r": round(self.total_r, 2),
            "avg_r": round(self.avg_r, 4),
            "avg_win_r": round(self.avg_win_r, 4),
            "avg_loss_r": round(self.avg_loss_r, 4),
            "profit_factor": round(pf, 3) if pf != float("inf") else None,
            "max_drawdown_r": round(self.max_drawdown_r, 2),
            "expectancy": round(self.expectancy, 4),
            "largest_win_r": round(self.largest_win_r, 4),
            "largest_loss_r": round(self.largest_loss_r, 4),
        }
