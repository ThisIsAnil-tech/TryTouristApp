from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from datetime import datetime
import uuid

from app.core.database import get_db
from app.models.user import UserInDB
from app.models.sos import SOSEventInDB
from app.schemas.sos import SOSEventCreate, SOSEventResponse
from app.api.deps import get_current_active_user
from app.services.sos_engine import should_trigger_sos

router = APIRouter()

@router.post("", response_model=SOSEventResponse, status_code=status.HTTP_201_CREATED)
async def create_sos_event(
    sos_in: SOSEventCreate,
    current_user: UserInDB = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    # Retrieve risk score from current location (mocking a dynamic score fetch for now)
    # In a full implementation, this calls the Risk Engine with the provided coords.
    current_risk_score = 50.0 
    
    # Adaptive threshold check for non-manual triggers
    if not should_trigger_sos(
        distress_confidence=sos_in.distress_confidence or 0.0,
        risk_score=current_risk_score,
        trigger_source=sos_in.trigger_source
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Distress confidence does not meet adaptive threshold for SOS trigger"
        )

    event_id = str(uuid.uuid4())
    public_id = f"SOS-{event_id[:8].upper()}"
    
    sos_event = SOSEventInDB(
        _id=event_id,
        event_id_public=public_id,
        user_id=current_user.id,
        device_id_hash=sos_in.device_id_hash,
        trigger_source=sos_in.trigger_source,
        severity="high",
        status="created",
        location={"type": "Point", "coordinates": [sos_in.longitude, sos_in.latitude]},
        risk_score=current_risk_score,
        distress_label=sos_in.distress_label,
        distress_confidence=sos_in.distress_confidence,
        gps_anomaly_type=sos_in.gps_anomaly_type,
        created_at=datetime.utcnow(),
        experiment_run_id=sos_in.experiment_run_id
    )
    
    await db.sos_events.insert_one(sos_event.model_dump(by_alias=True))
    
    # TODO: Kick off communication attempts via Celery/Redis tasks here.
    
    return SOSEventResponse(**sos_event.model_dump(by_alias=True))
