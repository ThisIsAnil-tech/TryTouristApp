from fastapi import APIRouter, Request, HTTPException, status, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from twilio.request_validator import RequestValidator
from datetime import datetime
from app.core.config import settings
from app.core.database import get_db

router = APIRouter()
validator = RequestValidator(settings.TWILIO_AUTH_TOKEN)

@router.post("/twilio/status")
async def twilio_status_callback(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    form_data = await request.form()
    
    if settings.TWILIO_VALIDATE_SIGNATURE:
        signature = request.headers.get("X-Twilio-Signature", "")
        url = str(request.url)
        # Twilio request validation
        if not validator.validate(url, form_data, signature):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Twilio signature")

    message_sid = form_data.get("MessageSid")
    message_status = form_data.get("MessageStatus")
    
    if message_sid:
        update_doc = {"status": message_status}
        if message_status == "delivered":
            update_doc["delivered_at"] = datetime.utcnow()
        elif message_status in ["failed", "undelivered"]:
            update_doc["failed_at"] = datetime.utcnow()
            
        await db.communication_attempts.update_one(
            {"provider_message_id": message_sid, "channel": "sms"},
            {"$set": update_doc}
        )

    return {"status": "processed"}
