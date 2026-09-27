from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.statistics import mean, percentile
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,9,'Mobile app performance',model_version,dataset_version)
    records=await records_for(db,9,dataset_version)
    rows=[r.get('payload',{}) for r in records]
    metrics={}
    for field in ['fps', 'memory_mb', 'battery_drain_pct']:
        values=[float(x[field]) for x in rows if x.get(field) is not None and isinstance(x.get(field),(int,float))]
        if values:
            metrics[f'mean_{field}']=round(mean(values),6)
            metrics[f'p95_{field}']=round(percentile(values,95),6)
    if not metrics: return await finish_run(db,run['run_id'],'not_ready',notes='Required performance/field-test telemetry is missing.')
    return await finish_run(db,run['run_id'],'completed',metrics)
