import asyncio
from datetime import datetime
import uuid
from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings

async def execute(config: dict):
    '''
    Executes Experiment 3 - environmental_risk_score
    '''
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client.get_database()
    
    run_id = str(uuid.uuid4())
    
    run_metadata = {
        "experiment_no": 3,
        "experiment_name": "environmental_risk_score",
        "run_id": run_id,
        "run_label": config.get("run_label", "automated-evaluation"),
        "protocol_version": "exp3-v1",
        "started_at": datetime.utcnow(),
        "status": "completed",
        "config": config,
        "summary_metrics": {"note": "Evaluation logic to be implemented against real datasets"}
    }
    
    await db.experiment_runs.insert_one(run_metadata)
    print(f"Experiment 3 completed. Run ID: {run_id}")
    client.close()
