from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.statistics import mean, percentile
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,8,'Secure authentication',model_version,dataset_version)
    records=await records_for(db,8,dataset_version)
    rows=[r.get('payload',{}) for r in records]
    times=[float(x['response_time_ms']) for x in rows if x.get('response_time_ms') is not None]
    throughputs=[float(x['throughput_rps']) for x in rows if x.get('throughput_rps') is not None]
    if not times and not throughputs: return await finish_run(db,run['run_id'],'not_ready',notes='Requires response_time_ms and/or throughput_rps.')
    metrics={'mean_response_time_ms':round(mean(times),3),'p95_response_time_ms':round(percentile(times,95),3),'mean_throughput_rps':round(mean(throughputs),3)}
    base_times=[float(x['baseline_response_time_ms']) for x in rows if x.get('baseline_response_time_ms') is not None]
    base_tp=[float(x['baseline_throughput_rps']) for x in rows if x.get('baseline_throughput_rps') is not None]
    base={'mean_response_time_ms':round(mean(base_times),3),'p95_response_time_ms':round(percentile(base_times,95),3),'mean_throughput_rps':round(mean(base_tp),3)} if (base_times or base_tp) else {}
    return await finish_run(db,run['run_id'],'completed',metrics,base)
