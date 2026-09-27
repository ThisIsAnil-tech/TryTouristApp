import httpx
from app.core.config import settings

class NewsApiClient:
    async def search(self, query: str):
        if not settings.news_api_key:
            return None
        params = {'q': query, 'pageSize': 20, 'sortBy': 'publishedAt', 'apiKey': settings.news_api_key, 'language': 'en'}
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(settings.news_api_base_url, params=params)
            response.raise_for_status()
            return response.json()
