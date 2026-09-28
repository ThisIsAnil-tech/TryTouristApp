from fastapi import APIRouter, Request, HTTPException
from app.core.config import settings
from app.core.database import state
from app.integrations.twilio import TwilioClient
from datetime import datetime, timezone
router = APIRouter(prefix='/webhooks', tags=['Webhooks'])

@router.post('/twilio/status')
async def twilio_status(request: Request):
    form = dict(await request.form())
    if settings.twilio_validate_signature:
        signature = request.headers.get('X-Twilio-Signature','')
        url = str(request.url)
        if not TwilioClient().validate_signature(url, form, signature):
            raise HTTPException(403, 'Invalid Twilio signature')
    if state.db is not None:
        sid = form.get('MessageSid')
        if sid:
            await state.db.communication_attempts.update_one({'provider_id': sid}, {'$set': {'provider_status': form.get('MessageStatus'), 'updated_at': datetime.now(timezone.utc)}})
    return {'status': 'accepted'}


@router.post('/twilio/inbound')
async def twilio_inbound(request: Request):
    """SMS tier: the phone texts a signed EG1 packet to the Twilio number when it has cellular but no internet."""
    from fastapi.responses import Response
    from app.services import packet_service
    from app.services.sos_service import SOSService
    form = dict(await request.form())
    if settings.twilio_validate_signature:
        if not TwilioClient().validate_signature(str(request.url), form, request.headers.get('X-Twilio-Signature', '')):
            raise HTTPException(403, 'Invalid Twilio signature')
    empty = Response('<?xml version="1.0" encoding="UTF-8"?><Response/>', media_type='application/xml')
    body = (form.get('Body') or '').strip()
    if state.db is None or not body.startswith(packet_service.PREFIX + '|'):
        return empty
    try:
        user, payload = await packet_service.verify(state.db, body)
    except packet_service.PacketError as exc:
        await state.db.communication_attempts.insert_one({'channel': 'sms', 'direction': 'device_to_backend', 'status': 'rejected', 'error': str(exc), 'created_at': datetime.now(timezone.utc)})
        return empty
    await SOSService(state.db).create(user, {**payload, 'delivered_via': 'sms'})
    return empty
