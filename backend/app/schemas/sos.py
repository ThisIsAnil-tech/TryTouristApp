from pydantic import BaseModel, Field
from datetime import datetime

class SOSCreate(BaseModel):
    device_id_hash: str = Field(min_length=32, max_length=128)
    trigger_source: str = Field(pattern='^(manual|audio|gps|combined)$')
    distress_confidence: float | None = Field(default=None, ge=0, le=1)
    gps_anomaly: bool = False
    gps_anomaly_reason: str | None = Field(default=None, max_length=200)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    message: str | None = Field(default=None, max_length=1000)

class SOSResponse(BaseModel):
    event_id_public: str
    status: str
    risk_score: float
    adaptive_threshold: float
    created_at: datetime
