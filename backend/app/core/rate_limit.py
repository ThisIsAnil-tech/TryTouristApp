from fastapi import Request, HTTPException, status
from app.core.database import state

async def enforce_rate_limit(request: Request, key: str, limit: int, window_seconds: int, subject: str | None = None) -> None:
    """Counts per client IP, or per `subject` (e.g. the authenticated user) when given."""
    if state.redis is None:
        raise HTTPException(status_code=503, detail='Rate limiting service unavailable')
    client = request.client.host if request.client else 'unknown'
    redis_key = f'rate:{key}:{subject or client}'
    count = await state.redis.incr(redis_key)
    if count == 1:
        await state.redis.expire(redis_key, window_seconds)
    if count > limit:
        ttl = await state.redis.ttl(redis_key)
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=f'Too many requests. Retry in {max(ttl, 1)} seconds.')
