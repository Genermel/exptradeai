from __future__ import annotations

import math


class VWAP:
    """Session Volume-Weighted Average Price with standard-deviation bands.

    Uses typical price (H+L+C)/3 per bar, which better represents where
    volume actually traded compared to close-only weighting.

    Call reset() at each session open so the cumulation starts fresh.
    Bands use the volume-weighted variance of typical price around VWAP,
    identical to the calculation used on most professional platforms.

    Attributes
    ----------
    value : float | None
        Current VWAP.  None until the first bar is processed.
    is_ready : bool
        True once value is available.
    """

    def __init__(self) -> None:
        self._cum_tp_vol: float = 0.0   # Σ(tp × vol)
        self._cum_tp2_vol: float = 0.0  # Σ(tp² × vol)  – for variance
        self._cum_vol: float = 0.0
        self.value: float | None = None

    @property
    def is_ready(self) -> bool:
        return self.value is not None

    def update(self, high: float, low: float, close: float, volume: int) -> None:
        """Incorporate one completed OHLCV bar.

        Parameters
        ----------
        high, low, close : float
            Bar prices used to compute the typical price.
        volume : int
            Bar volume; bars with volume ≤ 0 are ignored.
        """
        if volume <= 0:
            return
        tp = (high + low + close) / 3.0
        v = float(volume)
        self._cum_tp_vol += tp * v
        self._cum_tp2_vol += tp * tp * v
        self._cum_vol += v
        self.value = self._cum_tp_vol / self._cum_vol

    def band(self, n_sigma: float = 1.0) -> tuple[float, float]:
        """Return (upper, lower) VWAP band at *n_sigma* standard deviations.

        Variance is computed as the volume-weighted mean of (tp - vwap)²,
        the same method used by TradingView and Sierra Chart.

        Returns (vwap, vwap) when there is not yet enough data for a
        meaningful variance estimate (single bar or zero volume).
        """
        if self.value is None or self._cum_vol == 0.0:
            v = self.value or 0.0
            return v, v
        variance = (self._cum_tp2_vol / self._cum_vol) - self.value ** 2
        std = math.sqrt(max(0.0, variance))
        offset = n_sigma * std
        return self.value + offset, self.value - offset

    def reset(self) -> None:
        """Clear all cumulative state; call at session open."""
        self._cum_tp_vol = 0.0
        self._cum_tp2_vol = 0.0
        self._cum_vol = 0.0
        self.value = None
