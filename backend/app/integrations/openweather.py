import httpx
from app.core.config import settings

class OpenWeatherClient:
    async def current(self, lat: float, lon: float):
        if not settings.openweather_api_key:
            return None
        params = {'lat': lat, 'lon': lon, 'appid': settings.openweather_api_key, 'units': 'metric'}
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(settings.openweather_base_url, params=params)
            response.raise_for_status()
            return response.json()
