from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.metrics import mae, rmse, classification
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,3,'Environmental risk score',model_version,dataset_version)
    records=await records_for(db,3,dataset_version)
    pairs=[(r.get('payload',{}).get('actual_risk'),r.get('payload',{}).get('predicted_risk')) for r in records]
    cls=[(r.get('payload',{}).get('actual_level'),r.get('payload',{}).get('predicted_level')) for r in records]
    pairs=[p for p in pairs if p[0] is not None and p[1] is not None]
    if not pairs: return await finish_run(db,run['run_id'],'not_ready',notes='Requires actual_risk and predicted_risk records.')
    m={'mae':round(mae([x[0] for x in pairs],[x[1] for x in pairs]),6),'rmse':round(rmse([x[0] for x in pairs],[x[1] for x in pairs]),6)}
    cls=[p for p in cls if p[0] is not None and p[1] is not None]
    if cls: m.update({f'level_{k}':v for k,v in classification([p[0] for p in cls],[p[1] for p in cls]).items()})
    baseline=[(r.get('payload',{}).get('actual_risk'),r.get('payload',{}).get('static_rule_risk')) for r in records]
    baseline=[p for p in baseline if p[0] is not None and p[1] is not None]
    base={'mae':round(mae([x[0] for x in baseline],[x[1] for x in baseline]),6),'rmse':round(rmse([x[0] for x in baseline],[x[1] for x in baseline]),6)} if baseline else {}
    return await finish_run(db,run['run_id'],'completed',m,base)
