from fastapi import APIRouter, Depends
from app.api.deps import get_db, get_current_user, require_admin
from app.schemas.device import DeviceRegisterRequest
from app.services.device_service import DeviceService
from app.core.config import settings
router = APIRouter(prefix='/devices', tags=['Devices'])

@router.post('/register')
async def register(payload: DeviceRegisterRequest, user=Depends(get_current_user), db=Depends(get_db)):
    device = await DeviceService(db).register(user['public_id'], payload.model_dump())
    # The phone keeps these for offline SMS/mesh emergencies: its signing key and the SMS gateway number.
    return {**device, 'sms_gateway_number': settings.sms_gateway_number or settings.twilio_from_number or None}

@router.get('')
async def list_devices(user=Depends(get_current_user), db=Depends(get_db)):
    return await DeviceService(db).list(user['public_id'])

@router.get('/admin')
async def admin_devices(_: dict = Depends(require_admin), db=Depends(get_db)):
    return [x async for x in db.devices.find({}, {'_id':0, 'mesh_key':0}).sort('created_at', -1).limit(1000)]
