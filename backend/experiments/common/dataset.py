async def records_for(db, experiment_no, dataset_version=None):
    query={'experiment_no': experiment_no}
    if dataset_version: query['dataset_version']=dataset_version
    return [x async for x in db.experiment_records.find(query, {'_id':0})]
