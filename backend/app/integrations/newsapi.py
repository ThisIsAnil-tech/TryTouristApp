import httpx
from app.core.config import settings


def _endpoint(base: str) -> str:
    # Accept either the full endpoint URL or the bare API root (e.g. '.../v2/').
    base = base.rstrip('/')
    return base if base.endswith('/everything') else f'{base}/everything'

class NewsApiClient:
    async def search(self, query: str):
        if not settings.news_api_key:
            return None
        params = {'q': query, 'pageSize': 20, 'sortBy': 'publishedAt', 'apiKey': settings.news_api_key, 'language': 'en'}
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(_endpoint(settings.news_api_base_url), params=params)
            response.raise_for_status()
            return response.json()
