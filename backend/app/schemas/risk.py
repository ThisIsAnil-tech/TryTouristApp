from pydantic import BaseModel, Field

class RiskCalculateRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    place_name: str | None = Field(default=None, max_length=100)
    refresh_external: bool = False

class RiskResponse(BaseModel):
    geocell: str
    score: float
    level: str
    components: dict
    adaptive_audio_threshold: float
