from app.integrations.openweather import OpenWeatherClient
from app.integrations.newsapi import NewsApiClient
from app.services.threshold_controller import adaptive_threshold
from app.utils.geo import geocell
from app.utils.time import utcnow

CACHE_SECONDS = 900


class RiskService:
    def __init__(self, db):
        self.db = db
        self.weather = OpenWeatherClient()
        self.news = NewsApiClient()

    @staticmethod
    def weather_score(data):
        if not data: return None
        score = 0.0
        wind = float(data.get('wind', {}).get('speed', 0))
        rain = float(data.get('rain', {}).get('1h', 0)) if isinstance(data.get('rain'), dict) else 0
        visibility = float(data.get('visibility', 10000))
        if wind >= 15: score += 35
        elif wind >= 10: score += 20
        if rain >= 10: score += 35
        elif rain >= 2: score += 15
        if visibility < 1000: score += 25
        elif visibility < 3000: score += 10
        return min(score, 100.0)

    @staticmethod
    def news_score(data):
        if not data: return None
        articles = data.get('articles', [])
        keywords = ('accident', 'crime', 'danger', 'storm', 'flood', 'fire', 'emergency', 'warning')
        relevant = sum(1 for a in articles if any(k in ((a.get('title') or '') + ' ' + (a.get('description') or '')).lower() for k in keywords))
        return min(relevant * 15.0, 100.0)

    async def latest(self, lat, lon) -> dict | None:
        return await self.db.risk_snapshots.find_one({'geocell': geocell(lat, lon)}, {'_id': 0}, sort=[('created_at', -1)])

    async def calculate(self, lat, lon, place_name=None, refresh_external=False):
        cell = geocell(lat, lon)
        cached = await self.latest(lat, lon)
        if cached and not refresh_external and (utcnow() - cached['created_at']).total_seconds() < CACHE_SECONDS:
            return cached
        failures = {}
        try:
            weather_component = self.weather_score(await self.weather.current(lat, lon))
        except Exception as exc:
            weather_component, failures['weather'] = None, str(exc)[:200]
        try:
            query = place_name or f'{lat:.2f},{lon:.2f}'
            news_component = self.news_score(await self.news.search(f'({query}) AND (accident OR crime OR emergency OR warning OR flood OR storm)'))
        except Exception as exc:
            news_component, failures['news'] = None, str(exc)[:200]
        # Real emergencies in this cell (false alarms the tourist cancelled do not count) plus imported
        # public incident records (scripts/seed_incident_history.py).
        historical_count = (await self.db.sos_events.count_documents({'geocell': cell, 'status': {'$nin': ['cancelled', 'rejected']}})
                            + await self.db.incident_history.count_documents({'geocell': cell}))
        historical_component = min(historical_count * 10.0, 100.0)
        weighted = [(0.25, historical_component)]
        if weather_component is not None: weighted.append((0.40, weather_component))
        if news_component is not None: weighted.append((0.35, news_component))
        score = round(sum(w * v for w, v in weighted) / sum(w for w, _ in weighted), 2)
        level = 'low' if score < 33.3 else 'medium' if score < 66.7 else 'high'
        doc = {
            'geocell': cell, 'lat': round(lat, 2), 'lon': round(lon, 2), 'score': score, 'level': level,
            'components': {'weather': weather_component, 'news': news_component, 'historical': historical_component,
                           'available_inputs': [k for k, v in [('weather', weather_component), ('news', news_component), ('historical', historical_component)] if v is not None],
                           'historical_count': historical_count},
            # Only historical incidents were available: the score is still usable but less informed.
            'degraded': weather_component is None and news_component is None,
            'source_failures': failures,
            'adaptive_audio_threshold': adaptive_threshold(score), 'created_at': utcnow(),
        }
        await self.db.risk_snapshots.insert_one(dict(doc))
        return doc
