from fastapi import APIRouter
from app.services.system_service import system_health

router = APIRouter(tags=['Health'])

@router.get('/health/live')
async def live(): return {'status': 'ok'}

@router.get('/health/ready')
async def ready():
    data = await system_health()
    ok = data['mongodb'] and data['redis']
    return {'status': 'ready' if ok else 'degraded', **data}
