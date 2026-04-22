from __future__ import annotations


class Imbalance:
    """Rolling volume imbalance: (buy_vol − sell_vol) / total_vol.

    Measures the directional bias of volume over the accumulated window.
    The value ranges from −1.0 (all selling) to +1.0 (all buying), with
    0.0 indicating a perfectly balanced market.

    Two update paths are provided:

    update_bar(high, low, close, volume)
        Bar-level proxy.  Allocates volume by the close's position within
        the bar's range, the same technique used by Delta.update_bar.

    update_tick(buy_volume, sell_volume)
        Tick-level update with an explicit aggressor-side split from the
        feed.  Suitable for Level 1 tape or footprint data.

    Resetting
    ---------
    Call reset() to start a new accumulation window.  Common choices are
    per-session, per-day, or a rolling N-bar window (accumulate N bars
    then reset).

    Attributes
    ----------
    value : float | None
        Current imbalance in [−1, +1].  None until the first update.
    is_ready : bool
        True once at least one update has been processed.
    """

    def __init__(self) -> None:
        self._buy_vol: float = 0.0
        self._sell_vol: float = 0.0
        self.value: float | None = None

    @property
    def is_ready(self) -> bool:
        return self.value is not None

    def _recompute(self) -> None:
        total = self._buy_vol + self._sell_vol
        if total > 0.0:
            self.value = (self._buy_vol - self._sell_vol) / total

    def update_tick(self, buy_volume: float | int, sell_volume: float | int) -> None:
        """Add an explicit buy/sell volume pair from a trade tick."""
        self._buy_vol += max(0.0, float(buy_volume))
        self._sell_vol += max(0.0, float(sell_volume))
        self._recompute()

    def update_bar(self, high: float, low: float, close: float, volume: int) -> None:
        """Estimate buy/sell split from the close position within the bar range.

        Uses the identical allocation as Delta.update_bar so the two
        indicators remain consistent when both run on the same bar feed.
        """
        if volume <= 0:
            return
        bar_range = high - low
        buy_ratio = (close - low) / bar_range if bar_range > 0.0 else 0.5
        self._buy_vol += volume * buy_ratio
        self._sell_vol += volume * (1.0 - buy_ratio)
        self._recompute()

    def reset(self) -> None:
        """Clear accumulated volume and return to the unready state."""
        self._buy_vol = 0.0
        self._sell_vol = 0.0
        self.value = None
