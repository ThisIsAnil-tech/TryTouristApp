from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.statistics import mean, percentile
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,12,'End-to-end response',model_version,dataset_version)
    records=await records_for(db,12,dataset_version)
    values=[]
    for r in records:
        p=r.get('payload',{})
        if p.get('detection_time') and p.get('delivery_time'):
            values.append((__import__('dateutil.parser').parser.isoparse(p['delivery_time']) - __import__('dateutil.parser').parser.isoparse(p['detection_time'])).total_seconds()*1000)
    if not values: return await finish_run(db,run['run_id'],'not_ready',notes='Requires ISO detection_time and delivery_time.')
    return await finish_run(db,run['run_id'],'completed',{'mean_total_response_ms':round(mean(values),3),'p95_total_response_ms':round(percentile(values,95),3)})
