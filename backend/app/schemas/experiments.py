from pydantic import BaseModel
from typing import Optional, Any, Dict
from datetime import datetime

class ExperimentRunCreate(BaseModel):
    experiment_no: int
    run_label: str
    dataset_version: str
    model_version: str
    config: Dict[str, Any] = {}
    notes: Optional[str] = None

class ExperimentRecordCreate(BaseModel):
    sample_id: str
    input_metadata: Dict[str, Any] = {}
    ground_truth: Any
    prediction: Any
    score: float
    latency_ms: float
    cpu_pct: Optional[float] = None
    ram_mb: Optional[float] = None
    battery_pct: Optional[float] = None
    channel: str
    extra_metrics: Dict[str, Any] = {}

class ExperimentRunResponse(BaseModel):
    id: str
    experiment_no: int
    experiment_name: str
    run_label: str
    started_at: datetime
    status: str
    summary_metrics: Dict[str, Any]
    
    class Config:
        populate_by_name = True
