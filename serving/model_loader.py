import os

import mlflow.sklearn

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
