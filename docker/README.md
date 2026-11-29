# Containerized serving

## Flask API (`docker/Dockerfile.api`)

Build and run:

```
$ docker build -f docker/Dockerfile.api -t churn-api:local .
$ docker run -d --name churn-api-demo -p 5050:5000 churn-api:local
```

Transcript:

```
$ curl http://localhost:5050/health
{"status":"ok"}

$ curl http://localhost:5050/model-info
{"version":"v0.0.0-unset"}

$ curl -X POST http://localhost:5050/predict -H 'Content-Type: application/json' \
    -d '{"tenure": 12, "monthly_charges": 70.5, "contract": "Month-to-month"}'
{"model_version":"v0.0.0-unset","prediction":null}

$ curl -X POST http://localhost:5050/predict
{"error":"invalid or missing JSON body"}   # HTTP 400
```

`docker exec churn-api-demo whoami` → `appuser` (non-root).

## BentoML service (`docker/Dockerfile.ml`)

Same base image/deps as the API; runs `bentoml serve serving.bentoml_service:ChurnService`
instead of gunicorn. Chosen over a separate `bentoml build`/`bentoml bento` packaging flow
since the service has no real model artifact bundled yet (see below).

```
$ docker build -f docker/Dockerfile.ml -t churn-bento:local .
$ docker run -d --name churn-bento-demo -p 3002:3000 churn-bento:local
$ curl -X POST http://localhost:3002/health
{"status": "ok"}
$ curl -X POST http://localhost:3002/predict -H 'Content-Type: application/json' \
    -d '{"data": {"tenure": 12}}'
{"prediction": null, "stub": true}
```

BentoML `@bentoml.api` endpoints are POST-only by default, including `/health`.

`stub: true` means no model is registered in the MLflow Model Registry under
`churn-prediction` yet, so `serving/model_loader.py` fell back to a dummy model.

## Registering a real model

`run_training()` in `src/models/train.py` already logs the trained model to MLflow
under artifact path `model`. To make it servable by `model_loader.py`, register it:

```python
import mlflow
from src.models.train import run_training

model, metrics = run_training("data/raw/telco_customer_churn.csv")
run_id = mlflow.last_active_run().info.run_id
mlflow.register_model(f"runs:/{run_id}/model", "churn-prediction")

# promote it to the stage model_loader.py looks for by default
from mlflow.tracking import MlflowClient
MlflowClient().transition_model_version_stage(name="churn-prediction", version=1, stage="Production")
```

Once registered, `load_model()` returns the real model instead of the stub
(set `MLFLOW_TRACKING_URI` to wherever that registry actually lives).

## Known issue: docker-compose port conflict

`docker-compose.yml`'s `mlflow` service already binds host port 5000, and the task
spec asked for the `api` service on `5000:5000` too. Running `docker-compose up`
with both as specified will fail with "port is already allocated". Change `api`'s
host port (e.g. `5001:5000`) if you need both running via compose at once; it
doesn't affect `api` reaching `mlflow` internally (that's via the `mlflow` service
name on the compose network, not the host port).
