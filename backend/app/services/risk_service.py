from app.integrations.openweather import OpenWeatherClient
from app.integrations.newsapi import NewsApiClient
from app.utils.geo import geocell
from app.utils.time import utcnow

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

    async def calculate(self, lat, lon, place_name=None, refresh_external=False):
        cell = geocell(lat, lon)
        cached = await self.db.risk_snapshots.find_one({'geocell': cell}, sort=[('created_at', -1)])
        if cached and not refresh_external and (utcnow() - cached['created_at']).total_seconds() < 900:
            return cached
        weather_data = await self.weather.current(lat, lon)
        query = place_name or f'{lat:.2f},{lon:.2f}'
        news_data = await self.news.search(f'({query}) AND (accident OR crime OR emergency OR warning OR flood OR storm)')
        historical_count = await self.db.sos_events.count_documents({'geocell': cell})
        weather_component = self.weather_score(weather_data)
        news_component = self.news_score(news_data)
        historical_component = min(historical_count * 10.0, 100.0)
        weighted = []
        if weather_component is not None: weighted.append((0.40, weather_component))
        if news_component is not None: weighted.append((0.35, news_component))
        if weather_component is None and news_component is None:
            raise RuntimeError('No live environmental risk source configured')
        weighted.append((0.25, historical_component))
        weight_sum = sum(w for w,_ in weighted)
        score = round(sum(w*v for w,v in weighted) / weight_sum, 2) if weight_sum else None
        if score is None: raise RuntimeError('Risk inputs unavailable')
        level = 'low' if score < 33.3 else 'medium' if score < 66.7 else 'high'
        threshold = round(max(0.35, min(0.75, 0.75 - score * 0.004)), 3)
        doc = {
            'geocell': cell, 'score': score, 'level': level,
            'components': {'weather': weather_component, 'news': news_component, 'historical': historical_component, 'available_inputs': [k for k,v in [('weather',weather_component),('news',news_component),('historical',historical_component)] if v is not None], 'historical_count': historical_count},
            'adaptive_audio_threshold': threshold, 'created_at': utcnow()
        }
        await self.db.risk_snapshots.insert_one(doc)
        return doc
