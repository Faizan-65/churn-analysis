# Airflow orchestration

`dags/ml_orchestrator_dag.py` runs three tasks weekly (`@weekly` schedule, automated):

1. `load_data` — calls `src.data.ingestion.load_raw_data` on `data/raw/telco_customer_churn.csv`.
2. `validate_data` — calls `src.data.validation.validate_schema`; fails the task (triggering Airflow's retries) if the invalid-row rate exceeds 5%.
3. `trigger_kubeflow_pipeline` — shells out to `kfp run create --package-file pipelines/kubeflow/compiled_pipeline.yaml ...`.

Each task has `retries=2` and `retry_delay=timedelta(minutes=2)`, configured via `default_args`. Task logs go through standard Airflow task logging (`logging.getLogger(__name__)`), visible in `docker compose logs airflow` or the Airflow UI.

**Integration point (manual approval gate):** `pipelines/kubeflow/compiled_pipeline.yaml` is produced by a separate Kubeflow pipeline track. If that file isn't present yet, or the `kfp` CLI/cluster isn't available, `trigger_kubeflow_pipeline` logs a warning and skips (`AirflowSkipException`) instead of failing the DAG, so the ingestion+validation half can still be demoed end to end. Once that file exists and a local `kind` cluster is reachable, the task will actually submit the run.

## Scope trim

This project deliberately does not run a long-lived Airflow webserver+scheduler. The `airflow` service in `docker-compose.yml` uses the lightest viable setup for a course demo: `LocalExecutor` configured but SQLite as the metadata DB (SQLite only reliably supports single-task-at-a-time execution; that's fine here because `airflow dags test` runs tasks directly in-process rather than through the executor, so it never actually exercises LocalExecutor's concurrency). No webserver/UI is started.

## Demo

```
docker compose run --rm airflow
```

This installs `pandas`/`pydantic` (not in the base Airflow image), initializes the SQLite metadata DB, and runs `airflow dags test ml_orchestrator_dag 2024-01-01`, printing each task's logs to stdout.

Without Docker, from a venv with `apache-airflow==2.10.4` and this repo's `requirements.txt` installed:

```
airflow dags test ml_orchestrator_dag 2024-01-01
```

(run from the repo root, with `pipelines/airflow/dags` on `AIRFLOW__CORE__DAGS_FOLDER` or symlinked into your `AIRFLOW_HOME/dags`).

## Tests

`tests/test_airflow_dag.py` imports the DAG module directly (via `importlib`, no running Airflow instance needed) and asserts the three task ids exist, dependencies are correct, retries are set, and the DAG has no cycles.

`apache-airflow` is **not** added to the top-level `requirements.txt` — the Flask API and training pipeline never import it, and it's a heavy dependency. It's only needed to (a) run the DAG inside the `airflow` container (handled by that image) and (b) run `tests/test_airflow_dag.py`, for which it should be installed in a separate local venv.
