from __future__ import annotations


class ATR:
    """Average True Range using Wilder's smoothing (RMA).

    Wilder's ATR is a Regularised Moving Average (RMA) of the true range,
    equivalent to an EMA with α = 1/period.  This is the standard used by
    most trading platforms (TradingView, TradeStation, CQG, etc.).

    Initialisation
    --------------
    The first ATR value is the simple average of the first `period` true
    ranges (Wilder's original seeding method).  Subsequent values use:

        ATR_t = (ATR_{t-1} × (period − 1) + TR_t) / period

    True Range
    ----------
    TR = max(H−L, |H−prev_C|, |L−prev_C|).
    For the very first bar there is no previous close, so TR = H−L.

    Attributes
    ----------
    value : float | None
        Current ATR.  None until `period` true ranges have been seen.
    is_ready : bool
        True once value is available.
    """

    def __init__(self, period: int = 14) -> None:
        if period < 1:
            raise ValueError(f"period must be ≥ 1, got {period}")
        self.period = period
        self._prev_close: float | None = None
        self._seed_tr: list[float] = []
        self.value: float | None = None

    @property
    def is_ready(self) -> bool:
        return self.value is not None

    def _true_range(self, high: float, low: float) -> float:
        """Compute true range; uses previous close when available."""
        if self._prev_close is None:
            return high - low
        return max(
            high - low,
            abs(high - self._prev_close),
            abs(low - self._prev_close),
        )

    def update(self, high: float, low: float, close: float) -> None:
        """Incorporate one completed bar.

        Parameters
        ----------
        high, low, close : float
            Bar prices.  *close* is stored as the previous close for the
            next call's true-range calculation.
        """
        tr = self._true_range(high, low)
        self._prev_close = close

        if self.value is None:
            self._seed_tr.append(tr)
            if len(self._seed_tr) >= self.period:
                self.value = sum(self._seed_tr) / self.period
                self._seed_tr.clear()
        else:
            # Wilder's smoothing: (prev × (n−1) + TR) / n
            self.value = (self.value * (self.period - 1) + tr) / self.period

    def reset(self) -> None:
        """Clear all state including the previous-close anchor."""
        self._seed_tr.clear()
        self._prev_close = None
        self.value = None
