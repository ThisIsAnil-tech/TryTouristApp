from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from typing import Any

class MessageResponse(BaseModel):
    message: str

class Coordinates(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, ge=0)

class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    skip: int
    limit: int
