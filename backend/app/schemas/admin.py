from pydantic import BaseModel
from typing import Any

class DashboardResponse(BaseModel):
    counts: dict[str, int]
    communication: dict[str, int]
    experiment_summary: list[dict[str, Any]]
    recent_sos: list[dict[str, Any]]
    system: dict[str, Any]
