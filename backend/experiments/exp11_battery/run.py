from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.statistics import mean, percentile
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,11,'Battery analysis',model_version,dataset_version)
    records=await records_for(db,11,dataset_version)
    rows=[r.get('payload',{}) for r in records]
    metrics={}
    for field in ['duration_hours', 'battery_start_pct', 'battery_end_pct']:
        values=[float(x[field]) for x in rows if x.get(field) is not None and isinstance(x.get(field),(int,float))]
        if values:
            metrics[f'mean_{field}']=round(mean(values),6)
            metrics[f'p95_{field}']=round(percentile(values,95),6)
    drain_rates=[(float(row['battery_start_pct'])-float(row['battery_end_pct']))/float(row['duration_hours']) for row in rows if isinstance(row.get('battery_start_pct'),(int,float)) and isinstance(row.get('battery_end_pct'),(int,float)) and isinstance(row.get('duration_hours'),(int,float)) and row['duration_hours']>0]
    if drain_rates:
        metrics['mean_battery_drain_pct_per_hour']=round(mean(drain_rates),6)
        metrics['p95_battery_drain_pct_per_hour']=round(percentile(drain_rates,95),6)
    if not metrics: return await finish_run(db,run['run_id'],'not_ready',notes='Required performance/field-test telemetry is missing.')
    return await finish_run(db,run['run_id'],'completed',metrics)
