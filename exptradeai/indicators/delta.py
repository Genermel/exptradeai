from __future__ import annotations


class Delta:
    """Cumulative order-flow delta: buy volume minus sell volume.

    Delta is the primary order-flow metric in futures trading.  Positive
    delta means buyers are aggressive (lifting the offer); negative delta
    means sellers are aggressive (hitting the bid).

    Two update paths are provided:

    update_bar(high, low, close, volume)
        Bar-level proxy that allocates volume by the close's position
        within the bar's high–low range.  A close at the high implies
        all buying; a close at the low implies all selling.  Suitable
        when only OHLCV data is available.

    update_tick(buy_volume, sell_volume)
        Tick-level update with an explicit aggressor-side split.
        Use this when the feed provides per-trade side information.

    update(signed_volume) — legacy interface
        Positive values are treated as buy volume, negative as sell.

    Resetting
    ---------
    Call reset() at the start of each session (for session delta) or
    each bar (for per-bar delta).  The choice determines whether you
    are measuring intra-session bias or intra-bar micro-structure.

    Attributes
    ----------
    value : int
        Net delta.  Starts at 0 (neutral) and is always safe to read.
    buy_volume, sell_volume : int
        Gross one-sided volumes since the last reset.
    total_volume : int
        buy_volume + sell_volume.
    is_ready : bool
        True once any volume has been recorded.
    """

    def __init__(self) -> None:
        self.buy_volume: int = 0
        self.sell_volume: int = 0

    @property
    def value(self) -> int:
        """Net delta: positive = net buying pressure."""
        return self.buy_volume - self.sell_volume

    @property
    def total_volume(self) -> int:
        return self.buy_volume + self.sell_volume

    @property
    def is_ready(self) -> bool:
        return self.total_volume > 0

    def update(self, signed_volume: int) -> None:
        """Legacy interface: positive = buy side, negative = sell side."""
        if signed_volume >= 0:
            self.buy_volume += signed_volume
        else:
            self.sell_volume += -signed_volume

    def update_tick(self, buy_volume: int, sell_volume: int) -> None:
        """Add an explicit buy/sell volume pair from a trade tick."""
        self.buy_volume += max(0, buy_volume)
        self.sell_volume += max(0, sell_volume)

    def update_bar(self, high: float, low: float, close: float, volume: int) -> None:
        """Estimate buy/sell split from the close position within the bar range.

        The allocation fraction is (close − low) / (high − low).  A close
        exactly at the high assigns all volume to buyers; at the low, to
        sellers.  Flat bars (high == low) are split 50/50.
        """
        if volume <= 0:
            return
        bar_range = high - low
        if bar_range > 0.0:
            buy_ratio = (close - low) / bar_range
        else:
            buy_ratio = 0.5  # flat bar: neutral split
        self.buy_volume += round(volume * buy_ratio)
        self.sell_volume += volume - round(volume * buy_ratio)

    def reset(self) -> None:
        """Zero out all accumulated volume."""
        self.buy_volume = 0
        self.sell_volume = 0
