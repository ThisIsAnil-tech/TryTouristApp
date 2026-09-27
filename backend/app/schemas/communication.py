from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class MeshRelayRequest(BaseModel):
    event_id: str
    gateway_id: str
    route: List[str]
    hop_count: int
    relay_started_at: datetime
    relay_received_at: datetime
    payload_hash: str
    payload: dict

class MeshRelayResponse(BaseModel):
    status: str
    event_id: str
    delivered_at: datetime
