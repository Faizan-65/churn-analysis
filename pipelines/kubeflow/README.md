# Kubeflow Pipeline (KFP SDK v2)

Defines the churn training workflow as a KFP v2 pipeline: `ingest_and_validate -> preprocess -> train -> evaluate`.

## Scope trim (deliberate)

Per the architecture decision, Kubeflow runs locally for this course project, and a full Kubeflow Pipelines
cluster (Kubernetes + Istio/Dex + many pods) is genuinely not justified for a laptop demo. Instead this uses
**KFP SDK v2's local execution runtime** (`kfp.local`), which runs each compiled component as a real
subprocess and executes the actual compiled pipeline graph end to end, without a KFP backend, API server,
or container orchestrator. The pipeline definition and compiled IR are identical to what a real cluster
would run — only the execution backend differs.

To point this at a real cluster later, replace `run_local.py`'s `kfp.local.init(...)` + direct call with:

```python
import kfp
client = kfp.Client(host="https://<your-kfp-endpoint>")
client.create_run_from_pipeline_package("compiled_pipeline.yaml", arguments={"raw_path": "..."})
```

No changes to `pipeline_definition.py` or the components are needed for that switch.

## Layout

- `components/preprocess_component.py` — `ingest_and_validate` (mirrors `src.data.ingestion` + `src.data.validation`) and `preprocess` (mirrors `src.features.preprocessing.transform`)
- `components/train_component.py` — `train` (mirrors `src.models.train.train`, plus the 80/20 split `run_training` does)
- `components/evaluate_component.py` — `evaluate` (mirrors `src.models.evaluate.evaluate`), raises if accuracy < 0.7 so a bad model fails the pipeline run instead of silently "passing"
- `pipeline_definition.py` — wires the components with `@dsl.pipeline`, compiles to `compiled_pipeline.yaml`
- `run_local.py` — runs the compiled pipeline end to end via `kfp.local.SubprocessRunner()` against the real CSV
- `compiled_pipeline.yaml` — committed IR output; **the Airflow DAG integration point reads this exact path**
- `demo_output.txt` — captured stdout from a real `run_local.py` execution

KFP lightweight components (`@dsl.component`) are self-contained: only the function's own source is
serialized into the component, so they can't `import src.*`. Each component reimplements the matching
`src` module's logic inline using the same libraries (pandas/pydantic/scikit-learn) — the docstring-less
comments in each file point at the `src` module it mirrors.

## Why components aren't literally wrapping `src`

Lightweight components ship only the decorated function's source text to the executor; a real cluster run
pulls `base_image` (`python:3.11-slim`) fresh and `pip install`s `packages_to_install` — it has no access to
this repo's `src/` package. Making `src` importable in-container would require a custom Docker image (a
`containerComponent` built from this repo), which is extra infra not justified for the current setup. The
logic is intentionally identical to `src`, just copied in rather than imported.

## How data flows

Each component's non-scalar inputs/outputs are KFP `Dataset`/`Model`/`Metrics` artifacts — files written to
`artifact.path` by the producing task and read back by the consuming task from `artifact.path`:

1. `ingest_and_validate(raw_path: str) -> valid_data: Dataset` (validated rows as CSV)
2. `preprocess(valid_data) -> X_out: Dataset, y_out: Dataset`
3. `train(X_out, y_out) -> model: Model, X_test_out: Dataset, y_test_out: Dataset` (does its own 80/20 split, `random_state=42`, matching `run_training`)
4. `evaluate(model, X_test_out, y_test_out) -> metrics: Metrics`, raising if `accuracy < 0.7`

## Running it

```
pip install -r requirements.txt
python pipelines/kubeflow/pipeline_definition.py   # compiles compiled_pipeline.yaml
python pipelines/kubeflow/run_local.py             # actually executes it end to end
```

`run_local.py` points at `data/raw/telco_customer_churn.csv` (the DVC-tracked dataset, must be present
locally — `dvc pull`). Each stage's `SubprocessRunner` execution reinstalls `packages_to_install` into a
fresh ephemeral venv, so a full run takes a few minutes; this is the SDK's default local-execution behavior,
not something this project configures.

`kfp` pulls in a fairly heavy dependency tree (kubernetes client, google-cloud-storage, etc.) unrelated to
the Flask serving API. It's added to the project's single top-level `requirements.txt` anyway, so that a
plain `pip install -r requirements.txt && pytest` keeps working without a second install step for
`tests/test_kubeflow_pipeline.py`.

## Tests

`tests/test_kubeflow_pipeline.py` compiles the pipeline and checks the IR YAML contains the expected
component names, and unit-tests the `evaluate` component's threshold logic directly (via `.python_func`)
without spinning up subprocesses.
