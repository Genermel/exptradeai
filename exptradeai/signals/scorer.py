from typing import Any, Dict


class SignalScorer:
    """Confluence scoring system for long/short setups."""

    def __init__(self):
        self.weights = {
            'vwap_alignment': 0.15,
            'ema_alignment': 0.15,
            'breakout_strength': 0.20,
            'volume_confirmation': 0.10,
            'delta_confirmation': 0.10,
            'imbalance': 0.10,
            'room_to_next_level': 0.10,
            'session_quality': 0.10
        }

    def score(self, features: Dict[str, Any], direction: str) -> tuple[float, str]:
        """Calculate confluence score for a signal.

        Args:
            features: Dictionary of signal features
            direction: 'long' or 'short'

        Returns:
            Tuple of (score, label) where score is 0-100 and label is low/medium/high
        """
        score = 0.0

        # VWAP alignment (price > VWAP for longs, etc.)
        if direction == 'long' and features.get('vwap_alignment', False):
            score += self.weights['vwap_alignment'] * 100
        elif direction == 'short' and not features.get('vwap_alignment', True):
            score += self.weights['vwap_alignment'] * 100

        # EMA alignment
        if features.get('ema_alignment', False):
            score += self.weights['ema_alignment'] * 100

        # Breakout strength (normalized)
        breakout_strength = min(features.get('breakout_strength', 0), 5.0)  # Cap at 5 ATRs
        score += self.weights['breakout_strength'] * (breakout_strength / 5.0) * 100

        # Volume confirmation
        if features.get('volume_confirmation', False):
            score += self.weights['volume_confirmation'] * 100

        # Delta confirmation (positive delta for longs)
        if direction == 'long' and features.get('delta_confirmation', False):
            score += self.weights['delta_confirmation'] * 100
        elif direction == 'short' and not features.get('delta_confirmation', True):
            score += self.weights['delta_confirmation'] * 100

        # Imbalance (positive for longs)
        imbalance = features.get('imbalance', 0)
        if (direction == 'long' and imbalance > 0) or (direction == 'short' and imbalance < 0):
            score += self.weights['imbalance'] * abs(imbalance) * 100

        # Room to next level (more room = higher score)
        room = min(features.get('room_to_next_level', 0), 0.05)  # Cap at 5%
        score += self.weights['room_to_next_level'] * (room / 0.05) * 100

        # Session quality
        session_quality = features.get('session_quality', 0.5)
        score += self.weights['session_quality'] * session_quality * 100

        # Determine label
        if score >= 70:
            label = 'high'
        elif score >= 40:
            label = 'medium'
        else:
            label = 'low'

        return round(score, 1), label