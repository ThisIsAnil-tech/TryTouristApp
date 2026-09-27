def decide(trigger_source: str, distress_confidence: float | None, gps_anomaly: bool, risk_score: float, threshold: float) -> dict:
    if trigger_source == 'manual': return {'trigger': True, 'reason': 'manual'}
    audio_ok = distress_confidence is not None and distress_confidence >= threshold
    gps_ok = gps_anomaly
    if trigger_source == 'audio': return {'trigger': audio_ok, 'reason': 'audio_confidence'}
    if trigger_source == 'gps': return {'trigger': gps_ok, 'reason': 'gps_anomaly'}
    return {'trigger': audio_ok or gps_ok, 'reason': 'audio_or_gps'}
