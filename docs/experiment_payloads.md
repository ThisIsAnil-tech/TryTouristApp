# Experiment record payloads

Submit records with `POST /api/v1/experiments/records`. The runner only uses fields that actually exist. Recommended payloads:

1. Audio: `y_true`, `y_pred`, optional `baseline_y_pred`.
2. GPS: `actual_anomaly`, `predicted_anomaly`, optional `fixed_threshold_anomaly`.
3. Risk: `actual_risk`, `predicted_risk`, `actual_level`, `predicted_level`, optional `static_rule_risk`.
4. Decision: `actual_trigger`, `predicted_trigger`, optional `rule_engine_trigger`.
5. Internet: `success`, `delay_ms`, optional `baseline_success`, `baseline_delay_ms`.
6. SMS: same delivery fields plus optional Internet baseline.
7. Mesh: same delivery fields plus optional SMS-only baseline.
8. Auth: `response_time_ms`, `throughput_rps`, optional baseline equivalents.
9. Mobile: `fps`, `memory_mb`, `battery_drain_pct`.
10. Edge AI: `inference_ms`, `cpu_pct`, `ram_mb`.
11. Battery: `duration_hours`, `battery_start_pct`, `battery_end_pct`.
12. E2E: ISO `detection_time`, `delivery_time`.
13. Field: `success`, `satisfaction`.
14. Scalability: `latency_ms`, `throughput_rps`.
15. Overall: generated from completed experiment 1-14 runs.

Do not insert synthetic records just to make an experiment complete.
