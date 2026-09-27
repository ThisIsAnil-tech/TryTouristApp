from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.statistics import mean, percentile
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,7,'Mesh communication',model_version,dataset_version)
    records=await records_for(db,7,dataset_version)
    rows=[r.get('payload',{}) for r in records]
    delivered=[x for x in rows if x.get('success') is not None]
    if not delivered: return await finish_run(db,run['run_id'],'not_ready',notes='Requires payload.success and payload.delay_ms.')
    success=sum(1 for x in delivered if x.get('success') is True)/len(delivered)
    delays=[float(x['delay_ms']) for x in delivered if x.get('delay_ms') is not None]
    metrics={'delivery_success_rate':round(success,6),'sample_count':len(delivered),'mean_delay_ms':round(mean(delays),3),'p95_delay_ms':round(percentile(delays,95),3)}
    baseline=[x for x in rows if x.get('baseline_success') is not None]
    bdelays=[float(x['baseline_delay_ms']) for x in baseline if x.get('baseline_delay_ms') is not None]
    base={'delivery_success_rate':round(sum(1 for x in baseline if x.get('baseline_success') is True)/len(baseline),6),'mean_delay_ms':round(mean(bdelays),3),'p95_delay_ms':round(percentile(bdelays,95),3)} if baseline else {}
    return await finish_run(db,run['run_id'],'completed',metrics,base)
