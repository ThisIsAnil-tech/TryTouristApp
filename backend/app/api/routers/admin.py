from fastapi import APIRouter, Depends
from app.api.deps import require_admin, get_db
from app.services.system_service import system_health
router = APIRouter(prefix='/admin', tags=['Admin'])

@router.get('/dashboard')
async def dashboard(_: dict = Depends(require_admin), db=Depends(get_db)):
    counts = {
        'users': await db.users.count_documents({}),
        'active_users': await db.users.count_documents({'is_active': True}),
        'devices': await db.devices.count_documents({}),
        'active_devices': await db.devices.count_documents({'is_active': True}),
        'sos_total': await db.sos_events.count_documents({}),
        'sos_active': await db.sos_events.count_documents({'status': {'$in': ['processing','delivered','partial']}}),
        'mesh_messages': await db.mesh_messages.count_documents({}),
        'ledger_blocks': await db.ledger_blocks.count_documents({}),
        'identities': await db.identity_vault.count_documents({}),
        'experiment_records': await db.experiment_records.count_documents({}),
    }
    communication = {}
    for channel in ['internet','sms','mesh']:
        communication[channel] = await db.communication_attempts.count_documents({'channel': channel, 'status': 'delivered'})
    experiment_summary = []
    for n in range(1,16):
        run = await db.experiment_runs.find_one({'experiment_no': n}, {'_id':0}, sort=[('started_at', -1)])
        experiment_summary.append({'experiment_no': n, 'latest_status': run.get('status') if run else 'not_run', 'metrics': run.get('summary_metrics', {}) if run else {}})
    recent_sos = [x async for x in db.sos_events.find({}, {'_id':0}).sort('created_at', -1).limit(10)]
    return {'counts': counts, 'communication': communication, 'experiment_summary': experiment_summary, 'recent_sos': recent_sos, 'system': await system_health()}

@router.get('/users')
async def users(_: dict = Depends(require_admin), db=Depends(get_db)):
    return [x async for x in db.users.find({}, {'_id':0, 'password_hash':0}).sort('created_at', -1).limit(500)]

@router.get('/audit')
async def audit(_: dict = Depends(require_admin), db=Depends(get_db)):
    return [x async for x in db.audit_logs.find({}, {'_id':0}).sort('created_at', -1).limit(500)]
