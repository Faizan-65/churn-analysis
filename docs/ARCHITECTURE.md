# Architecture

End-to-end flow for the churn prediction system, reflecting the actual stack decisions made for
this project (not a generic MLOps reference diagram). Some of these components (Feast, Airflow,
Kubeflow, the `kind` cluster, Prometheus/Grafana/Evidently) are being built out in parallel by
other contributors and may not all be present in this worktree yet — the diagram below is the
target architecture all branches are converging on.

```mermaid
flowchart TD
    A[data/raw/telco_customer_churn.csv<br/>IBM Telco Customer Churn dataset] -->|dvc add / dvc push| B[(DVC remote on DagsHub)]
    B -->|dvc pull| C[Feast feature store<br/>local offline store + online store]
    C --> D[Airflow DAG<br/>schedule + data validation<br/>src/data/validation.py ChurnRecord]
    D -->|triggers on valid data| E[Kubeflow pipeline<br/>local execution]

    subgraph E[Kubeflow pipeline - local execution]
        E1[preprocess<br/>src/features/preprocessing.py]
        E2[train<br/>src/models/train.py]
        E3[evaluate<br/>src/models/evaluate.py]
        E1 --> E2 --> E3
    end

    E3 -->|log params/metrics/model| F[MLflow Tracking + Model Registry<br/>self-hosted via docker-compose]
    F -->|promote model version| G[GitHub Actions CI<br/>lint + pytest + docker build]
    G -->|on merge to main| H[GitHub Actions CD<br/>deploy workflow]

    H -->|push image| I[(GCP Artifact Registry<br/>project: speculo-staging)]
    I -->|deploy revision| J[Cloud Run<br/>Flask API container]
    I -.alternate serving path.-> K[BentoML service<br/>same model artifact]

    I -->|also deployed for demo| L[kind local Kubernetes cluster<br/>k8s manifests - scaling/orchestration demo]

    J --> M[src/serving/app.py<br/>GET /health, GET /model-info, POST /predict]
    K --> M
    L --> M

    M -->|request/response metrics| N[Prometheus]
    N --> O[Grafana dashboards]
    M -->|prediction + feature distributions| P[Evidently<br/>data + prediction drift reports]

    O -->|alert on SLO breach| D
    P -->|drift detected| D
    D -->|re-trigger on drift/schedule| E
```

## Notes on the decisions this diagram encodes

- **DVC + DagsHub, not a GCS/S3 DVC remote** — chosen so the dataset and model artifacts stay
  decoupled from the GCP project used for compute, and so local dev doesn't need GCP credentials
  just to pull data.
- **Feast is local-only** (no managed feature store) — this is a course project, so the offline
  store is file-based and the online store is a local Redis/SQLite instance rather than a managed
  service.
- **Kubeflow runs locally**, not on a managed pipeline service — the pipeline is defined with the
  Kubeflow SDK but executed against a local runner, since the course scope doesn't call for GKE.
- **MLflow is self-hosted via `docker-compose`**, not Databricks-managed — tracking server +
  backend store + artifact store all run as containers alongside the rest of local dev.
- **Two serving paths exist on purpose**: the Flask app (`src/serving/app.py`) is the primary
  contract described in this repo's tests; BentoML is an alternate packaging path demonstrating a
  different serving pattern, not a replacement.
- **`kind` deployment is separate from the Cloud Run deployment** — Cloud Run demonstrates the
  "real" CI/CD-to-cloud path; `kind` demonstrates Kubernetes orchestration/scaling concepts
  locally without needing a GKE cluster.
- **Monitoring feeds back into Airflow**, not a human-in-the-loop-only process — Evidently drift
  reports and Prometheus/Grafana SLO alerts are both intended to be able to re-trigger the Airflow
  DAG that kicks off retraining, closing the loop.
