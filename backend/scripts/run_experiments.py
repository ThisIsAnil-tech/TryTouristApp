"""Collects measurements, stores them in MongoDB, runs all 15 experiment runners
and writes experiment_results/results.json. Run inside the backend container:

    docker exec trytouristapp-backend-1 python -m scripts.run_experiments collect
    docker exec trytouristapp-backend-1 python -m scripts.run_experiments figures   # after plotting
    # re-run only the analysis on already stored records (e.g. after a dropped Atlas connection):
    docker exec -e EG_DATASET_VERSION=eg-exp-20260928 trytouristapp-backend-1 python -m scripts.run_experiments analyze

Sources:
  * experiment_results/measurements/*.json written by ml/experiment_measurements.py
    (exp 1, 4, 10, 12 detection) and mobile/tool/experiment_simulations.dart (exp 2, 7).
  * Live HTTP measurements against this backend (exp 3, 5, 6, 8, 12 delivery, 14).
  * Experiments 9, 11 and 13 use only telemetry already uploaded by phones / users;
    nothing is generated for them.
"""
import asyncio
import json
import os
import statistics
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from bson import Binary
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.services import packet_service
from experiments.runner import TITLES, run_experiment

BASE = 'http://localhost:8000' + settings.api_prefix
RESULTS = Path('/app/experiment_results')
MEAS = RESULTS / 'measurements'
# UTC date; override with EG_DATASET_VERSION to analyse an earlier collection.
DATASET_VERSION = os.environ.get('EG_DATASET_VERSION') or 'eg-exp-' + datetime.now(timezone.utc).strftime('%Y%m%d')
HARNESS = 'experiment-harness'
EXPERIMENT_EMAIL = 'experiment-harness@edgeguard.app'  # must pass EmailStr validation
ZONE = (-45.0, -140.0)  # open ocean: keeps experiment SOS events out of real zones' incident history
PHONE_ONLY = {9, 11, 13}
LOCATIONS = [('Bengaluru', 12.9716, 77.5946), ('Munnar', 10.0889, 77.0595), ('Manali', 32.2432, 77.1892), ('Goa', 15.2993, 74.1240),
             ('Jaipur', 26.9124, 75.7873), ('Rishikesh', 30.0869, 78.2676), ('Coorg', 12.3375, 75.8069), ('Ooty', 11.4102, 76.6950),
             ('Leh', 34.1526, 77.5771), ('Darjeeling', 27.0410, 88.2663), ('Hampi', 15.3350, 76.4600), ('Varanasi', 25.3176, 82.9739)]
sources: dict[int, dict] = {}


def ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 3)


async def experiment_user(db):
    await db.users.update_one({'email': 'experiments@edgeguard.local'}, {'$set': {'email': EXPERIMENT_EMAIL}})
    user = await db.users.find_one({'email': EXPERIMENT_EMAIL})
    if not user:
        user = {'public_id': f'usr-{uuid.uuid4().hex}', 'name': 'Experiment Harness', 'email': EXPERIMENT_EMAIL,
                'password_hash': hash_password('ExperimentHarness!2026'), 'role': 'tourist', 'is_active': True,
                'created_at': datetime.now(timezone.utc)}
        await db.users.insert_one(dict(user))
    headers = {'Authorization': f'Bearer {create_access_token(user["public_id"], "tourist")}'}
    return user, headers


SOS_INTERVAL = 6.8  # POST /sos is rate limited to 10/minute per client; stay under it


async def cancel(http, headers, event_id):
    if event_id:
        await http.post(f'{BASE}/sos/{event_id}/cancel', headers=headers)


async def exp5_internet(http, headers, device):
    rows = []
    for _ in range(30):
        await asyncio.sleep(SOS_INTERVAL)
        t0 = time.perf_counter()
        r = await http.post(f'{BASE}/sos', headers=headers, json={'device_id_hash': device, 'trigger_source': 'manual', 'lat': ZONE[0], 'lon': ZONE[1],
                                                                 'client_event_id': uuid.uuid4().hex, 'message': 'experiment 5'})
        delay = ms(t0)
        body = r.json() if r.headers.get('content-type', '').startswith('application/json') else {}
        rows.append({'success': r.status_code == 200 and bool(body.get('event_id_public')), 'delay_ms': delay, 'http_status': r.status_code})
        await cancel(http, headers, body.get('event_id_public'))
    sources[5] = {'source': 'measured', 'method': '30 sequential POST /sos (paced under the 10/min SOS rate limit) (internet tier) from the backend host to the running API; '
                  'delay = request round trip incl. MongoDB Atlas writes and ledger block. Events cancelled afterwards.'}
    return rows


async def exp6_sms(http, headers, user, device, mesh_key):
    from twilio.request_validator import RequestValidator
    url = f'{BASE}/webhooks/twilio/inbound'
    rows = []
    for _ in range(40):
        event_id = uuid.uuid4().hex
        body = '|'.join(['EG1', event_id, user['public_id'], device, 'manual', '', '0', f'{ZONE[0]:.6f}', f'{ZONE[1]:.6f}', str(int(time.time())), ''])
        form = {'Body': f'{body}|{packet_service.signature(mesh_key, body)}', 'From': '+10000000000', 'MessageSid': f'SMexp{event_id[:20]}'}
        sig = RequestValidator(settings.twilio_auth_token).compute_signature(url, form) if settings.twilio_auth_token else ''
        t0 = time.perf_counter()
        r = await http.post(url, data=form, headers={'X-Twilio-Signature': sig})
        delay = ms(t0)
        event = await DB.sos_events.find_one({'user_id': user['public_id'], 'client_event_id': event_id})
        rows.append({'success': r.status_code == 200 and event is not None, 'delay_ms': delay, 'http_status': r.status_code})
        if event:
            await cancel(http, headers, event['event_id_public'])
    sources[6] = {'source': 'measured', 'method': '40 signed EG1 packets posted to the Twilio inbound-SMS webhook with valid Twilio signatures; '
                  'success = emergency created in MongoDB. Measures the backend SMS-gateway leg only: carrier delivery was NOT measured '
                  '(needs a SIM and sends real paid SMS).'}
    return rows


async def exp8_auth(http, headers):
    rows = []
    for _ in range(4):  # login is rate limited to 5/minute per client
        t0 = time.perf_counter()
        r = await http.post(f'{BASE}/auth/login', json={'email': EXPERIMENT_EMAIL, 'password': 'ExperimentHarness!2026'})
        if r.status_code == 200:
            rows.append({'response_time_ms': ms(t0), 'operation': 'login (argon2 verify + token issue)'})
    for _ in range(200):
        t0 = time.perf_counter()
        r = await http.get(f'{BASE}/auth/me', headers=headers)
        if r.status_code == 200:
            rows.append({'response_time_ms': ms(t0), 'operation': 'authenticated request (JWT verify + user lookup)'})
    for concurrency in (5, 10, 20):
        done = failed = 0
        stop = time.perf_counter() + 10

        async def worker():
            nonlocal done, failed
            while time.perf_counter() < stop:
                try:
                    ok = (await http.get(f'{BASE}/auth/me', headers=headers)).status_code == 200
                except httpx.HTTPError:
                    ok = False  # dropped connection under load: counted, not hidden
                done += ok
                failed += not ok
        t0 = time.perf_counter()
        await asyncio.gather(*[worker() for _ in range(concurrency)])
        rows.append({'throughput_rps': round(done / (time.perf_counter() - t0), 3), 'concurrency': concurrency, 'failed_requests': failed})
    sources[8] = {'source': 'measured', 'method': '4 logins (rate limit 5/min), 200 sequential authenticated /auth/me calls, and 10 s '
                  'throughput bursts at 5/10/20 concurrent clients against the running API (MongoDB Atlas user lookup per request).'}
    return rows


async def exp14_scalability(http, headers):
    rows = []
    await http.get(f'{BASE}/risk/current', headers=headers, params={'lat': ZONE[0], 'lon': ZONE[1]})  # warm the zone cache
    for concurrency in (1, 5, 10, 25, 50):
        latencies = []
        failed = 0
        stop = time.perf_counter() + 15

        async def worker():
            nonlocal failed
            while time.perf_counter() < stop:
                t0 = time.perf_counter()
                try:
                    r = await http.get(f'{BASE}/risk/current', headers=headers, params={'lat': ZONE[0], 'lon': ZONE[1]})
                    ok = r.status_code == 200
                except httpx.HTTPError:
                    ok = False
                if ok:
                    latencies.append(ms(t0))
                else:
                    failed += 1
        t0 = time.perf_counter()
        await asyncio.gather(*[worker() for _ in range(concurrency)])
        elapsed = time.perf_counter() - t0
        latencies.sort()
        rows.append({'concurrency': concurrency, 'latency_ms': round(statistics.mean(latencies), 3),
                     'p95_latency_ms': latencies[int(0.95 * (len(latencies) - 1))], 'throughput_rps': round(len(latencies) / elapsed, 3),
                     'requests': len(latencies), 'failed_requests': failed, 'error_rate': round(failed / max(1, failed + len(latencies)), 4)})
    sources[14] = {'source': 'measured', 'method': 'GET /risk/current (auth + Risk Score Database read) for 15 s at 1/5/10/25/50 concurrent '
                   'clients against one uvicorn worker in Docker with MongoDB Atlas; one row per concurrency level.'}
    return rows


async def exp12_e2e(http, headers, device):
    detections = json.loads((MEAS / 'exp12_detection.json').read_text())['rows'][:30]
    rows = []
    for d in detections:
        await asyncio.sleep(SOS_INTERVAL)
        start = datetime.now(timezone.utc)
        detection_time = start - timedelta(milliseconds=d['detection_latency_ms'])  # when the scream started
        r = await http.post(f'{BASE}/sos', headers=headers, json={'device_id_hash': device, 'trigger_source': 'audio', 'distress_confidence': d['confidence'],
                                                                 'detected_label': d['label'], 'lat': ZONE[0], 'lon': ZONE[1], 'client_event_id': uuid.uuid4().hex})
        delivered = datetime.now(timezone.utc)
        body = r.json()
        if r.status_code != 200 or not body.get('event_id_public'):
            print('   exp12 not delivered:', r.status_code, body.get('status'), body.get('reason') or body.get('detail'))
        if r.status_code == 200 and body.get('event_id_public'):
            rows.append({'detection_time': detection_time.isoformat(), 'delivery_time': delivered.isoformat(),
                         'detection_latency_ms': d['detection_latency_ms'], 'delivery_ms': round((delivered - start).total_seconds() * 1000, 3),
                         'clip': d['clip']})
        await cancel(http, headers, body.get('event_id_public'))
    sources[12] = {'source': 'measured', 'method': 'Per test scream/glass clip: measured on-device detection latency (audio until 2-of-3 '
                   'confirmation + inference time, ml/experiment_measurements.py) followed by a real POST /sos with the model confidence; '
                   'total = sound onset to server-confirmed emergency. Excludes the 15 s cancel countdown.'}
    return rows


async def exp3_risk():
    from app.services.risk_service import RiskService
    rows = []
    for name, lat, lon in LOCATIONS:
        try:
            snap = await RiskService(DB).calculate(lat, lon, place_name=name, refresh_external=True)
            rows.append({'place': name, 'lat': lat, 'lon': lon, 'predicted_risk': snap['score'], 'predicted_level': snap['level'],
                         'weather_component': snap['components']['weather'], 'news_component': snap['components']['news'],
                         'historical_component': snap['components']['historical'], 'degraded': snap['degraded'],
                         'adaptive_threshold': snap['adaptive_audio_threshold']})
        except Exception as exc:
            rows.append({'place': name, 'error': str(exc)[:200]})
    sources[3] = {'source': 'measured', 'method': 'Live risk scores from OpenWeather + NewsAPI + incident history for 12 tourist destinations. '
                  'No ground-truth risk labels exist, so MAE/RMSE/accuracy cannot be computed honestly; the runner reports not_ready.'}
    return rows


def load_file(no: int, name: str):
    path = MEAS / f'{name}.json'
    if not path.exists():
        print(f'  missing {path}; experiment {no} will have no new records')
        return []
    data = json.loads(path.read_text())
    sources[no] = {'source': data.get('source', 'measured'), 'method': data['method']}
    return data['rows']


async def store(no: int, rows: list[dict]):
    await DB.experiment_records.delete_many({'experiment_no': no, 'dataset_version': DATASET_VERSION, 'created_by': HARNESS})
    docs = [{'record_id': f'rec-{uuid.uuid4().hex}', 'experiment_no': no, 'dataset_version': DATASET_VERSION, 'model_version': MODEL_VERSION,
             'device_id_hash': None, 'payload': r, 'source': sources.get(no, {}).get('source'), 'created_by': HARNESS,
             'created_at': datetime.now(timezone.utc)} for r in rows]
    for i in range(0, len(docs), 1000):
        await DB.experiment_records.insert_many(docs[i:i + 1000])
    print(f'  exp {no:2d}: stored {len(docs)} records')


async def collect():
    user, headers = await experiment_user(DB)
    async with httpx.AsyncClient(timeout=60, limits=httpx.Limits(max_connections=60)) as http:
        r = await http.post(f'{BASE}/devices/register', headers=headers, json={'device_id_hash': 'e' * 64, 'platform': 'android', 'model': 'experiment-harness', 'app_version': '1.0.0'})
        r.raise_for_status()
        device, mesh_key = r.json()['device_id_hash'], r.json()['mesh_key']
        print('collecting file measurements');
        for no, name in [(1, 'exp01'), (2, 'exp02'), (4, 'exp04'), (7, 'exp07'), (10, 'exp10')]:
            await store(no, load_file(no, name))
        print('measuring live API')
        await store(3, await exp3_risk())
        await store(5, await exp5_internet(http, headers, device))
        await store(6, await exp6_sms(http, headers, user, device, mesh_key))
        await store(8, await exp8_auth(http, headers))
        await store(12, await exp12_e2e(http, headers, device))
        await store(14, await exp14_scalability(http, headers))
    await analyze()


async def with_retry(label, fn, tries=5):
    """Atlas over a flaky link drops long reads; retry instead of losing the whole run."""
    for attempt in range(1, tries + 1):
        try:
            return await fn()
        except PyMongoError as exc:
            if attempt == tries:
                raise
            print(f'  {label}: database error ({type(exc).__name__}), retry {attempt}/{tries - 1} in {5 * attempt} s', flush=True)
            await asyncio.sleep(5 * attempt)


async def analyze():
    """Runs the 15 experiment runners on stored records and writes results.json."""
    for no in PHONE_ONLY:
        sources[no] = {'source': 'phone telemetry', 'method': 'Uses only records uploaded by real phones/users (all dataset versions). No data generated.'}
    for no in range(1, 15):  # analyse-only runs: method text from the measurement files written by collect
        path = MEAS / f'exp{no:02d}.json'
        if no not in sources and path.exists():
            data = json.loads(path.read_text())
            sources[no] = {'source': data.get('source', 'measured'), 'method': data.get('method', '')}

    print(f'running experiment runners on dataset {DATASET_VERSION}', flush=True)
    results = []
    for no in list(range(1, 15)) + [15]:
        run = await with_retry(f'exp {no}', lambda: run_experiment(DB, no, model_version=MODEL_VERSION,
                                                                  dataset_version=None if no in PHONE_ONLY or no == 15 else DATASET_VERSION))
        query = {'experiment_no': no} if no in PHONE_ONLY else {'experiment_no': no, 'dataset_version': DATASET_VERSION}
        meta = sources.get(no, {'source': 'aggregate', 'method': 'Aggregates the latest completed runs of experiments 1-14.'})
        await DB.experiment_runs.update_one({'run_id': run['run_id']}, {'$set': {'data_source': meta['source'], 'method': meta['method']}})
        results.append({'experiment_no': no, 'name': TITLES[no], 'run_id': run['run_id'], 'status': run['status'],
                        'summary_metrics': run.get('summary_metrics', {}), 'baseline_metrics': run.get('baseline_metrics', {}),
                        'notes': run.get('notes'), 'data_source': meta['source'], 'method': meta['method'],
                        'record_count': await DB.experiment_records.count_documents(query)})
        print(f'  exp {no:2d} {run["status"]:9s} {run.get("summary_metrics", {})}', flush=True)
    out = {'generated_at': datetime.now(timezone.utc).isoformat(), 'dataset_version': DATASET_VERSION, 'model_version': MODEL_VERSION,
           'mongodb_database': settings.mongodb_db_name, 'experiments': results}
    (RESULTS / 'results.json').write_text(json.dumps(out, indent=2, default=str), encoding='utf-8')
    # Raw live measurements too, so plots can be drawn from the same rows stored in MongoDB.
    for no in (3, 5, 6, 8, 12, 14):
        rows = [r['payload'] async for r in DB.experiment_records.find({'experiment_no': no, 'dataset_version': DATASET_VERSION}, {'payload': 1})]
        if rows:
            (MEAS / f'exp{no:02d}.json').write_text(json.dumps({**sources[no], 'rows': rows}, default=str), encoding='utf-8')
    print('wrote', RESULTS / 'results.json')


async def figures():
    results = json.loads((RESULTS / 'results.json').read_text())
    run_ids = {e['experiment_no']: e['run_id'] for e in results['experiments']}
    count = 0
    for png in sorted((RESULTS / 'figures').glob('exp*.png')):
        no = int(png.name[3:5])
        doc = {'experiment_no': no, 'run_id': run_ids.get(no), 'filename': png.name, 'content_type': 'image/png',
               'data': Binary(png.read_bytes()), 'dataset_version': results['dataset_version'], 'created_at': datetime.now(timezone.utc)}
        await DB.experiment_figures.replace_one({'run_id': doc['run_id'], 'filename': png.name}, doc, upsert=True)
        await DB.experiment_runs.update_one({'run_id': doc['run_id']}, {'$addToSet': {'artifacts': f'experiment_figures/{png.name}'}})
        count += 1
    doc = {'dataset_version': results['dataset_version'], 'results': results, 'created_at': datetime.now(timezone.utc)}
    await DB.experiment_results.replace_one({'dataset_version': results['dataset_version']}, doc, upsert=True)
    print(f'stored {count} figures in experiment_figures and results.json in experiment_results')


if __name__ == '__main__':
    DB = AsyncIOMotorClient(settings.mongodb_uri, tz_aware=True)[settings.mongodb_db_name]
    card = Path('/app/experiment_results/model_card.json')
    info = json.loads(card.read_text()) if card.exists() else {}
    MODEL_VERSION = 'distress-mnv2-' + info.get('trained_at', 'unknown')[:10] + ('-grouped' if 'grouped' in info.get('dataset', {}).get('split', '') else '')
    asyncio.run({'collect': collect, 'analyze': analyze, 'figures': figures}[sys.argv[1] if len(sys.argv) > 1 else 'collect']())
