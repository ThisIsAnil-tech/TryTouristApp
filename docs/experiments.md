# Experimental data contract

Each `experiment_records` document has:
- experiment_no
- run_id (optional until a run is assigned)
- dataset_version
- model_version
- device_id_hash (when applicable)
- payload
- created_by
- created_at

The runner only reports metrics from actual records. Missing required records => `not_ready`.
