"""Periodically refreshes the Risk Score Database for zones with recent tourist activity."""
import asyncio
from datetime import timedelta
import structlog
from app.core.config import settings
from app.core.database import state
from app.services.risk_service import RiskService
from app.utils.time import utcnow

log = structlog.get_logger()
MAX_ZONES_PER_CYCLE = 50


async def refresh_once() -> int:
    db = state.db
    if db is None:
        return 0
    if state.redis is not None:
        # Only one backend worker refreshes per interval; the providers have daily budgets.
        if not await state.redis.set('risk_refresh_lock', '1', nx=True, ex=max(settings.risk_refresh_interval_seconds - 10, 30)):
            return 0
    since = utcnow() - timedelta(hours=1)
    pipeline = [
        {'$match': {'recorded_at': {'$gte': since}}},
        {'$group': {'_id': {'lat': {'$round': ['$lat', 2]}, 'lon': {'$round': ['$lon', 2]}}, 'last': {'$max': '$recorded_at'}}},
        {'$sort': {'last': -1}}, {'$limit': MAX_ZONES_PER_CYCLE},
    ]
    zones = [z['_id'] async for z in db.location_events.aggregate(pipeline)]
    service = RiskService(db)
    refreshed = 0
    for zone in zones:
        try:
            await service.calculate(zone['lat'], zone['lon'], refresh_external=True)
            refreshed += 1
        except Exception as exc:  # one failing zone must not stop the cycle
            log.warning('risk_refresh_failed', zone=zone, error=str(exc)[:200])
    return refreshed


async def run_forever() -> None:
    while True:
        try:
            count = await refresh_once()
            if count:
                log.info('risk_refresh_cycle', zones=count)
        except Exception as exc:
            log.warning('risk_refresh_cycle_failed', error=str(exc)[:200])
        await asyncio.sleep(settings.risk_refresh_interval_seconds)
