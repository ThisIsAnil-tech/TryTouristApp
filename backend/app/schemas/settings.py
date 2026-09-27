from pydantic import BaseModel, Field

class SafeSystemSettings(BaseModel):
    monitoring_enabled: bool = True
    default_audio_threshold: float = Field(default=0.65, ge=0, le=1)
    location_interval_seconds: int = Field(default=15, ge=5, le=3600)
    sos_retry_limit: int = Field(default=3, ge=1, le=10)
