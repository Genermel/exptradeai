import pytest

from exptradeai.signals.scorer import SignalScorer


class TestSignalScorer:
    """Unit tests for signal scoring logic."""

    def setup_method(self):
        self.scorer = SignalScorer()

    def test_high_score_long_signal(self):
        """Test high-scoring long signal."""
        features = {
            'vwap_alignment': True,
            'ema_alignment': True,
            'breakout_strength': 3.0,
            'volume_confirmation': True,
            'delta_confirmation': True,
            'imbalance': 0.3,
            'room_to_next_level': 0.03,
            'session_quality': 0.9
        }

        score, label = self.scorer.score(features, 'long')
        assert score > 70
        assert label == 'high'

    def test_medium_score_signal(self):
        """Test medium-scoring signal."""
        features = {
            'vwap_alignment': True,
            'ema_alignment': True,  # Changed to True
            'breakout_strength': 1.5,  # Increased
            'volume_confirmation': True,  # Changed to True
            'delta_confirmation': True,
            'imbalance': 0.2,  # Increased
            'room_to_next_level': 0.02,  # Increased
            'session_quality': 0.7  # Increased
        }

        score, label = self.scorer.score(features, 'long')
        assert 40 <= score <= 70
        assert label == 'medium'

    def test_low_score_signal(self):
        """Test low-scoring signal."""
        features = {
            'vwap_alignment': False,
            'ema_alignment': False,
            'breakout_strength': 0.1,
            'volume_confirmation': False,
            'delta_confirmation': False,
            'imbalance': -0.1,
            'room_to_next_level': 0.005,
            'session_quality': 0.3
        }

        score, label = self.scorer.score(features, 'long')
        assert score < 40
        assert label == 'low'

    def test_short_signal_scoring(self):
        """Test short signal scoring."""
        features = {
            'vwap_alignment': False,  # Good for shorts
            'ema_alignment': False,   # Assuming bearish alignment
            'breakout_strength': 2.0,
            'volume_confirmation': True,
            'delta_confirmation': False,  # Negative delta good for shorts
            'imbalance': -0.2,
            'room_to_next_level': 0.02,
            'session_quality': 0.8
        }

        score, label = self.scorer.score(features, 'short')
        assert score > 50  # Should be decent score

    def test_score_bounds(self):
        """Test that scores are within 0-100 bounds."""
        features = {
            'vwap_alignment': True,
            'ema_alignment': True,
            'breakout_strength': 10.0,  # Very high
            'volume_confirmation': True,
            'delta_confirmation': True,
            'imbalance': 1.0,
            'room_to_next_level': 0.1,  # Very high
            'session_quality': 1.0
        }

        score, label = self.scorer.score(features, 'long')
        assert 0 <= score <= 100

        # Test with all False/low values
        low_features = {
            'vwap_alignment': False,
            'ema_alignment': False,
            'breakout_strength': 0,
            'volume_confirmation': False,
            'delta_confirmation': False,
            'imbalance': -1.0,
            'room_to_next_level': 0,
            'session_quality': 0
        }

        score, label = self.scorer.score(low_features, 'long')
        assert 0 <= score <= 100