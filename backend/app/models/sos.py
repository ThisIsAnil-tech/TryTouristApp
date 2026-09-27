from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

class MongoBaseModel(BaseModel):
    id: str = Field(alias="_id")

class LocationEventInDB(MongoBaseModel):
    user_id: str
    device_id_hash: str
    location: dict # GeoJSON format: {"type": "Point", "coordinates": [lon, lat]}
    accuracy_m: float
    speed_mps: Optional[float] = None
    heading_deg: Optional[float] = None
    timestamp: datetime
    anomaly_score: Optional[float] = None
    anomaly_type: Optional[str] = None
    route_id: Optional[str] = None

class SOSEventInDB(MongoBaseModel):
    event_id_public: str
    user_id: str
    device_id_hash: str
    trigger_source: str # manual, audio, gps, combined, experiment
    severity: str
    status: str # created, acknowledged, communication_in_progress, delivered, failed, cancelled, resolved
    location: dict # GeoJSON
    risk_score: Optional[float] = None
    distress_label: Optional[str] = None
    distress_confidence: Optional[float] = None
    gps_anomaly_type: Optional[str] = None
    created_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    false_alarm: Optional[bool] = None
    experiment_run_id: Optional[str] = None

class CommunicationAttemptInDB(MongoBaseModel):
    sos_event_id: str
    channel: str # internet, sms, mesh
    attempt_no: int
    status: str # queued, sent, delivered, failed, expired
    started_at: datetime
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    latency_ms: Optional[float] = None
    provider_message_id: Optional[str] = None
    error_code: Optional[str] = None
    gateway_id: Optional[str] = None
    retry_count: int = 0
