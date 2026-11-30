# Churn Prediction MLOps Project: Technical Report

Repo: `Faizan-65/churn-analysis` (public). Dataset: IBM Telco Customer Churn, see `docs/DATASET.md`.

**Team:** Faizan Aslam, Sami Ur Rehman, Faizan Atif.

## Architecture Overview

One decision shapes almost everything else here: Airflow, Kubeflow, Feast, Prometheus, Grafana,
Evidently, and the Kubernetes scaling demo all run locally, through Docker Compose and `kind`.
Only the Flask API leaves the laptop, deployed on GCP (`speculo-staging`) through Artifact Registry
and Cloud Run. The spec allows local infrastructure instead of forcing everything onto a hosted
cluster, and there was no reason to spend real money on a shared company project just to tick a
box. Full diagram in `docs/ARCHITECTURE.md`.

```
raw CSV -> DVC/DagsHub -> Feast -> Airflow (schedule+validate) -> Kubeflow (preprocess/train/eval)
  -> MLflow (tracking+registry) -> GitHub Actions CI/CD -> Flask API (Docker, BentoML alt path)
  -> Cloud Run + kind cluster -> Prometheus/Grafana/Evidently -> feeds back into Airflow retraining
```

## Reproducibility

Code is in Git; the dataset is DVC-tracked against a DagsHub remote, with credentials kept out of
git in a gitignored `.dvc/config.local`. `src/data/validation.py` runs a Pydantic schema over every
row and quarantines failures instead of coercing them; on the real CSV this catches exactly 11 of
7,043 rows, all with a blank `TotalCharges` field, confirmed by hand against the raw file. Full
reproduction from a clean clone: `dvc pull`, `pip install -r requirements.txt`, `pytest` (18
passed, 1 skipped), then `python src/models/train.py` to retrain and log a fresh run to MLflow.
Older code+data pairs recover together via `git checkout <sha> -- *.dvc && dvc checkout`.

## Experiment Tracking

MLflow runs self-hosted via Docker Compose. Every training run logs model type, hyperparameters,
all four metrics, the feature column list, and the fitted model. Baseline (80/20 split,
`random_state=42`):

| Metric | Value |
|---|---|
| Accuracy | 0.787 |
| Precision | 0.622 |
| Recall | 0.511 |
| F1 | 0.561 |

That beats the majority-class baseline (~0.735 accuracy, zero recall on churners); `tests/test_model.py`
guards against regressing to it. The Kubeflow pipeline's own training component reproduced nearly
identical numbers independently, a good sign it mirrors the real training code. Models are promoted
with `mlflow.register_model(...)` followed by `transition_model_version_stage(..., "Production")`,
which is how `serving/model_loader.py` finds them.

## CI/CD

`ci.yml` lints, tests, and builds the Docker image on every push and PR, failing fast on any step.
`deploy.yml` re-runs that gate on `main`, then deploys to Cloud Run via Workload Identity
Federation (secrets: `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`, `GCP_PROJECT_ID`).
Open gap: neither workflow runs `dvc pull`, so `pytest` would fail on a genuinely clean runner that
has no local copy of the CSV. Fix is a `dvc pull` step gated on a `DAGSHUB_TOKEN` secret, not yet
added.

## Deployment

**Live and verified**, not theoretical. Built and pushed via `gcloud builds submit`
(`docker/cloudbuild.yaml`) after local `docker push` kept failing on Docker Desktop's internal
proxy; Cloud Build sidesteps that by building inside GCP directly. A `.gcloudignore` had to
whitelist `mlflow.db`/`mlruns/` since both are gitignored but the deployed image needs them baked
in.

- **Image:** `us-central1-docker.pkg.dev/speculo-staging/churn-api-repo/churn-api:v1`
- **Cloud Run:** service `churn-api`, `us-central1`, 1 vCPU/512Mi, scales to zero when idle
- **URL:** `https://churn-api-70707136872.us-central1.run.app`

```
GET /health        -> {"status":"ok"}
GET /model-info     -> {"is_stub":false,"version":"churn-prediction:Production"}
POST /predict (body)   -> {"model_version":"churn-prediction:Production","prediction":0}
POST /predict (no body) -> HTTP 400
```

A real bug surfaced along the way: MLflow's registry keeps the model's location in two columns,
`source` and `storage_location`. Updating only `source` left the container silently serving a stub
model instead of erroring out. Both columns need rewriting before baking a locally-trained registry
into a deployable image. `kind` manifests exist and validate as YAML; the live cluster demo itself
hasn't been run yet, blocked earlier by Docker daemon contention during parallel development.

## Monitoring

`init_metrics(app)` wires Prometheus counters and a latency histogram into the Flask app, scraped
and visualized through a Grafana dashboard (request rate, error rate, p95 latency). One alert is
defined, `HighErrorRate`, firing above 5% sustained for five minutes. `check_drift` in
`src/monitoring/monitor.py` runs Evidently's K-S based drift test per column. None of this
auto-triggers retraining; a human or an alert-driven job is what kicks off the Airflow DAG to
re-validate data and re-run training.

## Security and Risk

Four risks identified (full detail in `docs/RISK_ASSESSMENT.md`, `docs/SECURITY.md`), three already
mitigated in code: (1) fairness, `gender`/`SeniorCitizen` flow into training with no fairness check
yet; (2) API abuse, fixed, `/predict` now caps body size and rejects non-JSON content types without
breaking existing tests; (3) credential leakage, mitigated, tokens and GCP auth never live in git,
only in gitignored local config or GitHub secrets with least-privilege IAM; (4) dataset licensing,
low risk, no direct identifiers, standard educational sample.

## Known Limitations

Each trim here was deliberate, to keep every tool real without paying for infrastructure the course
didn't need. Kubeflow runs through the KFP SDK's local execution runtime rather than a real
cluster, same pipeline and compiled IR either way. Airflow is demoed via `airflow dags test`, not a
live webserver. Feast uses a local file/SQLite store with a synthetic timestamp, since the raw CSV
has none. `kfp` is pinned below 2.10 since newer releases need `protobuf>=6.33`, conflicting with
mlflow's `protobuf<6`. The Cloud Run endpoint is unauthenticated for easy grading, and the deployed
model is a baked-in snapshot, so promoting a new version means rebuilding the image.
