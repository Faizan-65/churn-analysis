# Churn Prediction MLOps Project — Technical Report

Repo: `Faizan-65/churn-analysis` (public). Dataset: IBM Telco Customer Churn (see `docs/DATASET.md`).

## Architecture Overview

Full diagram and per-decision rationale: `docs/ARCHITECTURE.md`. Summary of the one decision that
shapes everything else: **Airflow, Kubeflow, Feast, Prometheus/Grafana/Evidently, and Kubernetes
scaling all run locally** (Docker Compose + `kind`). Only the Flask API deploys to the cloud
(GCP project `speculo-staging`, Artifact Registry + Cloud Run). The course spec explicitly permits
local infra ("allow selected infrastructure to run locally instead of requiring every component to
remain hosted on AWS/GCP"); this keeps cost and blast radius on a shared company GCP project near
zero while still exercising every required tool for real.

Pipeline, start to finish:

```
raw CSV --dvc push/pull--> DagsHub remote --> Feast (local offline+online store)
  --> Airflow DAG (schedule + schema validation)
  --> Kubeflow pipeline (preprocess -> train -> evaluate, local KFP execution)
  --> MLflow (tracking + registry, self-hosted via Compose)
  --> GitHub Actions CI (lint + test + build) -> CD (GCP deploy)
  --> Flask API in Docker (+ BentoML alternate path) -> Cloud Run, and separately -> kind cluster
  --> Prometheus/Grafana + Evidently -> feeds back into Airflow for retraining
```

## Reproducibility Demonstration

- **Version control:** Git/GitHub for code; DVC + a DagsHub remote for the dataset
  (`data/raw/telco_customer_churn.csv.dvc`, actual bytes never committed to git). Credentials for
  the remote live only in `.dvc/config.local`, which is gitignored — a fresh clone needs its own
  token (`dvc remote modify origin --local password <token>`) before `dvc pull` works.
- **Data validation:** `src/data/validation.py` defines a Pydantic `ChurnRecord` schema and
  `validate_schema(df)`, which quarantines rows that fail type/shape checks rather than silently
  coercing them. On the real dataset this catches exactly 11 of 7,043 rows — all with a blank
  (single-space) `TotalCharges` string instead of a parseable float — confirmed by direct
  inspection of the CSV, not just the Pydantic error count.
- **End-to-end reproduction**, from a clean checkout:
  ```
  git clone https://github.com/Faizan-65/churn-analysis
  cd churn-analysis
  dvc remote modify origin --local user <you> && dvc remote modify origin --local password <token>
  dvc pull
  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
  .venv/bin/pytest                     # 18 passed, 1 skipped (apache-airflow not in main reqs)
  .venv/bin/python src/models/train.py  # trains + logs a run to MLflow
  ```
- **Recovering an earlier code+data version:** `git log` to the commit, `git checkout <sha> --
  data/raw/telco_customer_churn.csv.dvc`, then `dvc checkout` pulls the matching data blob by its
  hash in the `.dvc` pointer — code and data move together because the pointer is versioned in git.

## Experiment Tracking

MLflow is self-hosted via `docker-compose.yml` (`ghcr.io/mlflow/mlflow:v2.17.2`, file-based
backend/artifact store under `./mlruns`, port 5000). `src/models/train.py::run_training` logs, per
run: model type (`RandomForestClassifier`), `n_estimators`, `random_state`, the four evaluation
metrics, the feature column list (`feature_columns.json`, used to align inference inputs), and the
fitted model artifact (`mlflow.sklearn.log_model`, artifact path `model`).

Baseline run (full dataset, 80/20 split, `random_state=42`):

| Metric | Value |
|---|---|
| Accuracy | 0.787 |
| Precision | 0.622 |
| Recall | 0.511 |
| F1 | 0.561 |

This beats the majority-class baseline (predicting "No" for everyone gets ~0.735 accuracy but 0
recall on churners) — `tests/test_model.py` asserts accuracy > 0.75 and f1 > 0.4 specifically to
catch a model that regressed to that baseline. The same metrics were independently reproduced by
the Kubeflow pipeline's component logic (0.7875/0.622/0.511/0.561), confirming the KFP components
faithfully mirror `src/models/train.py` and `evaluate.py` rather than drifting from them.

Model Registry: the Flask API loads the model this way — register a trained run under
`churn-prediction` and promote it to `Production` so `serving/model_loader.py` can resolve it:

```python
import mlflow
from src.models.train import run_training
model, metrics = run_training("data/raw/telco_customer_churn.csv")
run_id = mlflow.last_active_run().info.run_id
mlflow.register_model(f"runs:/{run_id}/model", "churn-prediction")
from mlflow.tracking import MlflowClient
MlflowClient().transition_model_version_stage(name="churn-prediction", version=1, stage="Production")
```

## CI/CD Evidence

`.github/workflows/ci.yml` (push/PR to any branch): install deps, `ruff check .`, `pytest`, then
`docker build -f docker/Dockerfile.api`. Any failing step blocks the rest — this is the "quality
gate failure prevents deployment" requirement.

`.github/workflows/deploy.yml` (push to `main`): re-runs the lint+test gate, then on success
authenticates to GCP via Workload Identity Federation and deploys to Cloud Run. Required repo
secrets (names only, no values committed): `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`,
`GCP_PROJECT_ID`.

**Open gap, not yet fixed:** `ci.yml` has no `dvc pull` step. `tests/test_data.py` and
`tests/test_model.py` both read `data/raw/telco_customer_churn.csv` directly, which only exists
locally via DVC — a GitHub Actions runner has neither the file nor DVC credentials, so `pytest`
will fail in CI as written today. Fix: add a `dvc pull` step authenticated via a `DAGSHUB_TOKEN`
(or equivalent) repo secret before the `pytest` step.

## Deployment Evidence

**Live, deployed, and verified.** Image built and pushed via Cloud Build (local `docker push`
through Docker Desktop's internal proxy repeatedly failed on one layer — `gcloud builds submit`
with `docker/cloudbuild.yaml` builds and pushes from inside GCP, sidestepping that entirely).
`.gcloudignore` whitelists `mlflow.db`/`mlruns/` so Cloud Build's uploaded source actually includes
the baked-in model despite both being gitignored for git purposes.

- **Artifact Registry:** `us-central1-docker.pkg.dev/speculo-staging/churn-api-repo/churn-api:v1`
  (digest `sha256:7a1e8c052e134bb145cbf57e52d5121923b2bbd6981de696ddcba8627c5d94b4`)
- **Cloud Run:** service `churn-api`, region `us-central1`, revision `churn-api-00003-bsk`,
  1 vCPU / 512Mi, `min-instances=0` (scales to zero when idle — cost control), unauthenticated
  (public demo endpoint; see Known Limitations)
- **Service URL:** `https://churn-api-70707136872.us-central1.run.app`

Real verification against the live URL:

```
curl https://churn-api-70707136872.us-central1.run.app/health
# {"status":"ok"}

curl https://churn-api-70707136872.us-central1.run.app/model-info
# {"is_stub":false,"version":"churn-prediction:Production"}

curl -X POST https://churn-api-70707136872.us-central1.run.app/predict \
  -H "Content-Type: application/json" -d '{"gender":"Female", ... "TotalCharges":29.85}'
# {"model_version":"churn-prediction:Production","prediction":0}

curl -X POST https://churn-api-70707136872.us-central1.run.app/predict   # no body
# HTTP 400 {"error":"invalid or missing JSON body"}
```

A real bug was caught and fixed getting here: the MLflow Model Registry's `model_versions` table
has both a `source` and a separate `storage_location` column; only updating `source` to a
container-relative path left `storage_location` pointing at the training machine's absolute host
path, so the container silently fell back to the stub model with no visible error. Both columns
need rewriting before baking a locally-trained registry into an image.

Local container evidence (pre-deployment) is in `docker/README.md`: both `docker/Dockerfile.api`
(Flask, gunicorn, non-root `appuser`) and `docker/Dockerfile.ml` (BentoML) were built and run
locally with real `curl` transcripts before the Cloud Run deployment above.

Kubernetes (`kind`, local): manifests (`k8s/api-deployment.yaml`, `k8s/api-service.yaml`) are
written and YAML-valid, but the live `kind` demo (cluster create, scale, pod-kill-and-recreate)
has not actually been run yet — it was blocked by Docker daemon contention during parallel
development (see Known Limitations). Re-running it is a mechanical follow-up, not a design change.

## Monitoring Evidence

- **Operational metrics:** `src/monitoring/metrics.py` (`init_metrics(app)`, wired into
  `src/serving/app.py`) exposes request count, error count, and request-latency histograms on
  `/metrics`. Prometheus (`monitoring/prometheus.yml`) scrapes it; Grafana auto-provisions a
  "Churn API" dashboard (request rate, error rate, p95 latency) from
  `monitoring/grafana/provisioning/`.
- **Alert:** `HighErrorRate` — error rate over 5% sustained for 5 minutes (defined in
  `monitoring/README.md`, loadable as a Prometheus rule file).
- **Drift detection:** `src/monitoring/monitor.py::check_drift(reference_df, current_df, columns)`
  uses Evidently's `ValueDrift` metric (K-S test) per column, returning a bool per column.
  `log_prediction` logs structured request/prediction pairs with sensitive keys redacted.
- **Retraining handoff:** this module only detects and reports; an on-call engineer or an
  alert-driven job uses a fired alert or a `check_drift(...) == True` result to trigger the
  Airflow DAG (`pipelines/airflow/dags/ml_orchestrator_dag.py`), which re-validates data and
  re-triggers the Kubeflow training pipeline.

## Security & Risk Assessment

Full writeups: `docs/RISK_ASSESSMENT.md`, `docs/SECURITY.md`. Four risks identified, three with
mitigations already applied in code (not just documented):

1. **Fairness** — `gender`/`SeniorCitizen` flow into training features with no current fairness
   check. Mitigation documented (drop or audit per-cohort); not yet applied in code.
2. **API abuse** — applied: `/predict` now caps body size at 1MB (413) and rejects non-JSON
   content types (415), verified by `tests/test_api.py` without changing the route's existing
   400-on-missing-body contract.
3. **Credential leakage** — DagsHub token stays in gitignored `.dvc/config.local`; GCP auth is
   GitHub Actions secrets / Workload Identity Federation only, never inlined. Least-privilege IAM
   for the CI/CD deploy service account is documented (`artifactregistry.writer`, `run.developer`,
   scoped `iam.serviceAccountUser`).
4. **Dataset licensing** — confirmed low risk: no direct identifiers, standard educational sample
   dataset (`docs/DATASET.md`).

## Known Limitations / Scope Trims

Built to demonstrate every required tool working for real, deliberately trimmed to avoid
unjustified infra cost/complexity for a course project:

- **Kubeflow** runs via the KFP SDK's local execution runtime (`kfp.local.SubprocessRunner`), not
  a real Kubeflow Pipelines cluster — same pipeline definition and compiled IR a real cluster would
  run, only the execution backend differs (swap is a 2-line change, documented in
  `pipelines/kubeflow/README.md`).
- **Airflow** is demoed via `airflow dags test`, not a live webserver+scheduler; metadata DB is
  SQLite (single-task execution only, acceptable since `dags test` doesn't exercise the configured
  `LocalExecutor`'s concurrency anyway).
- **Feast** uses a local file offline store and SQLite online store, with a synthetic
  `event_timestamp` stamped at materialization time (the raw CSV has no real timestamp) — no real
  point-in-time correctness guarantee, acceptable for course scope.
- **`kind` Kubernetes demo** has only been YAML-validated, not actually run — blocked by Docker
  daemon contention (another lane's concurrent `docker build` had the daemon holding ~33GB of
  images / ~27GB of build cache) during parallel development. Manifests need no changes; the
  cluster-create-through-pod-restart demo just needs to actually be executed once.
- **CI's `pytest` step will fail on a clean runner** until a `dvc pull` step (with a credentialed
  secret) is added — see CI/CD Evidence above.
- **kfp pinned to `<2.10`** (not the newest 2.18.x) — newer `kfp` requires `protobuf>=6.33`, which
  conflicts with `mlflow==2.17.2`'s `protobuf<6` requirement; `kfp==2.9.0` resolves cleanly
  alongside mlflow and its local-execution API is unchanged for this project's needs.
- **Cloud Run endpoint is unauthenticated** (`--allow-unauthenticated`) for easy grading/demo access
  (curl from anywhere, no token juggling). Fine for a stateless, non-sensitive churn-probability
  demo; a real deployment would put IAM auth or an API gateway in front of it.
- **One Docker image, one `requirements.txt`**: `docker/Dockerfile.api` installs the full project
  dependency set (Feast, kfp, BentoML, Evidently, etc.), not just what the Flask API needs (flask,
  scikit-learn, pandas, pydantic, mlflow, gunicorn). This bloats the image and Cloud Build install
  time. Splitting into per-service requirement files is the correct fix, not done here for time.
- **The deployed model is a single baked-in snapshot** (MLflow registry SQLite + artifacts copied
  into the image at build time), not loaded from a live, shared MLflow server — consistent with the
  "only the Flask API leaves local infra" decision, but it means promoting a new model version
  today requires retraining, re-registering, and rebuilding the image, not just a registry update.

## Individual Contribution Statement

_TODO (human team to fill in): list each team member's name and specific contributions._
