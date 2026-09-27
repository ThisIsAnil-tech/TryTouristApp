from app.utils.ids import new_id
from app.utils.time import utcnow
from experiments.runner import run_experiment

class ExperimentService:
    def __init__(self, db): self.db = db
    async def record(self, user, payload):
        doc = {**payload, 'record_id': new_id('rec'), 'created_by': user['public_id'], 'created_at': utcnow()}
        await self.db.experiment_records.insert_one(doc)
        return {k:v for k,v in doc.items() if k != '_id'}
    async def run(self, experiment_no: int, model_version: str | None = None, dataset_version: str | None = None):
        return await run_experiment(self.db, experiment_no, model_version=model_version, dataset_version=dataset_version)
