from fastapi import APIRouter, Depends, Request, HTTPException
from app.api.deps import get_db, get_current_user, require_admin
from app.core.rate_limit import enforce_rate_limit
from app.core.config import settings
from app.schemas.sos import SOSCreate
from app.services.sos_service import SOSService
router = APIRouter(prefix='/sos', tags=['SOS'])

@router.post('')
async def create(request: Request, payload: SOSCreate, user=Depends(get_current_user), db=Depends(get_db)):
    await enforce_rate_limit(request, 'sos', int(settings.sos_rate_limit.split('/')[0]), 60)
    try:
        return await SOSService(db).create(user, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(403, str(exc)) from exc

@router.get('/mine')
async def mine(user=Depends(get_current_user), db=Depends(get_db)):
    return [x async for x in db.sos_events.find({'user_id': user['public_id']}, {'_id':0}).sort('created_at', -1).limit(100)]

@router.get('/admin')
async def admin_events(_: dict = Depends(require_admin), db=Depends(get_db)):
    return [x async for x in db.sos_events.find({}, {'_id':0}).sort('created_at', -1).limit(200)]

@router.post('/admin/{event_id_public}/resolve')
async def resolve(event_id_public: str, user=Depends(require_admin), db=Depends(get_db)):
    result = await db.sos_events.update_one({'event_id_public': event_id_public}, {'$set': {'status':'resolved','resolved_by':user['public_id']}})
    if result.matched_count == 0: raise HTTPException(404, 'SOS event not found')
    from app.services.audit_service import audit
    await audit(db, user['public_id'], 'resolve_sos', 'sos_event', event_id_public)
    return {'event_id_public':event_id_public,'status':'resolved'}
