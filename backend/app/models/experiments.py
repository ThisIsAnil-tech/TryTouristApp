from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field

class MongoBaseModel(BaseModel):
    id: str = Field(alias="_id")

class ExperimentRunInDB(MongoBaseModel):
    experiment_no: int
    experiment_name: str
    run_label: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: str # running, completed, failed
    dataset_version: str
    model_version: str
    config: dict
    summary_metrics: dict = {}
    baseline_metrics: dict = {}
    artifact_refs: list = []
    notes: Optional[str] = None

class ExperimentRecordInDB(MongoBaseModel):
    experiment_run_id: str
    sample_id: str
    input_metadata: dict = {}
    ground_truth: Any
    prediction: Any
    score: float
    latency_ms: float
    cpu_pct: Optional[float] = None
    ram_mb: Optional[float] = None
    battery_pct: Optional[float] = None
    channel: str
    timestamp: datetime
    extra_metrics: dict = {}
