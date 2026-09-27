from fastapi import APIRouter, Depends, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from datetime import datetime
import uuid

from app.core.database import get_db
from app.models.user import UserInDB
from app.models.sos import LocationEventInDB
from app.schemas.sos import LocationIngest
from app.api.deps import get_current_active_user

router = APIRouter()

@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest_location(
    location_in: LocationIngest,
    current_user: UserInDB = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    event_id = str(uuid.uuid4())
    location_event = LocationEventInDB(
        _id=event_id,
        user_id=current_user.id,
        device_id_hash=location_in.device_id_hash,
        location={"type": "Point", "coordinates": [location_in.longitude, location_in.latitude]},
        accuracy_m=location_in.accuracy_m,
        speed_mps=location_in.speed_mps,
        heading_deg=location_in.heading_deg,
        timestamp=location_in.timestamp
    )
    
    await db.location_events.insert_one(location_event.model_dump(by_alias=True))
    return {"status": "accepted", "event_id": event_id}
