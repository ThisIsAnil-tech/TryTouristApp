from app.core.database import state
from app.core.config import settings
from app.utils.time import utcnow

async def system_health() -> dict:
    mongo = False
    redis = False
    try:
        if state.mongo_client:
            await state.mongo_client.admin.command('ping')
            mongo = True
    except Exception:
        pass
    try:
        if state.redis:
            redis = bool(await state.redis.ping())
    except Exception:
        pass
    return {'mongodb': mongo, 'redis': redis, 'twilio_configured': bool(settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_from_number), 'openweather_configured': bool(settings.openweather_api_key), 'newsapi_configured': bool(settings.news_api_key), 'alert_webhook_configured': bool(settings.alert_webhook_url)}
