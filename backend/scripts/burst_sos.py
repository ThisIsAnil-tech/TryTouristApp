"""Mass-incident burst test (reviewer item B2): N different tourists send SOS at the same instant.

Runs the real FastAPI app in-process against a DISPOSABLE MongoDB (it is dropped afterwards) and the
compose Redis (db 14, flushed), so it never touches the production database:

    docker exec -e BURST_MONGODB_URI=mongodb://eg-test-mongo:27017 trytouristapp-backend-1 \
        python scripts/burst_sos.py --sizes 50 100 --repeats 3

For each size it also sends N SOS from ONE tourist to show the per-tourist rate limit (429 after the
limit). Latency here excludes the network and uses a local MongoDB, so it isolates server-side
queueing; repeat against the deployed API from real phones for absolute numbers.
Output: experiment_results/paper/burst_sos.json
"""
import argparse
import asyncio
import json
import os
import statistics
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from httpx import ASGITransport, AsyncClient  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402
from redis.asyncio import Redis  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import ensure_indexes, state  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.main import app  # noqa: E402

API = settings.api_prefix


async def make_tourist(http):
    uid = f'usr-{uuid.uuid4().hex}'
    await state.db.users.insert_one({'public_id': uid, 'name': 'Burst', 'email': f'{uid}@burst.local', 'role': 'tourist', 'is_active': True})
    h = {'Authorization': f'Bearer {create_access_token(uid, "tourist")}'}
    device = uuid.uuid4().hex + uuid.uuid4().hex
    r = await http.post(f'{API}/devices/register', headers=h, json={'device_id_hash': device, 'platform': 'android', 'model': 'burst', 'app_version': '1'})
    r.raise_for_status()
    return h, device


async def fire(http, senders):
    async def one(h, device):
        t0 = time.perf_counter()
        r = await http.post(f'{API}/sos', headers=h, json={'device_id_hash': device, 'lat': 12.97, 'lon': 77.59,
                                                           'trigger_source': 'manual', 'client_event_id': uuid.uuid4().hex})
        return r.status_code, (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    res = await asyncio.gather(*(one(h, d) for h, d in senders))
    return res, (time.perf_counter() - t0) * 1000


def summary(res, wall_ms):
    lat = sorted(ms for code, ms in res if code == 200)
    codes = {}
    for code, _ in res:
        codes[str(code)] = codes.get(str(code), 0) + 1
    return {'status_codes': codes, 'accepted': codes.get('200', 0), 'wall_ms': round(wall_ms, 1),
            'latency_ms_mean': round(statistics.mean(lat), 1) if lat else None,
            'latency_ms_p50': round(lat[len(lat) // 2], 1) if lat else None,
            'latency_ms_p95': round(lat[min(len(lat) - 1, int(len(lat) * 0.95))], 1) if lat else None,
            'latency_ms_max': round(lat[-1], 1) if lat else None}


async def main(sizes, repeats):
    client = AsyncIOMotorClient(os.environ['BURST_MONGODB_URI'], tz_aware=True)
    name = f'edge_guard_burst_{uuid.uuid4().hex[:8]}'
    state.db = client[name]
    state.redis = Redis.from_url(os.environ.get('BURST_REDIS_URL', 'redis://redis:6379/14'), decode_responses=True)
    settings.alert_webhook_url = ''  # no outbound webhook/SMS during the benchmark

    async def no_external(*_a, **_k):
        return None
    from app.integrations.newsapi import NewsApiClient
    from app.integrations.openweather import OpenWeatherClient
    OpenWeatherClient.current = no_external
    NewsApiClient.search = no_external
    rows = []
    try:
        await ensure_indexes()
        async with AsyncClient(transport=ASGITransport(app=app), base_url='http://burst', timeout=120) as http:
            for mode in ('inline', 'deferred'):
                settings.sos_ledger_mode = mode
                for n in sizes:
                    for rep in range(repeats):
                        await state.redis.flushdb()
                        senders = [await make_tourist(http) for _ in range(n)]
                        res, wall = await fire(http, senders)
                        rows.append({'scenario': 'distinct_tourists', 'ledger_mode': mode, 'n': n, 'repeat': rep, **summary(res, wall)})
                        print(rows[-1], flush=True)
                        await state.redis.flushdb()
                        one = senders[:1] * n
                        res, wall = await fire(http, one)
                        rows.append({'scenario': 'single_tourist_flood', 'ledger_mode': mode, 'n': n, 'repeat': rep, **summary(res, wall)})
                        print(rows[-1], flush=True)
            await asyncio.sleep(1)  # let deferred ledger writes finish before verifying
            admin = f'usr-{uuid.uuid4().hex}'
            await state.db.users.insert_one({'public_id': admin, 'name': 'A', 'email': f'{admin}@burst.local', 'role': 'admin', 'is_active': True})
            verify = (await http.get(f'{API}/ledger/verify', headers={'Authorization': f'Bearer {create_access_token(admin, "admin")}'})).json()
    finally:
        await client.drop_database(name)
        await state.redis.flushdb()
        await state.redis.aclose()
        client.close()
    out = Path(__file__).resolve().parents[1] / 'experiment_results' / 'paper' / 'burst_sos.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        'method': 'N distinct tourists (own device + token) POST /sos simultaneously (asyncio.gather) to the real app '
                  'in-process (single worker), local MongoDB 7, Redis rate limiter; plus N requests from ONE tourist '
                  f'to show the per-tourist limit ({settings.sos_rate_limit}). External weather/news/webhook disabled.',
        'ledger_verify_after_burst': verify, 'rows': rows}, indent=2), encoding='utf-8')
    print('wrote', out, 'ledger', verify)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--sizes', type=int, nargs='+', default=[50, 100])
    ap.add_argument('--repeats', type=int, default=3)
    a = ap.parse_args()
    asyncio.run(main(a.sizes, a.repeats))
