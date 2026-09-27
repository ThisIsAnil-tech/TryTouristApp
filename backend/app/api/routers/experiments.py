from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from datetime import datetime
import uuid

from app.core.database import get_db
from app.models.user import UserInDB
from app.models.experiments import ExperimentRunInDB, ExperimentRecordInDB
from app.schemas.experiments import ExperimentRunCreate, ExperimentRecordCreate, ExperimentRunResponse
from app.api.deps import get_current_admin, get_current_active_user

router = APIRouter()

EXPERIMENT_NAMES = {
    1: "Distress sound detection",
    2: "GPS anomaly detection",
    3: "Environmental risk score",
    4: "Emergency decision engine",
    5: "Internet alerts",
    6: "SMS alert",
    7: "Mesh communication",
    8: "Secure emergency identity",
    9: "Mobile app performance",
    10: "Edge AI",
    11: "Battery",
    12: "Emergency response",
    13: "Field test",
    14: "Scalability",
    15: "Overall system"
}

@router.post("/runs", response_model=ExperimentRunResponse, status_code=status.HTTP_201_CREATED)
async def create_experiment_run(
    run_in: ExperimentRunCreate,
    current_admin: UserInDB = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    if run_in.experiment_no not in EXPERIMENT_NAMES:
        raise HTTPException(status_code=400, detail="Invalid experiment number")
        
    run_id = str(uuid.uuid4())
    run = ExperimentRunInDB(
        _id=run_id,
        experiment_no=run_in.experiment_no,
        experiment_name=EXPERIMENT_NAMES[run_in.experiment_no],
        run_label=run_in.run_label,
        started_at=datetime.utcnow(),
        status="running",
        dataset_version=run_in.dataset_version,
        model_version=run_in.model_version,
        config=run_in.config,
        notes=run_in.notes
    )
    
    await db.experiment_runs.insert_one(run.model_dump(by_alias=True))
    return ExperimentRunResponse(**run.model_dump(by_alias=True))

@router.post("/runs/{run_id}/records", status_code=status.HTTP_201_CREATED)
async def create_experiment_record(
    run_id: str,
    record_in: ExperimentRecordCreate,
    current_user: UserInDB = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    # Verify run exists
    run = await db.experiment_runs.find_one({"_id": run_id})
    if not run:
        raise HTTPException(status_code=404, detail="Experiment run not found")
        
    record_id = str(uuid.uuid4())
    record = ExperimentRecordInDB(
        _id=record_id,
        experiment_run_id=run_id,
        sample_id=record_in.sample_id,
        input_metadata=record_in.input_metadata,
        ground_truth=record_in.ground_truth,
        prediction=record_in.prediction,
        score=record_in.score,
        latency_ms=record_in.latency_ms,
        cpu_pct=record_in.cpu_pct,
        ram_mb=record_in.ram_mb,
        battery_pct=record_in.battery_pct,
        channel=record_in.channel,
        timestamp=datetime.utcnow(),
        extra_metrics=record_in.extra_metrics
    )
    
    await db.experiment_records.insert_one(record.model_dump(by_alias=True))
    return {"status": "accepted", "record_id": record_id}

@router.get("/admin/dashboard/{experiment_no}")
async def get_experiment_dashboard(
    experiment_no: int,
    db = Depends(get_db),
    current_user: UserInDB = Depends(get_current_active_user)
):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
        
    latest_run = await db.experiment_runs.find_one(
        {"experiment_no": experiment_no, "status": "completed"},
        sort=[("ended_at", -1)]
    )
    
    if not latest_run:
        return {"experiment_no": experiment_no, "notes": ["No completed runs found."]}
        
    return {
        "experiment_no": experiment_no,
        "experiment_name": latest_run.get("experiment_name"),
        "latest_run": {
            "run_id": latest_run.get("run_id"),
            "status": latest_run.get("status"),
            "dataset_version": latest_run.get("dataset_version"),
            "model_versions": latest_run.get("model_versions"),
            "metrics": latest_run.get("summary_metrics", {})
        }
    }

@router.get("/runs/{run_id}", response_model=ExperimentRunResponse)
async def get_experiment_run(
    run_id: str,
    current_admin: UserInDB = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    run = await db.experiment_runs.find_one({"_id": run_id})
    if not run:
        raise HTTPException(status_code=404, detail="Experiment run not found")
    return ExperimentRunResponse(**run)
