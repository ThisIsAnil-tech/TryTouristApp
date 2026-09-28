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
    # Generated on the phone so the same emergency retried over internet, SMS or mesh is recorded once.
    client_event_id: str | None = Field(default=None, pattern='^[A-Za-z0-9-]{8,64}$')
    delivered_via: str = Field(default='internet', pattern='^(internet|sms|mesh)$')
    mesh_hops: int | None = Field(default=None, ge=0, le=32)
    detected_label: str | None = Field(default=None, max_length=40)
    local_risk_score: float | None = Field(default=None, ge=0, le=100)

class SOSResponse(BaseModel):
    event_id_public: str
    status: str
    risk_score: float
    adaptive_threshold: float
    created_at: datetime
