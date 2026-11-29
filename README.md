# MLOps Course Project

## Setup
```
pip install -r requirements.txt
```

## Run tests
```
pytest
```

## Run API
```
python src/serving/app.py
```

## Subsystem docs

Each major subsystem has its own README with setup/usage details:
- `feature_store/README.md` — Feast feature store (offline + online)
- `pipelines/airflow/README.md` — Airflow DAGs (scheduling + data validation)
- `pipelines/kubeflow/README.md` — Kubeflow training pipeline (local execution)
- `docker/README.md` — Docker/Compose and BentoML serving setup
- `k8s/README.md` — Kubernetes manifests for the local `kind` cluster
- `monitoring/README.md` — Prometheus/Grafana + Evidently monitoring

See also `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `docs/RISK_ASSESSMENT.md`, `docs/DATASET.md`,
and `docs/REPORT.md`.
