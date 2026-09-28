"""Risk score validation without ground-truth labels (reviewer item B1).

1. Severe-weather replay: hourly ERA5 reanalysis (Open-Meteo archive, free, no key) for documented
   Indian extreme-weather events vs. the same place 30 days earlier, pushed through the real
   RiskService.weather_score. Reanalysis has no visibility field, so visibility is taken as clear
   (10 km), which can only under-score an event.
2. Weight sensitivity: the production weights (history 0.25, weather 0.40, news 0.35) are perturbed
   one at a time (+-0.10) and jointly (1000 Dirichlet draws around them); we report how often the
   low/medium/high level changes and the rank correlation of scores, on the 12 live Exp 3 cities plus
   the replayed events.

    docker exec trytouristapp-backend-1 python scripts/risk_validation.py
Output: experiment_results/paper/risk_validation.json
"""
import json
import random
import sys
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scipy.stats import spearmanr  # noqa: E402

from app.services.risk_service import RiskService  # noqa: E402

BASE = Path(__file__).resolve().parents[1] / 'experiment_results'
WEIGHTS = {'historical': 0.25, 'weather': 0.40, 'news': 0.35}
# Documented events: (name, lat, lon, event day). Sources: IMD cyclone/flood reports.
EVENTS = [
    ('Cyclone Michaung, Chennai', 13.08, 80.27, '2023-12-04'),
    ('Kerala floods, Munnar', 10.09, 77.06, '2018-08-16'),
    ('Wayanad landslides, Meppadi', 11.55, 76.13, '2024-07-30'),
    ('Himachal floods, Manali', 32.24, 77.19, '2023-07-09'),
    ('Uttarakhand floods, Kedarnath', 30.73, 79.07, '2013-06-16'),
    ('Mumbai floods', 19.08, 72.88, '2005-07-26'),
    ('Cyclone Fani, Puri', 19.81, 85.83, '2019-05-03'),
    ('Cyclone Amphan, Kolkata', 22.57, 88.36, '2020-05-20'),
    ('Cyclone Biparjoy, Jakhau', 23.22, 68.72, '2023-06-15'),
    ('Cyclone Tauktae, Diu', 20.71, 70.98, '2021-05-17'),
]


def level(score):
    return 'low' if score < 33.3 else 'medium' if score < 66.7 else 'high'


def combine(c, w):
    parts = [(w[k], c[k]) for k in w if c.get(k) is not None]
    return sum(a * v for a, v in parts) / sum(a for a, _ in parts)


def day_max_weather(lat, lon, day):
    q = urllib.parse.urlencode({'latitude': lat, 'longitude': lon, 'start_date': day, 'end_date': day,
                                'hourly': 'wind_speed_10m,precipitation', 'wind_speed_unit': 'ms', 'timezone': 'UTC'})
    with urllib.request.urlopen(f'https://archive-api.open-meteo.com/v1/archive?{q}', timeout=30) as r:
        h = json.load(r)['hourly']
    scores = [RiskService.weather_score({'wind': {'speed': w or 0}, 'rain': {'1h': p or 0}, 'visibility': 10000})
              for w, p in zip(h['wind_speed_10m'], h['precipitation'])]
    return {'weather_score_max': max(scores), 'wind_max_ms': max(x or 0 for x in h['wind_speed_10m']),
            'rain_max_mm_per_h': max(x or 0 for x in h['precipitation']), 'rain_day_mm': round(sum(x or 0 for x in h['precipitation']), 1)}


def main():
    replay = []
    for name, lat, lon, day in EVENTS:
        control = (date.fromisoformat(day) - timedelta(days=30)).isoformat()
        ev, ct = day_max_weather(lat, lon, day), day_max_weather(lat, lon, control)
        replay.append({'event_name': name, 'lat': lat, 'lon': lon, 'event_day': day, 'control_day': control, 'event': ev, 'control': ct})
        print(name, ev, 'control', ct, flush=True)
    detected = sum(r['event']['weather_score_max'] > r['control']['weather_score_max'] for r in replay)

    live = json.loads((BASE / 'measurements' / 'exp03.json').read_text())['rows']
    cases = [{'name': r['place'], 'historical': r['historical_component'], 'weather': r['weather_component'], 'news': r['news_component']}
             for r in live if 'error' not in r]
    # Events: weather from the replay, news/history unknown -> treated like the live median city.
    news_med = sorted(c['news'] for c in cases)[len(cases) // 2]
    cases += [{'name': r['event_name'], 'historical': 0.0, 'weather': r['event']['weather_score_max'], 'news': news_med} for r in replay]
    base = [combine(c, WEIGHTS) for c in cases]

    oat = []
    for k in WEIGHTS:
        for d in (-0.10, 0.10):
            w = dict(WEIGHTS)
            w[k] = max(0.0, w[k] + d)
            s = [combine(c, w) for c in cases]
            oat.append({'weight': k, 'delta': d, 'level_changes': sum(level(a) != level(b) for a, b in zip(base, s)),
                        'max_abs_score_change': round(max(abs(a - b) for a, b in zip(base, s)), 2),
                        'spearman': round(float(spearmanr(base, s).statistic), 4)})
    rng = random.Random(7)
    flips, rhos = 0, []
    for _ in range(1000):
        g = {k: rng.gammavariate(20 * v, 1) for k, v in WEIGHTS.items()}  # Dirichlet(20 x w0)
        tot = sum(g.values())
        s = [combine(c, {k: v / tot for k, v in g.items()}) for c in cases]
        flips += sum(level(a) != level(b) for a, b in zip(base, s))
        rhos.append(spearmanr(base, s).statistic)
    rhos.sort()
    out = {
        'formula': {'score': 'weighted mean of AVAILABLE components (weights renormalised when weather/news fail)',
                    'weights': WEIGHTS,
                    'weather': 'wind >=15 m/s +35, >=10 +20; rain(1h) >=10 mm +35, >=2 +15; visibility <1 km +25, <3 km +10; cap 100',
                    'news': '15 x (NewsAPI articles whose title/description contain accident|crime|danger|storm|flood|fire|'
                            'emergency|warning), cap 100',
                    'historical': '10 x (non-cancelled SOS events + imported incidents in the 0.01 deg geocell), cap 100',
                    'levels': 'low < 33.3 <= medium < 66.7 <= high',
                    'threshold': 'audio threshold = 0.75 - 0.40 x score / 100'},
        'severe_weather_replay': {'events_scoring_above_control': f'{detected}/{len(replay)}', 'rows': replay},
        'sensitivity': {'cases': len(cases), 'one_at_a_time': oat,
                        'dirichlet_1000': {'level_change_rate': round(flips / (1000 * len(cases)), 4),
                                           'spearman_median': round(float(rhos[500]), 4), 'spearman_p5': round(float(rhos[50]), 4)}},
        'limits': 'No ground-truth risk labels: this shows the score reacts to documented hazards and is stable to '
                  'the weight choice, not that it predicts incidents.',
    }
    (BASE / 'paper').mkdir(parents=True, exist_ok=True)
    (BASE / 'paper' / 'risk_validation.json').write_text(json.dumps(out, indent=2), encoding='utf-8')
    print(json.dumps(out['sensitivity'], indent=1), '\nreplay', out['severe_weather_replay']['events_scoring_above_control'])


if __name__ == '__main__':
    main()
