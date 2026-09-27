from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.metrics import classification
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,4,'Emergency decision engine',model_version,dataset_version)
    records=await records_for(db,4,dataset_version)
    pairs=[(r.get('payload',{}).get('actual_trigger'),r.get('payload',{}).get('predicted_trigger')) for r in records]
    pairs=[p for p in pairs if p[0] is not None and p[1] is not None]
    if not pairs: return await finish_run(db,run['run_id'],'not_ready',notes='Requires actual_trigger and predicted_trigger.')
    m=classification([p[0] for p in pairs],[p[1] for p in pairs])
    basepairs=[(r.get('payload',{}).get('actual_trigger'),r.get('payload',{}).get('rule_engine_trigger')) for r in records]
    basepairs=[p for p in basepairs if p[0] is not None and p[1] is not None]
    base=classification([p[0] for p in basepairs],[p[1] for p in basepairs]) if basepairs else {}
    return await finish_run(db,run['run_id'],'completed',m,base)
