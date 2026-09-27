from fastapi import APIRouter, Request, HTTPException, status, Header
from motor.motor_asyncio import AsyncIOMotorDatabase
from fastapi import Depends
import hmac
import hashlib
from datetime import datetime
import uuid

from app.core.config import settings
from app.core.database import get_db
from app.models.sos import CommunicationAttemptInDB
from app.schemas.communication import MeshRelayRequest, MeshRelayResponse

router = APIRouter()

def verify_mesh_gateway(authorization: str = Header(...)):
    expected_token = f"Bearer {settings.MESH_GATEWAY_SHARED_SECRET}"
    if not hmac.compare_digest(authorization, expected_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Gateway Token")
    return True

@router.post("/relay", response_model=MeshRelayResponse)
async def mesh_relay(
    relay_request: MeshRelayRequest,
    idempotency_key: str = Header(...),
    is_authorized: bool = Depends(verify_mesh_gateway),
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    # Idempotency Check using the event_id and gateway (in a real system, use Redis or Idempotency collection)
    existing = await db.communication_attempts.find_one({
        "sos_event_id": relay_request.event_id, 
        "channel": "mesh",
        "gateway_id": relay_request.gateway_id
    })
    
    if existing:
        return MeshRelayResponse(
            status="already_delivered", 
            event_id=relay_request.event_id, 
            delivered_at=existing["delivered_at"]
        )

    # Persist the mesh delivery attempt
    attempt = CommunicationAttemptInDB(
        _id=str(uuid.uuid4()),
        sos_event_id=relay_request.event_id,
        channel="mesh",
        attempt_no=1,
        status="delivered",
        started_at=relay_request.relay_started_at,
        delivered_at=relay_request.relay_received_at,
        latency_ms=(relay_request.relay_received_at - relay_request.relay_started_at).total_seconds() * 1000,
        gateway_id=relay_request.gateway_id
    )
    
    await db.communication_attempts.insert_one(attempt.model_dump(by_alias=True))
    
    # Optionally update SOSEvent status here
    await db.sos_events.update_one(
        {"event_id_public": relay_request.event_id},
        {"$set": {"status": "delivered", "updated_at": datetime.utcnow()}}
    )

    return MeshRelayResponse(
        status="success", 
        event_id=relay_request.event_id, 
        delivered_at=relay_request.relay_received_at
    )
