"""End-to-end API tests for the claimed flows against a real MongoDB.

Requires TEST_MONGODB_URI (a disposable database; it is dropped). Example:
    docker run -d --name eg-test-mongo --network trytouristapp_default mongo:7
    docker exec -e TEST_MONGODB_URI=mongodb://eg-test-mongo:27017 trytouristapp-backend-1 pytest -q tests
"""
import base64
import json
import os
import time
import uuid

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from httpx import ASGITransport, AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient
from redis.asyncio import Redis

from app.core.config import settings
from app.core.database import ensure_indexes, state
from app.core.security import create_access_token
from app.main import app
from app.services import packet_service
from app.services.risk_service import RiskService
from app.services.threshold_controller import adaptive_threshold

pytestmark = [pytest.mark.anyio, pytest.mark.skipif(not os.environ.get('TEST_MONGODB_URI'), reason='TEST_MONGODB_URI not set')]
API = settings.api_prefix


@pytest.fixture
def anyio_backend():
    return 'asyncio'


@pytest.fixture
async def env(monkeypatch):
    client = AsyncIOMotorClient(os.environ['TEST_MONGODB_URI'], tz_aware=True)
    name = f'edge_guard_test_{uuid.uuid4().hex[:8]}'
    state.db = client[name]
    state.redis = Redis.from_url(os.environ.get('TEST_REDIS_URL', 'redis://redis:6379/15'), decode_responses=True)
    await state.redis.flushdb()
    await ensure_indexes()

    async def no_weather(self, lat, lon):
        return None

    async def no_news(self, query):
        return None
    # External providers are not called in tests; risk falls back to historical incidents (degraded).
    monkeypatch.setattr('app.integrations.openweather.OpenWeatherClient.current', no_weather)
    monkeypatch.setattr('app.integrations.newsapi.NewsApiClient.search', no_news)
    monkeypatch.setattr(settings, 'alert_webhook_url', '')

    async def make_user(role):
        uid = f'usr-{uuid.uuid4().hex}'
        await state.db.users.insert_one({'public_id': uid, 'name': role.title(), 'email': f'{uid}@test.local', 'role': role, 'is_active': True})
        return uid, {'Authorization': f'Bearer {create_access_token(uid, role)}'}

    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as http:
        yield http, make_user
    await client.drop_database(name)
    await state.redis.flushdb()
    await state.redis.aclose()
    client.close()
    state.db = state.redis = None


async def register_device(http, headers):
    device = uuid.uuid4().hex + uuid.uuid4().hex
    r = await http.post(f'{API}/devices/register', headers=headers, json={'device_id_hash': device, 'platform': 'android', 'model': 'test', 'app_version': '1'})
    assert r.status_code == 200, r.text
    assert r.json()['mesh_key']
    return device, r.json()['mesh_key']


def packet(user_id, device, mesh_key, trigger='audio', conf='0.910', gps='0', event_id=None, ts=None):
    body = '|'.join(['EG1', event_id or uuid.uuid4().hex, user_id, device, trigger, conf, gps, '12.971600', '77.594600', str(ts or int(time.time())), 'screaming'])
    return f'{body}|{packet_service.signature(mesh_key, body)}'


def test_threshold_controller_moves_opposite_to_risk():
    assert adaptive_threshold(0) == 0.75
    assert adaptive_threshold(100) == 0.35
    assert adaptive_threshold(80) < adaptive_threshold(20)
    assert adaptive_threshold(None) == 0.65


async def test_blockchain_identity_emergency_access_lifecycle(env):
    http, make_user = env
    tourist, th = await make_user('tourist')
    admin, ah = await make_user('admin')
    responder, rh = await make_user('tourist')
    device, _ = await register_device(http, th)

    record = {'full_name': 'Test Tourist', 'blood_group': 'O+', 'allergies': 'penicillin'}
    r = await http.put(f'{API}/identity/me', headers=th, json=record)
    assert r.status_code == 200, r.text
    identity_hash = r.json()['identity_hash']
    assert (await state.db.identity_vault.find_one({'user_id': tourist}))['ciphertext']
    assert 'penicillin' not in json.dumps(await state.db.ledger_blocks.find({}, {'_id': 0}).to_list(None))  # only the hash is on chain

    # Unverified users cannot request access.
    assert (await http.post(f'{API}/identity/emergencies/SOS-NONE/access', headers=rh)).status_code == 403
    r = await http.post(f'{API}/identity/responders/{responder}/verify', headers=ah)
    assert r.status_code == 200, r.text
    rh = {'Authorization': f'Bearer {create_access_token(responder, "responder")}'}

    # No active emergency -> contract refuses.
    r = await http.post(f'{API}/identity/emergencies/SOS-NONE/access', headers=rh)
    assert r.status_code == 403 and 'No active emergency' in r.text

    r = await http.post(f'{API}/sos', headers=th, json={'device_id_hash': device, 'trigger_source': 'manual', 'lat': 12.97, 'lon': 77.59})
    assert r.status_code == 200, r.text
    event_id = r.json()['event_id_public']

    r = await http.post(f'{API}/identity/emergencies/{event_id}/access', headers=rh)
    assert r.status_code == 200, r.text
    grant = r.json()
    assert grant['identity_hash'] == identity_hash

    r = await http.get(f'{API}/identity/grants/{grant["grant_id"]}/release', headers=rh)
    assert r.status_code == 200, r.text
    released = r.json()
    assert released['integrity_verified']
    key = base64.b64decode(released['decryption_key'])
    plain = AESGCM(key).decrypt(base64.b64decode(released['nonce']), base64.b64decode(released['ciphertext']), released['associated_data'].encode())
    assert json.loads(plain)['allergies'] == 'penicillin'

    # Closing the emergency revokes the grant and re-encrypts under a new key.
    r = await http.post(f'{API}/sos/admin/{event_id}/resolve', headers=ah)
    assert r.status_code == 200, r.text
    assert r.json()['revoked_grants'] == [grant['grant_id']]
    assert (await http.get(f'{API}/identity/grants/{grant["grant_id"]}/release', headers=rh)).status_code == 403
    vault = await state.db.identity_vault.find_one({'user_id': tourist})
    with pytest.raises(Exception):
        AESGCM(key).decrypt(base64.b64decode(vault['nonce']), base64.b64decode(vault['ciphertext']), tourist.encode())
    own = (await http.get(f'{API}/identity/me', headers=th)).json()
    assert own['record']['allergies'] == 'penicillin' and own['on_chain'] and own['version'] == 2

    r = await http.get(f'{API}/ledger/verify', headers=ah)
    assert r.json()['valid'], r.json()
    types = [b['tx']['type'] async for b in state.db.ledger_blocks.find({}).sort('index', 1)]
    assert types[:1] == ['GENESIS'] and 'ACCESS_GRANTED' in types and 'ACCESS_REVOKED' in types and 'EMERGENCY_CLOSED' in types

    # Tampering with any stored block is detected.
    await state.db.ledger_blocks.update_one({'tx.type': 'IDENTITY_REGISTERED'}, {'$set': {'tx.data.identity_hash': '0' * 64}})
    r = await http.get(f'{API}/ledger/verify', headers=ah)
    assert not r.json()['valid'] and r.json()['error'] == 'hash_mismatch'


async def test_mesh_and_sms_packets_create_one_authenticated_emergency(env, monkeypatch):
    http, make_user = env
    tourist, th = await make_user('tourist')
    gateway, gh = await make_user('tourist')
    device, key = await register_device(http, th)
    event_id = uuid.uuid4().hex

    good = packet(tourist, device, key, event_id=event_id)
    r = await http.post(f'{API}/mesh/relay/device', headers=gh, json={'packet': good, 'hops': 3, 'path': ['a', 'b', 'c']})
    assert r.status_code == 200, r.text
    assert r.json()['status'] == 'delivered' and r.json()['event_id_public']
    event = await state.db.sos_events.find_one({'client_event_id': event_id})
    assert event['user_id'] == tourist and event['delivered_via'] == 'mesh' and event['mesh_hops'] == 3

    # The same emergency arriving again (another relay path, or via SMS) is not duplicated.
    assert (await http.post(f'{API}/mesh/relay/device', headers=gh, json={'packet': good, 'hops': 1})).json()['status'] == 'duplicate'
    monkeypatch.setattr(settings, 'twilio_validate_signature', False)
    await http.post(f'{API}/webhooks/twilio/inbound', data={'Body': good, 'From': '+10000000000'})
    assert await state.db.sos_events.count_documents({'user_id': tourist}) == 1

    tampered = good.replace('12.971600', '13.971600')
    assert (await http.post(f'{API}/mesh/relay/device', headers=gh, json={'packet': tampered, 'hops': 1})).status_code == 422
    stale = packet(tourist, device, key, ts=int(time.time()) - 3 * 86400)
    assert (await http.post(f'{API}/mesh/relay/device', headers=gh, json={'packet': stale, 'hops': 1})).status_code == 422

    # SMS tier: a GPS-triggered packet texted to the Twilio number becomes an emergency.
    await state.db.sos_events.update_many({'user_id': tourist}, {'$set': {'status': 'resolved'}})
    sms_packet = packet(tourist, device, key, trigger='gps', conf='', gps='1')
    r = await http.post(f'{API}/webhooks/twilio/inbound', data={'Body': sms_packet, 'From': '+10000000000'})
    assert r.status_code == 200
    sms_event = await state.db.sos_events.find_one({'user_id': tourist, 'delivered_via': 'sms'})
    assert sms_event and sms_event['trigger_source'] == 'gps' and sms_event['gps_anomaly']

    monkeypatch.setattr(settings, 'twilio_validate_signature', True)
    r = await http.post(f'{API}/webhooks/twilio/inbound', data={'Body': sms_packet})
    assert r.status_code == 403


async def test_automatic_triggers_use_adaptive_threshold_and_dedupe(env):
    http, make_user = env
    tourist, th = await make_user('tourist')
    device, _ = await register_device(http, th)
    base = {'device_id_hash': device, 'lat': 12.97, 'lon': 77.59}

    risk = (await http.get(f'{API}/risk/current', headers=th, params={'lat': 12.97, 'lon': 77.59})).json()
    assert risk['degraded'] and risk['adaptive_audio_threshold'] == adaptive_threshold(risk['score'])
    assert '_id' not in risk

    low = await http.post(f'{API}/sos', headers=th, json={**base, 'trigger_source': 'audio', 'distress_confidence': 0.2})
    assert low.json()['status'] == 'rejected'
    high = await http.post(f'{API}/sos', headers=th, json={**base, 'trigger_source': 'audio', 'distress_confidence': 0.95, 'client_event_id': uuid.uuid4().hex})
    assert high.json()['event_id_public'] and high.json()['status'] in ('delivered', 'partial')
    # Independently invocable by GPS (claim 2) -- deduplicated against the active automatic emergency.
    gps = await http.post(f'{API}/sos', headers=th, json={**base, 'trigger_source': 'gps', 'gps_anomaly': True})
    assert gps.json().get('duplicate') and gps.json()['event_id_public'] == high.json()['event_id_public']

    r = await http.post(f'{API}/sos/{high.json()["event_id_public"]}/cancel', headers=th)
    assert r.status_code == 200 and r.json()['status'] == 'cancelled'
    gps = await http.post(f'{API}/sos', headers=th, json={**base, 'trigger_source': 'gps', 'gps_anomaly': True})
    assert gps.json()['event_id_public'] and not gps.json().get('duplicate')


async def test_risk_service_uses_live_components_when_available(env, monkeypatch):
    http, make_user = env
    _, th = await make_user('tourist')

    async def stormy(self, lat, lon):
        return {'wind': {'speed': 20}, 'rain': {'1h': 12}, 'visibility': 500}
    monkeypatch.setattr('app.integrations.openweather.OpenWeatherClient.current', stormy)
    r = (await http.post(f'{API}/risk/calculate', headers=th, json={'lat': 10.0, 'lon': 76.0, 'refresh_external': True})).json()
    assert not r['degraded'] and r['components']['weather'] == 95.0
    assert r['adaptive_audio_threshold'] < 0.65
    cached = (await http.get(f'{API}/risk/current', headers=th, params={'lat': 10.0, 'lon': 76.0})).json()
    assert cached['score'] == r['score']
    assert RiskService.weather_score({'wind': {'speed': 1}}) == 0.0


async def _burst(http, make_user, n):
    import asyncio
    users = []
    for _ in range(n):
        _, h = await make_user('tourist')
        device, _ = await register_device(http, h)
        users.append((h, device))

    async def one(h, device):
        t0 = time.perf_counter()
        r = await http.post(f'{API}/sos', headers=h, json={'device_id_hash': device, 'lat': 12.97, 'lon': 77.59, 'trigger_source': 'manual',
                                                           'client_event_id': uuid.uuid4().hex})
        return r.status_code, time.perf_counter() - t0
    return await asyncio.gather(*(one(h, d) for h, d in users))


async def test_mass_incident_burst_every_tourist_gets_an_emergency(env, monkeypatch):
    """Mass incident: 60 different tourists behind one address (carrier NAT) press SOS at once."""
    http, make_user = env
    results = await _burst(http, make_user, 60)
    codes = [c for c, _ in results]
    assert codes.count(200) == 60, codes
    assert (await state.db.sos_events.count_documents({})) == 60
    assert (await http.get(f'{API}/ledger/verify', headers=(await make_user('admin'))[1])).json()['valid']


async def test_sos_rate_limit_is_per_tourist(env, monkeypatch):
    http, make_user = env
    monkeypatch.setattr(settings, 'sos_rate_limit', '3/minute')
    _, h = await make_user('tourist')
    device, _ = await register_device(http, h)
    codes = [(await http.post(f'{API}/sos', headers=h, json={'device_id_hash': device, 'lat': 1.0, 'lon': 1.0, 'trigger_source': 'manual',
                                                             'client_event_id': uuid.uuid4().hex})).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    _, other = await make_user('tourist')
    other_device, _ = await register_device(http, other)
    r = await http.post(f'{API}/sos', headers=other, json={'device_id_hash': other_device, 'lat': 1.0, 'lon': 1.0, 'trigger_source': 'manual'})
    assert r.status_code == 200


async def test_deferred_ledger_mode_still_opens_the_emergency(env, monkeypatch):
    import asyncio
    http, make_user = env
    monkeypatch.setattr(settings, 'sos_ledger_mode', 'deferred')
    tourist, th = await make_user('tourist')
    device, _ = await register_device(http, th)
    r = await http.post(f'{API}/sos', headers=th, json={'device_id_hash': device, 'lat': 1.0, 'lon': 1.0, 'trigger_source': 'manual'})
    assert r.status_code == 200 and r.json()['event_id_public']
    for _ in range(50):
        if await state.db.ledger_blocks.find_one({'tx.type': 'EMERGENCY_OPENED', 'tx.data.event_id': r.json()['event_id_public']}):
            break
        await asyncio.sleep(0.05)
    else:
        raise AssertionError('deferred ledger block was never written')


async def test_phone_sms_gateway_forwards_signed_packet_once(env):
    http, make_user = env
    tourist, th = await make_user('tourist')
    _, gh = await make_user('tourist')  # the gateway phone's own account
    device, mesh_key = await register_device(http, th)
    sms = packet(tourist, device, mesh_key, trigger='manual', conf='0.000')
    r = await http.post(f'{API}/webhooks/sms-gateway', headers=gh, json={'packet': sms, 'from_number': '+919800000000', 'received_at_ms': 1})
    assert r.status_code == 200 and r.json()['status'] == 'delivered', r.text
    event = await state.db.sos_events.find_one({'event_id_public': r.json()['event_id_public']})
    assert event['delivered_via'] == 'sms' and event['user_id'] == tourist
    again = await http.post(f'{API}/webhooks/sms-gateway', headers=gh, json={'packet': sms})
    assert again.json()['status'] == 'duplicate'
    forged = sms[:-4] + 'AAAA'
    assert (await http.post(f'{API}/webhooks/sms-gateway', headers=gh, json={'packet': forged})).status_code == 422
    assert (await http.post(f'{API}/webhooks/sms-gateway', json={'packet': sms})).status_code == 401
