from pydantic import BaseModel, Field
from datetime import datetime

class LocationIngest(BaseModel):
    device_id_hash: str = Field(min_length=32, max_length=128)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, ge=0)
    speed_mps: float | None = Field(default=None, ge=0)
    heading_deg: float | None = Field(default=None, ge=0, le=360)
    recorded_at: datetime
    planned_lat: float | None = Field(default=None, ge=-90, le=90)
    planned_lon: float | None = Field(default=None, ge=-180, le=180)

class LocationResponse(LocationIngest):
    id: str
    received_at: datetime
    anomaly: dict | None = None
