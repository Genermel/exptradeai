from datetime import datetime, timedelta
from typing import Dict, List, Optional


class RiskValidator:
    """Basic risk validation helpers."""

    def __init__(self):
        self.last_signals: Dict[str, datetime] = {}
        self.active_positions = 0
        self.max_positions = 5
        self.min_reward_risk = 1.5
        self.cooldown_minutes = 5

    def validate_signal(self, symbol: str, direction: str, entry_price: float,
                       stop_price: float, target_price: float) -> bool:
        """Validate if a signal passes risk checks.

        Args:
            symbol: Trading symbol
            direction: 'long' or 'short'
            entry_price: Entry price
            stop_price: Stop loss price
            target_price: Target price

        Returns:
            True if signal passes all risk checks
        """
        # Check reward:risk ratio
        if not self._check_reward_risk(entry_price, stop_price, target_price, direction):
            return False

        # Check cooldown
        if not self._check_cooldown(symbol):
            return False

        # Check max positions
        if not self._check_max_positions():
            return False

        # Check duplicate signals
        if not self._check_duplicate_signal(symbol, direction):
            return False

        return True

    def _check_reward_risk(self, entry: float, stop: float, target: float, direction: str) -> bool:
        """Check minimum reward:risk ratio."""
        risk = abs(entry - stop)
        reward = abs(target - entry)

        if risk == 0:
            return False

        ratio = reward / risk
        return ratio >= self.min_reward_risk

    def _check_cooldown(self, symbol: str) -> bool:
        """Check if enough time has passed since last signal for this symbol."""
        last_signal = self.last_signals.get(symbol)
        if last_signal is None:
            return True

        cooldown_end = last_signal + timedelta(minutes=self.cooldown_minutes)
        return datetime.now() >= cooldown_end

    def _check_max_positions(self) -> bool:
        """Check if under max concurrent positions limit."""
        return self.active_positions < self.max_positions

    def _check_duplicate_signal(self, symbol: str, direction: str) -> bool:
        """Check for duplicate signals (same symbol/direction recently)."""
        # Simplified - in reality, check recent signals
        return True

    def record_signal(self, symbol: str) -> None:
        """Record that a signal was taken."""
        self.last_signals[symbol] = datetime.now()
        self.active_positions += 1

    def record_exit(self, symbol: str) -> None:
        """Record that a position was closed."""
        if self.active_positions > 0:
            self.active_positions -= 1