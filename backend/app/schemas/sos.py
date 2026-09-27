from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class LocationIngest(BaseModel):
    device_id_hash: str
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    accuracy_m: float
    speed_mps: Optional[float] = None
    heading_deg: Optional[float] = None
    timestamp: datetime
    
class SOSEventCreate(BaseModel):
    device_id_hash: str
    trigger_source: str
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    distress_label: Optional[str] = None
    distress_confidence: Optional[float] = None
    gps_anomaly_type: Optional[str] = None
    experiment_run_id: Optional[str] = None

class SOSEventResponse(BaseModel):
    event_id_public: str
    user_id: str
    trigger_source: str
    severity: str
    status: str
    created_at: datetime
    
    class Config:
        populate_by_name = True
