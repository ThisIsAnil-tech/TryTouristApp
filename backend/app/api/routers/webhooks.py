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
