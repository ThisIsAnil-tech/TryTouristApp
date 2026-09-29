from experiments.common.base import start_run, finish_run
from experiments.common.dataset import records_for
from experiments.common.statistics import mean, percentile

CHARGING = ('charging', 'full')
START_GRACE_S = 180  # tester may unplug just after pressing Start


def _slope(samples):
    """Least-squares battery drain in %/h (positive = draining)."""
    if len(samples) < 3:
        return None
    xs = [s['t_s'] / 3600 for s in samples]
    ys = [float(s['pct']) for s in samples]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return None if den == 0 else -sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def _clean(row):
    """Field-tools sessions: drop charging samples in the first 3 min (unplugged right after Start) and
    re-derive duration, start/end and slope from the rest. A charging sample later invalidates the session.
    Returns None for invalid sessions. Records without samples (manual entry) pass through unchanged."""
    samples = row.get('samples')
    if not samples:
        return row if row.get('valid') is not False else None
    head = 0
    while head < len(samples) and samples[head].get('state') in CHARGING and samples[head]['t_s'] <= START_GRACE_S:
        head += 1
    rest = samples[head:]
    if not rest or any(s.get('state') in CHARGING for s in rest):
        return None
    t0 = rest[0]['t_s']
    rest = [{**s, 't_s': s['t_s'] - t0} for s in rest]
    return {**row, 'duration_hours': rest[-1]['t_s'] / 3600, 'battery_start_pct': rest[0]['pct'],
            'battery_end_pct': rest[-1]['pct'], 'drain_pct_per_hour_slope': _slope(rest), 'valid': True}


def _drain(row):
    # Field-tools sessions carry a least-squares slope over 1-min samples; older records only start/end.
    if isinstance(row.get('drain_pct_per_hour_slope'), (int, float)):
        return float(row['drain_pct_per_hour_slope'])
    if all(isinstance(row.get(k), (int, float)) for k in ('battery_start_pct', 'battery_end_pct', 'duration_hours')) and row['duration_hours'] > 0:
        return (float(row['battery_start_pct']) - float(row['battery_end_pct'])) / float(row['duration_hours'])
    return None


async def run(db, model_version=None, dataset_version=None):
    run=await start_run(db,11,'Battery analysis',model_version,dataset_version)
    records=await records_for(db,11,dataset_version)
    rows=[c for c in (_clean(r.get('payload',{})) for r in records) if c is not None]
    # Sessions under 1 h are excluded: 1 % battery steps make the rate meaningless (old short monitoring sessions).
    rows=[x for x in rows if isinstance(x.get('duration_hours'),(int,float)) and x['duration_hours'] >= 1]
    metrics={'sessions': len(rows)}
    for field in ['duration_hours', 'battery_start_pct', 'battery_end_pct']:
        values=[float(x[field]) for x in rows if x.get(field) is not None and isinstance(x.get(field),(int,float))]
        if values:
            metrics[f'mean_{field}']=round(mean(values),6)
            metrics[f'p95_{field}']=round(percentile(values,95),6)
    drain_rates=[d for d in map(_drain, rows) if d is not None]
    if drain_rates:
        metrics['mean_battery_drain_pct_per_hour']=round(mean(drain_rates),6)
        metrics['p95_battery_drain_pct_per_hour']=round(percentile(drain_rates,95),6)
    # Per monitoring mode (idle / audio / audio_gps / full) for the paper's battery table.
    for mode in sorted({x.get('mode') for x in rows if x.get('mode')}):
        d=[v for v in (_drain(x) for x in rows if x.get('mode') == mode) if v is not None]
        if d:
            metrics[f'{mode}_sessions']=len(d)
            metrics[f'{mode}_mean_drain_pct_per_hour']=round(mean(d),6)
    if not drain_rates: return await finish_run(db,run['run_id'],'not_ready',notes='Required performance/field-test telemetry is missing.')
    return await finish_run(db,run['run_id'],'completed',metrics)
