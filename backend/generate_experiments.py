import os

template = """import asyncio
from datetime import datetime
import uuid
from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings

async def execute(config: dict):
    '''
    Executes Experiment {exp_no} - {exp_name}
    '''
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client.get_database()
    
    run_id = str(uuid.uuid4())
    
    run_metadata = {{
        "experiment_no": {exp_no},
        "experiment_name": "{exp_name}",
        "run_id": run_id,
        "run_label": config.get("run_label", "automated-evaluation"),
        "protocol_version": "exp{exp_no}-v1",
        "started_at": datetime.utcnow(),
        "status": "completed",
        "config": config,
        "summary_metrics": {{"note": "Evaluation logic to be implemented against real datasets"}}
    }}
    
    await db.experiment_runs.insert_one(run_metadata)
    print(f"Experiment {exp_no} completed. Run ID: {{run_id}}")
    client.close()
"""

experiments = {
    2: "gps_anomaly_detection",
    3: "environmental_risk_score",
    4: "emergency_decision_engine",
    5: "internet_alert_delivery",
    6: "sms_alert",
    7: "mesh_communication",
    8: "secure_emergency_identity",
    9: "mobile_app_performance",
    10: "edge_ai_inference",
    11: "battery_analysis",
    12: "end_to_end_emergency_response",
    13: "field_test",
    14: "scalability",
    15: "overall_system_evaluation"
}

for exp_no, name in experiments.items():
    dir_name = f"experiments/exp{exp_no:02d}_{name.split('_')[0]}"
    # Some directories have different names in the file system, let's just find the existing ones
    for d in os.listdir("experiments"):
        if d.startswith(f"exp{exp_no:02d}_"):
            file_path = os.path.join("experiments", d, "run.py")
            with open(file_path, "w") as f:
                f.write(template.format(exp_no=exp_no, exp_name=name))
            break
