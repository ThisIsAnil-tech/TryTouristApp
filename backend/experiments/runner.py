import argparse
import asyncio
import json
import importlib
import sys

async def run_experiment(exp_no: int, config_path: str):
    print(f"Loading configuration from {config_path}...")
    try:
        with open(config_path, 'r') as f:
            config = json.load(f)
    except Exception as e:
        print(f"Failed to load config: {e}")
        sys.exit(1)

    module_name = f"experiments.exp{exp_no:02d}_audio.run" if exp_no == 1 else f"experiments.exp{exp_no:02d}_generic.run"
    
    try:
        exp_module = importlib.import_module(module_name)
    except ModuleNotFoundError:
        print(f"Experiment {exp_no} module ({module_name}) not found or not implemented yet.")
        sys.exit(1)

    print(f"Starting Experiment {exp_no}...")
    await exp_module.execute(config)
    print(f"Experiment {exp_no} completed successfully.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Edge Guard Research Experiment Runner")
    parser.add_argument("--experiment", type=int, required=True, help="Experiment number (1-15)")
    parser.add_argument("--config", type=str, required=True, help="Path to experiment configuration JSON")
    
    args = parser.parse_args()
    
    asyncio.run(run_experiment(args.experiment, args.config))
