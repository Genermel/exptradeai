from __future__ import annotations


class EMA:
    """Exponential Moving Average seeded from an SMA over the first `period` bars.

    Seeding with an SMA removes the startup bias that occurs when the EMA
    is initialised to the first price.  Without seeding, the indicator
    lags the market for the first `period` bars and can fire false signals
    early in a session.

    Once enough bars have been collected for the SMA seed, the standard
    EMA formula applies:

        EMA_t = price_t × k + EMA_{t-1} × (1 − k)
        where  k = 2 / (period + 1)

    Attributes
    ----------
    value : float | None
        Current EMA.  None until `period` bars have been processed.
    is_ready : bool
        True once value is available.
    period : int
        Lookback window.
    """

    def __init__(self, period: int) -> None:
        if period < 1:
            raise ValueError(f"period must be ≥ 1, got {period}")
        self.period = period
        self._k = 2.0 / (period + 1)
        self._seed_buf: list[float] = []
        self.value: float | None = None

    @property
    def is_ready(self) -> bool:
        return self.value is not None

    def update(self, price: float) -> None:
        """Process one new price.

        While the seed buffer is filling (fewer than `period` bars seen)
        the value stays None.  Once the buffer is full the seed SMA is
        computed, stored as the first EMA value, and the buffer is
        released.  Subsequent calls apply the EMA multiplier directly.
        """
        if self.value is None:
            self._seed_buf.append(price)
            if len(self._seed_buf) >= self.period:
                self.value = sum(self._seed_buf) / self.period
                self._seed_buf.clear()
            return
        self.value = price * self._k + self.value * (1.0 - self._k)

    def reset(self) -> None:
        """Clear all state; indicator returns to the unready condition."""
        self._seed_buf.clear()
        self.value = None
