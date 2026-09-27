from fastapi import APIRouter, Depends
from app.api.deps import require_admin, get_db
from fastapi import HTTPException
from app.schemas.communication import CommunicationRetryRequest
from app.services.communication_service import CommunicationService
router = APIRouter(prefix='/communications', tags=['Communications'])

@router.get('/admin')
async def admin_comms(_: dict = Depends(require_admin), db=Depends(get_db)):
    return [x async for x in db.communication_attempts.find({}, {'_id':0}).sort('created_at', -1).limit(300)]

@router.post('/admin/{event_id_public}/retry')
async def retry(event_id_public: str, payload: CommunicationRetryRequest, user=Depends(require_admin), db=Depends(get_db)):
    event=await db.sos_events.find_one({'event_id_public':event_id_public},{'_id':0})
    if not event: raise HTTPException(404,'SOS event not found')
    service=CommunicationService(db)
    if payload.channel=='internet': result=await service.attempt_internet(event)
    elif payload.channel=='sms':
        contacts=[x async for x in db.emergency_contacts.find({'user_id':event['user_id']},{'_id':0})]
        result=await service.attempt_sms(event, contacts)
    elif payload.channel=='mesh': result=await service.create_pending_mesh(event)
    else: raise HTTPException(422,'Unsupported channel')
    from app.services.audit_service import audit
    await audit(db,user['public_id'],'retry_communication','sos_event',event_id_public,{'channel':payload.channel})
    return result
