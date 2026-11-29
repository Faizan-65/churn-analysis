# Monitoring

See `src/monitoring/README.md` for the one-call `init_metrics(app)` wiring snippet and what it instruments.

## Scrape target assumption

`prometheus.yml` scrapes `api:5000` (Docker Compose service name `api`, exposing `/metrics` on port 5000). That service is owned by a parallel lane adding it to `docker-compose.yml`; if the service ends up named or ported differently, update the `targets` list in `prometheus.yml` to match.

## Running locally

```
docker compose up prometheus grafana
```

Grafana (http://localhost:3000, default admin/admin) auto-provisions the Prometheus datasource and the "Churn API" dashboard (request rate, error rate, p95 latency) from `monitoring/grafana/provisioning/`.

## Alert rule

Add to a Prometheus rules file (e.g. `monitoring/alerts.yml`, loaded via `rule_files` in `prometheus.yml`):

```yaml
groups:
  - name: churn-api
    rules:
      - alert: HighErrorRate
        expr: sum(rate(http_errors_total[5m])) / sum(rate(http_requests_total[5m])) > 0.05
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Churn API error rate above 5% for 5m"
```

Investigation if it fires: check `/metrics` and app logs for which endpoint/status is spiking, check `log_prediction` output (`src/monitoring/monitor.py`) for malformed or out-of-distribution inputs hitting `/predict`, and run `check_drift` against recent request data vs. the training reference set to rule out data drift as the cause.

If drift or a sustained error spike is confirmed, that's the trigger to kick off the retraining DAG (owned elsewhere, in Airflow): this monitoring module only detects and reports the condition, it does not call the DAG. The handoff is: an on-call engineer (or an alert-driven job) sees the fired alert or a `check_drift` result with `True`, and manually or automatically triggers the Airflow retraining DAG run.
