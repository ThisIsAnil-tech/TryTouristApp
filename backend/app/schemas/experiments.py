from pydantic import BaseModel, Field
from datetime import datetime
from typing import Any

class ExperimentRecordCreate(BaseModel):
    experiment_no: int = Field(ge=1, le=15)
    device_id_hash: str | None = None
    dataset_version: str | None = None
    model_version: str | None = None
    payload: dict[str, Any]

class ExperimentRunResponse(BaseModel):
    run_id: str
    experiment_no: int
    status: str
    summary_metrics: dict[str, Any] = {}
    baseline_metrics: dict[str, Any] = {}
    started_at: datetime
    completed_at: datetime | None = None
