from typing import Dict, Optional


class BreakoutDetector:
    """Breakout detection using ATR and reference levels."""

    def __init__(self, breakout_threshold: float = 1.0):
        self.breakout_threshold = breakout_threshold
        self.reference_level: Optional[float] = None

    def detect(self, price: float, atr: Optional[float], reference_level: Optional[float]) -> Optional[Dict[str, str]]:
        """Detect breakout signals.

        Args:
            price: Current price
            atr: Current ATR value
            reference_level: Reference level (e.g., EMA, support/resistance)

        Returns:
            Dict with 'direction' key if breakout detected, None otherwise
        """
        if atr is None or reference_level is None or atr == 0:
            return None

        threshold_distance = atr * self.breakout_threshold

        if price > reference_level + threshold_distance:
            return {'direction': 'long'}
        elif price < reference_level - threshold_distance:
            return {'direction': 'short'}

        return None

    def set_reference_level(self, level: float) -> None:
        """Set the reference level for breakout detection."""
        self.reference_level = level