from importlib import import_module

NAMES={1:'exp01_audio',2:'exp02_gps',3:'exp03_risk',4:'exp04_decision',5:'exp05_internet',6:'exp06_sms',7:'exp07_mesh',8:'exp08_auth',9:'exp09_mobile',10:'exp10_edge_ai',11:'exp11_battery',12:'exp12_e2e',13:'exp13_field',14:'exp14_scalability',15:'exp15_overall'}
TITLES={1:'Distress sound detection',2:'GPS anomaly detection',3:'Environmental risk score',4:'Emergency decision engine',5:'Internet alerts',6:'SMS alert',7:'Mesh communication',8:'Secure authentication',9:'Mobile app performance',10:'Edge AI',11:'Battery analysis',12:'End-to-end emergency response',13:'Field test',14:'Scalability',15:'Overall system'}

def list_experiments(): return [{'experiment_no':n,'name':TITLES[n],'module':NAMES[n]} for n in range(1,16)]

async def run_experiment(db, experiment_no, model_version=None, dataset_version=None):
    module=import_module(f'experiments.{NAMES[experiment_no]}.run')
    return await module.run(db, model_version=model_version, dataset_version=dataset_version)
