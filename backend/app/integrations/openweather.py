import httpx
from app.core.config import settings


def _endpoint(base: str) -> str:
    # Accept either the full endpoint URL or the bare API root (e.g. '.../v2/').
    base = base.rstrip('/')
    return base if base.endswith('/weather') else f'{base}/weather'

class OpenWeatherClient:
    async def current(self, lat: float, lon: float):
        if not settings.openweather_api_key:
            return None
        params = {'lat': lat, 'lon': lon, 'appid': settings.openweather_api_key, 'units': 'metric'}
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(_endpoint(settings.openweather_base_url), params=params)
            response.raise_for_status()
            return response.json()
