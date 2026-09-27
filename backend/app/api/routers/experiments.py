from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_db, get_current_user, require_admin
from app.schemas.experiments import ExperimentRecordCreate
from app.services.experiment_service import ExperimentService
from experiments.runner import list_experiments
router = APIRouter(prefix='/experiments', tags=['Experiments'])

@router.get('/catalog')
async def catalog(_: dict = Depends(get_current_user)):
    return list_experiments()

@router.post('/records')
async def record(payload: ExperimentRecordCreate, user=Depends(get_current_user), db=Depends(get_db)):
    return await ExperimentService(db).record(user, payload.model_dump())

@router.post('/admin/{experiment_no}/run')
async def run(experiment_no: int, model_version: str | None = None, dataset_version: str | None = None, _: dict = Depends(require_admin), db=Depends(get_db)):
    if experiment_no < 1 or experiment_no > 15: raise HTTPException(422, 'Experiment number must be 1-15')
    return await ExperimentService(db).run(experiment_no, model_version, dataset_version)

@router.get('/admin/runs')
async def runs(_: dict = Depends(require_admin), db=Depends(get_db)):
    return [x async for x in db.experiment_runs.find({}, {'_id':0}).sort('started_at', -1).limit(200)]

@router.get('/admin/catalog')
async def admin_catalog(_: dict = Depends(require_admin), db=Depends(get_db)):
    catalog = []
    for experiment in list_experiments():
        experiment_no = experiment['experiment_no']
        latest_run = await db.experiment_runs.find_one(
            {'experiment_no': experiment_no}, {'_id': 0}, sort=[('started_at', -1)]
        )
        catalog.append({
            **experiment,
            'latest_run': latest_run,
            'record_count': await db.experiment_records.count_documents({'experiment_no': experiment_no}),
        })
    return catalog

@router.get('/admin/dashboard/{experiment_no}')
async def dashboard(experiment_no: int, _: dict = Depends(require_admin), db=Depends(get_db)):
    run = await db.experiment_runs.find_one({'experiment_no': experiment_no}, {'_id':0}, sort=[('started_at', -1)])
    records = await db.experiment_records.count_documents({'experiment_no': experiment_no})
    return {'latest_run': run, 'record_count': records}
