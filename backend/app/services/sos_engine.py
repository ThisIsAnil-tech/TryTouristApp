def calculate_dynamic_risk_score(
    static_zone_score: float, 
    weather_score: float, 
    news_score: float, 
    history_score: float
) -> float:
    # Example logic matching specs (weights could be stored in DB configuration)
    w_static = 0.4
    w_weather = 0.3
    w_news = 0.2
    w_history = 0.1
    
    raw_score = (
        w_static * static_zone_score +
        w_weather * weather_score +
        w_news * news_score +
        w_history * history_score
    )
    return max(0.0, min(100.0, raw_score))

def calculate_adaptive_threshold(risk_score: float) -> float:
    """
    Adaptive Threshold logic from specification:
    threshold = clip(0.85 - 0.25*(risk_score/100), 0.60, 0.85)
    Higher risk score -> Lower required confidence threshold for SOS.
    """
    threshold = 0.85 - 0.25 * (risk_score / 100.0)
    return max(0.60, min(0.85, threshold))

def should_trigger_sos(
    distress_confidence: float, 
    risk_score: float, 
    trigger_source: str
) -> bool:
    if trigger_source == "manual":
        return True
    
    adaptive_threshold = calculate_adaptive_threshold(risk_score)
    if distress_confidence >= adaptive_threshold:
        return True
        
    return False
