import os

import mlflow.artifacts
import mlflow.sklearn
from mlflow.tracking import MlflowClient

MODEL_NAME = os.environ.get("MLFLOW_MODEL_NAME", "churn-prediction")
MODEL_STAGE = os.environ.get("MLFLOW_MODEL_STAGE", "Production")


class StubModel:
    """returned when no registered model is found, so the service is still runnable for demos"""

    is_stub = True

    def predict(self, X):
        return [None] * len(X)


def load_model(name: str = MODEL_NAME, stage: str = MODEL_STAGE):
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    try:
        model = mlflow.sklearn.load_model(f"models:/{name}/{stage}")
        model.is_stub = False
        return model
    except Exception:
        return StubModel()


def load_feature_columns(name: str = MODEL_NAME, stage: str = MODEL_STAGE) -> list[str] | None:
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    try:
        client = MlflowClient()
        version = client.get_latest_versions(name, stages=[stage])[0]
        data = mlflow.artifacts.load_dict(f"runs:/{version.run_id}/feature_columns.json")
        return data["columns"]
    except Exception:
        return None
