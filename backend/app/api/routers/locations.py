from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_db, get_current_user
from app.schemas.location import LocationIngest
from app.services.device_service import DeviceService
from app.services.gps_anomaly_service import GPSAnomalyService
from app.utils.ids import new_id
from app.utils.time import utcnow
router = APIRouter(prefix='/locations', tags=['Locations'])

@router.post('/ingest')
async def ingest(payload: LocationIngest, user=Depends(get_current_user), db=Depends(get_db)):
    if not await DeviceService(db).assert_owned(user['public_id'], payload.device_id_hash):
        raise HTTPException(403, 'Device is not owned by authenticated user')
    previous = await db.location_events.find_one({'user_id': user['public_id'], 'device_id_hash': payload.device_id_hash}, sort=[('recorded_at', -1)], projection={'_id':0})
    current = payload.model_dump()
    current['received_at'] = utcnow()
    anomaly = await GPSAnomalyService().evaluate(current, previous)
    doc = {**current, 'record_id': new_id('loc'), 'user_id': user['public_id'], 'anomaly': anomaly}
    await db.location_events.insert_one(doc)
    doc.pop('_id', None)
    return doc

@router.get('/history')
async def history(limit: int = 100, user=Depends(get_current_user), db=Depends(get_db)):
    limit = min(max(limit, 1), 500)
    return [x async for x in db.location_events.find({'user_id': user['public_id']}, {'_id':0}).sort('recorded_at', -1).limit(limit)]

@router.get('/latest')
async def latest(user=Depends(get_current_user), db=Depends(get_db)):
    return await db.location_events.find_one({'user_id': user['public_id']}, {'_id':0}, sort=[('recorded_at', -1)])
