from app.core.database import state

async def redis_get(key: str):
    return await state.redis.get(key) if state.redis else None
async def redis_set(key: str, value: str, ttl: int = 300):
    if state.redis: await state.redis.set(key, value, ex=ttl)
