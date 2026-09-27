from app.utils.geo import haversine_km

class GPSAnomalyService:
    async def evaluate(self, current: dict, previous: dict | None) -> dict:
        if previous is None:
            return {'is_anomaly': False, 'reason': None, 'route_deviation_km': 0.0, 'stopped': False}
        distance_km = haversine_km(previous['lat'], previous['lon'], current['lat'], current['lon'])
        dt = max((current['recorded_at'] - previous['recorded_at']).total_seconds(), 1.0)
        speed_kmh = distance_km / dt * 3600
        reported_speed = (current.get('speed_mps') or 0) * 3.6
        stopped = distance_km < 0.02 and dt >= 300
        deviation = 0.0
        if current.get('planned_lat') is not None and current.get('planned_lon') is not None:
            deviation = haversine_km(current['lat'], current['lon'], current['planned_lat'], current['planned_lon'])
        route_deviation = deviation > 0.5
        speed_inconsistent = abs(speed_kmh - reported_speed) > 40 if current.get('speed_mps') is not None else False
        anomaly = stopped or route_deviation or speed_inconsistent
        reasons = []
        if stopped: reasons.append('prolonged_stoppage')
        if route_deviation: reasons.append('route_deviation')
        if speed_inconsistent: reasons.append('speed_inconsistency')
        return {'is_anomaly': anomaly, 'reason': ','.join(reasons) if reasons else None, 'route_deviation_km': round(deviation, 3), 'stopped': stopped}
