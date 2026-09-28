"""Joins on-phone field-log records with server-side emergencies (reviewer items A7-A10).

Phones record when they started sending (sos_tier_timing, sms_timing) and the gateway phone records
mesh traces; the server records when each emergency was created. Joining on client_event_id gives
end-to-end delivery time per tier. Phone and server clocks differ, so pass the measured phone clock
offset (phone minus true time, ms; see human_intervention.md, "Clock offset") per phone model.

    # records uploaded from the phones (Field tools -> Upload):
    docker exec trytouristapp-backend-1 python scripts/join_field_log.py --from-db
    # or a JSON export (Field tools -> Copy JSON, saved to a file inside backend/):
    docker exec trytouristapp-backend-1 python scripts/join_field_log.py --file field_log_phoneA.json --offset-ms "SM-A155F=+420"
Output: experiment_results/paper/field_join.json and .csv
"""
import argparse
import asyncio
import csv
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

from app.core.config import settings  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / 'experiment_results' / 'paper'


def ms(dt: datetime) -> float:
    return dt.timestamp() * 1000


def stats(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return {'n': len(xs), 'mean': round(statistics.mean(xs)), 'median': round(xs[len(xs) // 2]),
            'p95': round(xs[min(len(xs) - 1, int(0.95 * len(xs)))]), 'max': round(xs[-1])}


async def main(a):
    db = AsyncIOMotorClient(settings.mongodb_uri, tz_aware=True)[settings.mongodb_db_name]
    if a.file:
        records = [r['payload'] | {'_exp': r['experiment_no']} for r in json.loads(Path(a.file).read_text(encoding='utf-8'))]
    else:
        records = [r['payload'] | {'_exp': r['experiment_no']} async for r in
                   db.experiment_records.find({'dataset_version': 'field-2026'}, {'payload': 1, 'experiment_no': 1})]
    offsets = dict(x.split('=') for x in a.offset_ms) if a.offset_ms else {}
    rows = []
    for r in records:
        cid = r.get('client_event_id') or r.get('event_id')
        if r.get('kind') not in ('sos_tier_timing', 'sms_timing', 'mesh_trace') or not cid:
            continue
        ev = await db.sos_events.find_one({'client_event_id': cid}, {'_id': 0, 'created_at': 1, 'delivered_via': 1, 'mesh_hops': 1, 'event_id_public': 1})
        off = float(offsets.get((r.get('device') or {}).get('model', ''), 0))
        if r['kind'] == 'sos_tier_timing':
            start = ms(datetime.fromisoformat(r['phone_start_utc'].replace('Z', '+00:00'))) - off
        elif r['kind'] == 'sms_timing':
            start = (r.get('start_ms') or 0) - off
        else:
            start = None  # mesh trace: only per-node residence times (single clock each)
        row = {'kind': r['kind'], 'client_event_id': cid, 'phone': (r.get('device') or {}).get('model'),
               'forced_tier': r.get('only_tier'), 'phone_result_tier': r.get('result_tier'),
               'server_received': ev is not None, 'server_via': ev and ev.get('delivered_via'), 'mesh_hops': ev and ev.get('mesh_hops'),
               'e2e_ms': round(ms(ev['created_at']) - start) if ev and start else None}
        if r['kind'] == 'sms_timing':
            row['radio_sent_ms'] = r['sent_ms'] - r['start_ms'] if r.get('sent_ms') else None
            row['delivery_report_ms'] = r['delivered_ms'] - r['start_ms'] if r.get('delivered_ms') else None
            row['parts'] = r.get('parts')
        if r['kind'] == 'mesh_trace':
            tr = r.get('trace') or []
            row['node_residence_ms'] = [t['tx'] - t['rx'] for t in tr if 'rx' in t and 'tx' in t]
            row['gateway_upload_ms'] = r['upload_end_ms'] - r['upload_start_ms']
            row['routing_mode'] = r.get('routing_mode')
        rows.append(row)
    forwards = {}
    for r in records:
        if r.get('kind') == 'mesh_forward' and r.get('event_id'):
            forwards[r['event_id']] = forwards.get(r['event_id'], 0) + r.get('transmissions', 0)
    for row in rows:
        if row['kind'] == 'mesh_trace':
            row['total_transmissions'] = forwards.get(row['client_event_id'])
    groups = {}
    for row in rows:
        key = f"{row['kind']}|{row.get('forced_tier') or row.get('routing_mode') or ''}|{row['phone']}"
        groups.setdefault(key, []).append(row)
    summary = {k: {'n': len(v), 'server_received': sum(r['server_received'] for r in v), 'e2e_ms': stats([r['e2e_ms'] for r in v]),
                   **({'delivery_report_ms': stats([r.get('delivery_report_ms') for r in v])} if v[0]['kind'] == 'sms_timing' else {}),
                   **({'gateway_upload_ms': stats([r.get('gateway_upload_ms') for r in v]),
                       'transmissions': stats([r.get('total_transmissions') for r in v])} if v[0]['kind'] == 'mesh_trace' else {})}
               for k, v in groups.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'field_join.json').write_text(json.dumps({'clock_offsets_ms': offsets, 'summary': summary, 'rows': rows}, indent=2, default=str), encoding='utf-8')
    with open(OUT / 'field_join.csv', 'w', newline='') as fh:
        keys = sorted({k for r in rows for k in r})
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--file')
    ap.add_argument('--from-db', action='store_true')
    ap.add_argument('--offset-ms', nargs='*', help='PHONE_MODEL=offset, phone clock minus true time in ms')
    asyncio.run(main(ap.parse_args()))
