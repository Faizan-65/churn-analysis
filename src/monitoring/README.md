# src/monitoring

## Wiring metrics into the Flask app

`src/monitoring/metrics.py` is a one-call integration. The serving app owner (`src/serving/app.py`) wires it in, after the Flask app is created, with:

```python
from src.monitoring.metrics import init_metrics
init_metrics(app)
```

This registers `GET /metrics` (Prometheus exposition format) and `before_request`/`after_request` hooks that populate, for every route:
- `http_requests_total{endpoint, status}`
- `http_errors_total{endpoint, status}` (status >= 400)
- `http_request_latency_seconds{endpoint}`

See `monitoring/README.md` (repo root) for the Prometheus/Grafana stack and alerting.

## monitor.py

`log_prediction(request_data, prediction)` logs a structured JSON line per prediction, redacting a small set of obviously sensitive keys (customerID, ssn, email, phone, name, password).

`check_drift(reference_df, current_df, columns=("tenure", "MonthlyCharges"))` runs an Evidently `ValueDrift` check per column and returns `{column: drift_detected_bool}`.
