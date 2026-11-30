# Churn Prediction MLOps Project: Technical Report

Repo: `Faizan-65/churn-analysis` (public). Dataset: IBM Telco Customer Churn, see `docs/DATASET.md`
for the licensing note.

**Team:** Faizan Aslam, Sami Ur Rehman, Faizan Atif.

## Architecture Overview

The full diagram is in `docs/ARCHITECTURE.md`. The short version is that one decision shapes
almost everything else in this project: Airflow, Kubeflow, Feast, Prometheus, Grafana, Evidently,
and the Kubernetes scaling demo all run locally, through Docker Compose and `kind`. Only the Flask
API actually leaves the laptop and goes to the cloud, deployed on GCP in the `speculo-staging`
project through Artifact Registry and Cloud Run.

We made that call early and stuck with it. The course spec allows infrastructure to run locally
instead of forcing everything onto a hosted cluster, and there was no good reason to spend real
money (or risk on a shared company GCP project) standing up a full Kubeflow Pipelines install or a
production-grade Airflow deployment just to tick a box. Every tool still runs for real and produces
real evidence. It just doesn't all live in the cloud at once.

Roughly, data moves like this:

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

Code lives in Git on GitHub as usual. The dataset is a different story: it's tracked with DVC
against a DagsHub remote, and the actual CSV bytes are never committed to git at all, only a small
`.dvc` pointer file (`data/raw/telco_customer_churn.csv.dvc`). Credentials for that remote sit in
`.dvc/config.local`, which is gitignored on purpose, so anyone cloning the repo fresh needs to run
`dvc remote modify origin --local password <token>` with their own token before `dvc pull` will
actually fetch anything.

Data validation is handled by a Pydantic schema in `src/data/validation.py`. The `ChurnRecord`
model and its `validate_schema(df)` function quarantine rows that fail type or shape checks instead
of quietly coercing them into something that looks fine. Run against the real dataset, this catches
exactly 11 rows out of 7,043, all of them sharing the same problem: a blank, single-space string
sitting where `TotalCharges` should have a parseable number. We checked this by hand against the
raw CSV, not just by trusting the error count Pydantic reported.

Reproducing the whole thing from a clean checkout looks like this:

```
git clone https://github.com/Faizan-65/churn-analysis
cd churn-analysis
dvc remote modify origin --local user <you> && dvc remote modify origin --local password <token>
dvc pull
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest                     # 18 passed, 1 skipped (apache-airflow not in main reqs)
.venv/bin/python src/models/train.py  # trains + logs a run to MLflow
```

Recovering an older code and data pair works the way DVC is supposed to work: check out the commit
you want, `git checkout <sha> -- data/raw/telco_customer_churn.csv.dvc`, then run `dvc checkout`,
and it pulls the matching blob by the hash recorded in that pointer file. Code and data stay in
lockstep because the pointer travels with the commit.

## Experiment Tracking

MLflow runs self-hosted, through `docker-compose.yml`, using the official
`ghcr.io/mlflow/mlflow:v2.17.2` image with a file-based backend and artifact store under
`./mlruns` on port 5000. Every call to `run_training` in `src/models/train.py` logs the model type,
`n_estimators`, `random_state`, all four evaluation metrics, the exact list of feature columns used
(so inference later can line itself up correctly), and the fitted model itself.

Here's the baseline, trained on the full dataset with an 80/20 split and `random_state=42`:

| Metric | Value |
|---|---|
| Accuracy | 0.787 |
| Precision | 0.622 |
| Recall | 0.511 |
| F1 | 0.561 |

That's meaningfully better than just guessing "No" for every customer, which gets you about 0.735
accuracy for free but zero recall on anyone who actually churns. `tests/test_model.py` checks for
exactly this failure mode: accuracy above 0.75 and F1 above 0.4, specifically so a model that
collapses back to the majority-class baseline can't sneak through as "passing." As a sanity check,
the Kubeflow pipeline's own training component reproduced almost identical numbers independently
(0.7875 / 0.622 / 0.511 / 0.561), which is a reasonable sign that it mirrors the real training code
rather than drifting off on its own.

Getting a model into the registry, so the Flask API can actually find and load it, looks like this:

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

`.github/workflows/ci.yml` runs on every push and pull request. It installs dependencies, runs
`ruff check .`, runs `pytest`, and then builds the Docker image from `docker/Dockerfile.api`. If
any of those steps fail, the rest don't run. That's the quality gate the spec asks for.

`.github/workflows/deploy.yml` fires on pushes to `main`. It re-runs the same lint and test gate
first, and only if that passes does it authenticate to GCP through Workload Identity Federation and
deploy to Cloud Run. The secrets it needs (names only, no values ever committed) are
`GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`, and `GCP_PROJECT_ID`.

One honest gap here: `ci.yml` doesn't run `dvc pull` anywhere. `tests/test_data.py` and
`tests/test_model.py` both read the raw CSV directly, and that file only exists locally through
DVC. A GitHub Actions runner starts with neither the file nor the credentials to fetch it, so as
written today, `pytest` would fail there. The fix is straightforward, a `dvc pull` step
authenticated with a `DAGSHUB_TOKEN` secret before the test step runs, it just hasn't been added
yet.

## Deployment Evidence

This part is live, not theoretical. We hit a real snag getting there worth describing: pushing the
built image straight from a local `docker push` kept failing on the same layer, over and over,
through what turned out to be Docker Desktop's internal proxy on this machine. Rather than keep
fighting it, we switched to `gcloud builds submit` with `docker/cloudbuild.yaml`, which builds and
pushes from inside GCP and sidesteps the local network entirely. A `.gcloudignore` file had to be
added too, since by default Cloud Build respects `.gitignore`, and `mlflow.db` plus `mlruns/` are
both gitignored even though the deployed image needs them baked in.

What's actually running:

- **Artifact Registry:** `us-central1-docker.pkg.dev/speculo-staging/churn-api-repo/churn-api:v1`,
  digest `sha256:7a1e8c052e134bb145cbf57e52d5121923b2bbd6981de696ddcba8627c5d94b4`.
- **Cloud Run:** service `churn-api` in `us-central1`, revision `churn-api-00003-bsk`, 1 vCPU,
  512Mi of memory, scales to zero when idle so it isn't costing anything between demos. Currently
  unauthenticated for easy grading (see the limitations section below for why that's a tradeoff,
  not an oversight).
- **Service URL:** `https://churn-api-70707136872.us-central1.run.app`

Checked against the live URL, not a local copy:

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

There's a genuine bug story behind that `is_stub: false`. MLflow's model registry keeps two
separate columns for where a model version lives, `source` and `storage_location`. We only updated
`source` at first, pointing it at a container-relative path, and left `storage_location` still
holding the absolute path from the machine where training happened. The container didn't error. It
just quietly fell back to a stub model and returned `null` for every prediction, which is a much
scarier failure mode than a crash would have been. Both columns need rewriting before a
locally-trained registry can be baked into an image that runs somewhere else.

Local container evidence from before this deployment, both `docker/Dockerfile.api` (Flask behind
gunicorn, running as a non-root user) and `docker/Dockerfile.ml` (the BentoML path), is written up
with real `curl` transcripts in `docker/README.md`.

As for Kubernetes: the `kind` manifests (`k8s/api-deployment.yaml`, `k8s/api-service.yaml`) exist
and are valid YAML, but the live demo, creating the cluster, scaling it, killing a pod and watching
it come back, hasn't actually been run yet. It got blocked earlier by Docker daemon contention from
another part of this build running in parallel. Nothing about the manifests needs to change; it
just needs someone to actually run it once.

## Monitoring Evidence

`src/monitoring/metrics.py` wires Prometheus instrumentation into the Flask app through a single
`init_metrics(app)` call, exposing request counts, error counts, and request latency on `/metrics`.
Prometheus scrapes that endpoint using `monitoring/prometheus.yml`, and Grafana auto-provisions a
dashboard from `monitoring/grafana/provisioning/` showing request rate, error rate, and p95
latency.

One alert is defined: `HighErrorRate`, which fires when the error rate stays above 5% for five
minutes straight. It's written up as a loadable Prometheus rule in `monitoring/README.md`.

Drift detection lives in `src/monitoring/monitor.py`. `check_drift` runs Evidently's `ValueDrift`
metric, essentially a Kolmogorov-Smirnov test, against reference and current data for a given set
of columns, and returns a simple bool per column. `log_prediction` logs each request and prediction
pair, with anything that looks like a sensitive field redacted before it hits the logs.

None of this triggers retraining automatically, and that's deliberate. The module detects and
reports; a human, or a separate alert-driven job watching for a fired alert or a drift flag, is
what actually kicks off the Airflow DAG in `pipelines/airflow/dags/ml_orchestrator_dag.py`, which
re-validates the data and re-runs the Kubeflow training pipeline.

## Security and Risk Assessment

The full writeups are in `docs/RISK_ASSESSMENT.md` and `docs/SECURITY.md`. Four risks came out of
that process, and three already have mitigations in the actual code, not just in a document
somewhere.

1. Fairness. `gender` and `SeniorCitizen` both flow into the training features right now with no
   fairness check sitting on top of them. We've documented the fix (drop them, or at least audit
   predictions per cohort) but haven't applied it in code yet.
2. API abuse. This one's actually fixed: `/predict` now rejects bodies over 1MB with a 413 and
   rejects non-JSON content types with a 415, and `tests/test_api.py` confirms the existing
   400-on-missing-body behavior still works exactly as before.
3. Credential leakage. The DagsHub token never leaves `.dvc/config.local`, which is gitignored.
   GCP authentication goes through GitHub Actions secrets and Workload Identity Federation, nothing
   inline, ever. The service account the deploy workflow will eventually use is scoped to exactly
   `artifactregistry.writer` and `run.developer`, plus a narrow `iam.serviceAccountUser` grant.
4. Dataset licensing. Checked and low risk: no direct identifiers in the Telco dataset, and it's a
   standard, widely used educational sample (see `docs/DATASET.md`).

## Known Limitations and Scope Trims

Everything below was a deliberate choice, not something we ran out of time to fix properly (well,
mostly). The goal throughout was to make every required tool do something real, without paying for
infrastructure the course didn't actually need.

Kubeflow runs through the KFP SDK's local execution runtime rather than a real Kubeflow Pipelines
cluster. It's the same pipeline definition and the same compiled IR a real cluster would run; only
the execution backend is different, and swapping it is a two-line change documented in
`pipelines/kubeflow/README.md`.

Airflow gets demoed through `airflow dags test` instead of a long-running webserver and scheduler,
with a SQLite metadata database behind it. Since `dags test` never exercises the configured
executor's concurrency anyway, this doesn't lose much.

Feast uses a local file offline store and a SQLite online store, and stamps a synthetic
`event_timestamp` at materialization time because the raw CSV has no real timestamp column to
begin with. There's no point-in-time correctness guarantee here, which would matter a lot in
production and doesn't matter much for a course project.

The `kind` Kubernetes demo has only been validated as YAML so far, not actually executed, for the
reason described above (Docker daemon contention from parallel work). The CI pipeline will fail its
`pytest` step on a genuinely clean runner until a `dvc pull` step with a credentialed secret gets
added.

`kfp` is pinned below 2.10 rather than the newer 2.18.x line, because newer releases require
`protobuf>=6.33`, which directly conflicts with `mlflow==2.17.2`'s requirement for `protobuf<6`.
`kfp==2.9.0` resolves cleanly next to mlflow, and its local-execution API hasn't changed in any way
that matters here.

The Cloud Run endpoint is unauthenticated. That's a real tradeoff, not an oversight: it makes
grading and demoing trivial (anyone can curl it, no token wrangling), and the service itself
doesn't expose anything sensitive, just a churn probability for a public sample dataset. A real
production deployment would sit this behind IAM or an API gateway instead.

There's also only one `requirements.txt`, and `docker/Dockerfile.api` installs all of it, Feast,
kfp, BentoML, Evidently, everything, even though the Flask API itself only needs Flask, scikit-learn,
pandas, pydantic, mlflow, and gunicorn. That bloats the image and slows down every Cloud Build run.
Splitting requirements per service is the right long-term fix. We didn't get to it here.

Finally, the model currently deployed is a single snapshot baked into the image at build time (the
MLflow registry's SQLite file plus its artifacts, copied in during the Docker build), not something
loaded from a live shared MLflow server. That's consistent with keeping everything but the API out
of the cloud, but it does mean promoting a new model version today means retraining, re-registering,
and rebuilding the image rather than just flipping a flag in a registry somewhere.
