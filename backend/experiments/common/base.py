from app.utils.ids import new_id
from app.utils.time import utcnow

async def start_run(db, experiment_no, name, model_version=None, dataset_version=None):
    run_id = new_id(f'exp{experiment_no:02d}')
    doc = {'run_id': run_id, 'experiment_no': experiment_no, 'name': name, 'status': 'running', 'model_version': model_version, 'dataset_version': dataset_version, 'summary_metrics': {}, 'baseline_metrics': {}, 'artifacts': [], 'started_at': utcnow(), 'completed_at': None}
    await db.experiment_runs.insert_one(doc)
    return doc

async def finish_run(db, run_id, status, summary_metrics=None, baseline_metrics=None, notes=None):
    update = {'status': status, 'summary_metrics': summary_metrics or {}, 'baseline_metrics': baseline_metrics or {}, 'completed_at': utcnow()}
    if notes is not None: update['notes'] = notes
    await db.experiment_runs.update_one({'run_id': run_id}, {'$set': update})
    return await db.experiment_runs.find_one({'run_id': run_id}, {'_id':0})
