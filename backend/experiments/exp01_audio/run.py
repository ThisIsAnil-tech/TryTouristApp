from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.metrics import classification
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,1,'Distress sound detection',model_version,dataset_version)
    records=await records_for(db,1,dataset_version)
    pairs=[(r.get('payload',{}).get('y_true'),r.get('payload',{}).get('y_pred')) for r in records]
    pairs=[p for p in pairs if p[0] is not None and p[1] is not None]
    if not pairs: return await finish_run(db,run['run_id'],'not_ready',notes='Requires records with payload.y_true and payload.y_pred.')
    metrics=classification([p[0] for p in pairs],[p[1] for p in pairs])
    baseline=[(r.get('payload',{}).get('y_true'),r.get('payload',{}).get('baseline_y_pred')) for r in records]
    baseline=[p for p in baseline if p[0] is not None and p[1] is not None]
    base=classification([p[0] for p in baseline],[p[1] for p in baseline]) if baseline else {}
    return await finish_run(db,run['run_id'],'completed',metrics,base)
