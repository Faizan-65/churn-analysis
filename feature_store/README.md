# Feature store

Feast `(open-source feature store: versions and serves ML features from a shared offline/online store)` layer sitting between feature engineering (`src/features/preprocessing.py`) and model training/serving. Course-scope only, not production-grade.

## Layout

- `feature_repo/feature_store.yaml`: project `churn_analysis`, local provider, file-based offline store, sqlite online store, local registry file (all under `feature_repo/data/`).
- `feature_repo/entities.py`: `customer` entity, join key `customerID`.
- `feature_repo/feature_views.py`: `churn_features` FeatureView over a `FileSource` parquet, keyed by `customerID` with `event_timestamp`.
- `materialize.py`: loads the raw CSV via `src.data.ingestion.load_raw_data`, validates it via `src.data.validation.validate_schema`, writes the feature parquet, applies the entity/feature view, and materializes offline -> online (sqlite).

## Features

| Feature | Type | Source | Transformation | Owner |
|---|---|---|---|---|
| tenure | int | raw CSV | validated, passed through | data team |
| MonthlyCharges | float | raw CSV | validated, passed through | data team |
| TotalCharges | float | raw CSV | validated, passed through (blank rows dropped by `validate_schema`) | data team |
| Contract | string | raw CSV | validated, passed through | data team |
| InternetService | string | raw CSV | validated, passed through | data team |

Freshness: materialized on demand by running `materialize.py`; no scheduled refresh in course scope (would be an Airflow DAG in a production setup, which this project deliberately keeps local-only).

## Synthetic event_timestamp

The raw Telco churn CSV has no ingestion or event timestamp. `materialize.py` stamps every row with `pd.Timestamp.now(tz="UTC")` at materialization time as a stand-in event timestamp. This is a course-scope simplification only: it means every row is "as of now" and there is no real point-in-time correctness story. A production system would carry a real event or extract timestamp from the source system.

## Why local/file + sqlite, not S3/BigQuery + Redis

This project's architecture decision keeps all non-serving infra (Airflow, Kubeflow, Feast, Prometheus/Grafana, Kubernetes scaling) local via kind/Docker Compose, with only the Flask API reaching GCP. A local file offline store and sqlite online store satisfy the rubric requirement (a working Feast layer with a real materialize + online lookup) with zero cloud cost or credentials, consistent with that scope trim. Production would swap the offline store for S3/BigQuery/Snowflake and the online store for Redis/DynamoDB for low-latency serving at scale, but that's out of scope here.

## Demo

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python feature_store/materialize.py
```

Then query the online store:

```python
from feast import FeatureStore
store = FeatureStore(repo_path="feature_store/feature_repo")
store.get_online_features(
    features=["churn_features:tenure", "churn_features:MonthlyCharges"],
    entity_rows=[{"customerID": "7590-VHVEG"}],
).to_dict()
```

## Follow-up integration (not done here, out of this lane's scope)

- `src/models/train.py` and `src/serving/app.py` still read features via `src/features/preprocessing.py` directly, not via Feast. Wiring training/serving to pull from the online/offline store is a separate task.
