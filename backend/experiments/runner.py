from importlib import import_module

NAMES={1:'exp01_audio',2:'exp02_gps',3:'exp03_risk',4:'exp04_decision',5:'exp05_internet',6:'exp06_sms',7:'exp07_mesh',8:'exp08_auth',9:'exp09_mobile',10:'exp10_edge_ai',11:'exp11_battery',12:'exp12_e2e',13:'exp13_field',14:'exp14_scalability',15:'exp15_overall'}
TITLES={1:'Distress sound detection',2:'GPS anomaly detection',3:'Environmental risk score',4:'Emergency decision engine',5:'Internet alerts',6:'SMS alert',7:'Mesh communication',8:'Secure authentication',9:'Mobile app performance',10:'Edge AI',11:'Battery analysis',12:'End-to-end emergency response',13:'Field test',14:'Scalability',15:'Overall system'}
MEASURES={1:'Accuracy, precision, recall, F1',2:'Detection accuracy, false alarm rate',3:'MAE, RMSE, accuracy',4:'Precision, recall',5:'Delivery success, delay',6:'Success rate, delay',7:'Delivery rate, latency',8:'Response time, throughput',9:'FPS, memory, battery',10:'Inference time, CPU, RAM',11:'Battery drain per hour',12:'Total response time',13:'Success rate, user satisfaction',14:'Latency, throughput',15:'Accuracy, latency, reliability'}
COMPARISONS={1:'CNN, YAMNet',2:'Fixed threshold',3:'Static rule system',4:'Rule engine',5:'SMS',6:'Internet',7:'SMS only',8:'Traditional database authentication',9:'Existing app',10:'Cloud inference',11:'Existing solution',12:'Existing workflow',13:'Existing system/app',14:'Existing system',15:'Existing tourist safety system'}
FIGURES={1:'Confusion matrix',2:'GPS accuracy graph',3:'Risk comparison',4:'Decision matrix',5:'Network table',6:'Communication graph',7:'Mesh comparison',8:'Authentication performance graph',9:'Resource usage',10:'Edge performance',11:'Battery chart',12:'Timeline graph',13:'Survey table',14:'Scalability graph',15:'Final comparison'}

def list_experiments():
    return [{'experiment_no':n,'name':TITLES[n],'module':NAMES[n],'measures':MEASURES[n],'compare_with':COMPARISONS[n],'figure':FIGURES[n]} for n in range(1,16)]

async def run_experiment(db, experiment_no, model_version=None, dataset_version=None):
    module=import_module(f'experiments.{NAMES[experiment_no]}.run')
    return await module.run(db, model_version=model_version, dataset_version=dataset_version)
