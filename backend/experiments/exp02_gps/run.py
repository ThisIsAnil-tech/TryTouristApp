from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.metrics import classification
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,2,'GPS anomaly detection',model_version,dataset_version)
    records=await records_for(db,2,dataset_version)
    pairs=[(r.get('payload',{}).get('actual_anomaly'),r.get('payload',{}).get('predicted_anomaly')) for r in records]
    pairs=[p for p in pairs if p[0] is not None and p[1] is not None]
    if not pairs: return await finish_run(db,run['run_id'],'not_ready',notes='Requires actual_anomaly and predicted_anomaly records.')
    m=classification([p[0] for p in pairs],[p[1] for p in pairs])
    false_alarm=sum(1 for a,p in pairs if a is False and p is True)/max(1,sum(1 for a,p in pairs if a is False))
    m['false_alarm_rate']=round(false_alarm,6)
    basepairs=[(r.get('payload',{}).get('actual_anomaly'),r.get('payload',{}).get('fixed_threshold_anomaly')) for r in records]
    basepairs=[p for p in basepairs if p[0] is not None and p[1] is not None]
    base=classification([p[0] for p in basepairs],[p[1] for p in basepairs]) if basepairs else {}
    return await finish_run(db,run['run_id'],'completed',m,base)
