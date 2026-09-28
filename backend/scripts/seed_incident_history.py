"""Imports public incident records into the Risk Score Database history (reviewer item B1).

CSV columns (header required): source_id,lat,lon,date,type,source
    source_id  unique id from the source dataset (re-imports are idempotent)
    date       YYYY-MM-DD
    type       e.g. drowning, landslide, assault, road_accident, missing_person
    source     dataset name + licence, e.g. "EM-DAT (CC BY-NC)" -- cite it in the paper

    docker exec trytouristapp-backend-1 python scripts/seed_incident_history.py incidents.csv [--dry-run]

Each record adds to the historical component of every later risk score for its ~1 km geocell
(historical = min(10 x incidents, 100)).
"""
import argparse
import asyncio
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402
from pymongo import UpdateOne  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.utils.geo import geocell  # noqa: E402


async def main(path: str, dry_run: bool):
    ops, cells = [], {}
    with open(path, newline='', encoding='utf-8') as fh:
        for row in csv.DictReader(fh):
            lat, lon = float(row['lat']), float(row['lon'])
            doc = {'source_id': row['source_id'], 'lat': lat, 'lon': lon, 'geocell': geocell(lat, lon),
                   'date': datetime.strptime(row['date'], '%Y-%m-%d').replace(tzinfo=timezone.utc),
                   'type': row['type'], 'source': row['source'], 'imported_at': datetime.now(timezone.utc)}
            cells[doc['geocell']] = cells.get(doc['geocell'], 0) + 1
            ops.append(UpdateOne({'source_id': doc['source_id']}, {'$set': doc}, upsert=True))
    print(f'{len(ops)} incidents in {len(cells)} geocells; busiest: {sorted(cells.items(), key=lambda x: -x[1])[:5]}')
    if dry_run or not ops:
        return
    db = AsyncIOMotorClient(settings.mongodb_uri, tz_aware=True)[settings.mongodb_db_name]
    await db.incident_history.create_index('geocell')
    await db.incident_history.create_index('source_id', unique=True)
    r = await db.incident_history.bulk_write(ops)
    print(f'upserted {r.upserted_count}, updated {r.modified_count}; risk snapshots refresh within 15 min')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('csv')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    asyncio.run(main(a.csv, a.dry_run))
