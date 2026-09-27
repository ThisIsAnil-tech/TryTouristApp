from experiments.common.base import start_run, finish_run
async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,15,'Overall system',model_version,dataset_version)
    latest=[]
    for n in range(1,15):
        item=await db.experiment_runs.find_one({'experiment_no':n,'status':'completed'}, {'_id':0}, sort=[('completed_at',-1)])
        if item: latest.append(item)
    if not latest: return await finish_run(db,run['run_id'],'not_ready',notes='Requires completed runs for prerequisite experiments.')
    metrics={'completed_experiment_count':len(latest),'accuracy_metrics_available':sum(1 for x in latest if any(k in x.get('summary_metrics',{}) for k in ('accuracy','f1'))),'latency_metrics_available':sum(1 for x in latest if any('latency' in k or 'delay' in k or 'response' in k for k in x.get('summary_metrics',{}))),'reliability_metrics_available':sum(1 for x in latest if any('success' in k or 'reliability' in k for k in x.get('summary_metrics',{})))}
    return await finish_run(db,run['run_id'],'completed',metrics)
