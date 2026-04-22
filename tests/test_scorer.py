import pytest

from exptradeai.signals.scorer import SignalScorer


class TestSignalScorer:
    """Unit tests for signal scoring logic."""

    def setup_method(self) -> None:
        self.scorer = SignalScorer()

    def test_high_score_long_signal(self) -> None:
        features = {
            "vwap_alignment": True,
            "ema_alignment": True,
            "breakout_strength": 3.0,
            "volume_confirmation": True,
            "delta_confirmation": True,
            "imbalance": 0.3,
            "room_to_next_level": 0.03,
            "session_quality": 0.9,
        }
        score, label = self.scorer.score(features, "long")
        assert score > 70
        assert label == "high"

    def test_medium_score_signal(self) -> None:
        features = {
            "vwap_alignment": True,
            "ema_alignment": True,
            "breakout_strength": 1.5,
            "volume_confirmation": True,
            "delta_confirmation": True,
            "imbalance": 0.2,
            "room_to_next_level": 0.02,
            "session_quality": 0.7,
        }
        score, label = self.scorer.score(features, "long")
        assert 40 <= score <= 70
        assert label == "medium"

    def test_low_score_signal(self) -> None:
        features = {
            "vwap_alignment": False,
            "ema_alignment": False,
            "breakout_strength": 0.1,
            "volume_confirmation": False,
            "delta_confirmation": False,
            "imbalance": -0.1,
            "room_to_next_level": 0.005,
            "session_quality": 0.3,
        }
        score, label = self.scorer.score(features, "long")
        assert score < 40
        assert label == "low"

    def test_short_signal_scoring(self) -> None:
        features = {
            "vwap_alignment": False,
            "ema_alignment": False,
            "breakout_strength": 2.0,
            "volume_confirmation": True,
            "delta_confirmation": False,
            "imbalance": -0.2,
            "room_to_next_level": 0.02,
            "session_quality": 0.8,
        }
        score, label = self.scorer.score(features, "short")
        assert score > 50

    def test_score_bounds(self) -> None:
        high = {
            "vwap_alignment": True,
            "ema_alignment": True,
            "breakout_strength": 10.0,
            "volume_confirmation": True,
            "delta_confirmation": True,
            "imbalance": 1.0,
            "room_to_next_level": 0.1,
            "session_quality": 1.0,
        }
        score, _ = self.scorer.score(high, "long")
        assert 0 <= score <= 100

        low = {
            "vwap_alignment": False,
            "ema_alignment": False,
            "breakout_strength": 0,
            "volume_confirmation": False,
            "delta_confirmation": False,
            "imbalance": -1.0,
            "room_to_next_level": 0,
            "session_quality": 0,
        }
        score, _ = self.scorer.score(low, "long")
        assert 0 <= score <= 100
