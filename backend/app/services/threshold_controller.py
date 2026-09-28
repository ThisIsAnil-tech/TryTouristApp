"""Adaptive Threshold Controller (406).

Maps a zone risk score (0-100) to the Edge AI confidence threshold: higher risk
lowers the threshold (more sensitive), lower risk raises it (fewer false
alarms). The mobile app mirrors this in adaptive_threshold.dart so it can
adapt offline from its local risk cache.
"""
MAX_THRESHOLD = 0.75
MIN_THRESHOLD = 0.35
DEFAULT_THRESHOLD = 0.65  # used when no risk information is available


def adaptive_threshold(risk_score: float | None) -> float:
    if risk_score is None:
        return DEFAULT_THRESHOLD
    score = max(0.0, min(100.0, float(risk_score)))
    return round(MAX_THRESHOLD - (MAX_THRESHOLD - MIN_THRESHOLD) * score / 100.0, 3)
