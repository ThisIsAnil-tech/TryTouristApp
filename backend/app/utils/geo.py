from math import radians, sin, cos, asin, sqrt

def geocell(lat: float, lon: float, precision: int = 2) -> str:
    return f'{round(lat, precision):.{precision}f}:{round(lon, precision):.{precision}f}'

def haversine_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0
    p1, p2 = radians(lat1), radians(lat2)
    dp = radians(lat2 - lat1)
    dl = radians(lon2 - lon1)
    a = sin(dp/2)**2 + cos(p1) * cos(p2) * sin(dl/2)**2
    return 2 * r * asin(sqrt(a))
