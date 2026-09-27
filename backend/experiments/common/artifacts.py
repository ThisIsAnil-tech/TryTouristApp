from pathlib import Path
import json

ROOT = Path('/app/experiment_artifacts')
ROOT.mkdir(parents=True, exist_ok=True)

def save_json(run_id, name, data):
    path = ROOT / f'{run_id}_{name}.json'
    path.write_text(json.dumps(data, indent=2, default=str), encoding='utf-8')
    return str(path)
