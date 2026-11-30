import os

import mlflow
import mlflow.sklearn
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

from src.data.ingestion import load_raw_data
from src.data.validation import validate_schema
from src.features.preprocessing import transform
from src.models.evaluate import evaluate


def train(X: pd.DataFrame, y: pd.Series) -> RandomForestClassifier:
    model = RandomForestClassifier(random_state=42)
    model.fit(X, y)
    return model


def run_training(raw_path: str, tracking_uri: str | None = None):
    mlflow.set_tracking_uri(
        tracking_uri or os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db")
    )
    mlflow.set_experiment("churn-prediction")

    df = load_raw_data(raw_path)
    valid_df, _ = validate_schema(df)
    X, y = transform(valid_df)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    with mlflow.start_run():
        model = train(X_train, y_train)
        metrics = evaluate(model, X_test, y_test)
        mlflow.log_param("model_type", "RandomForestClassifier")
        mlflow.log_param("n_estimators", model.n_estimators)
        mlflow.log_param("random_state", model.random_state)
        mlflow.log_metrics(metrics)
        mlflow.sklearn.log_model(model, "model")
        mlflow.log_dict({"columns": list(X.columns)}, "feature_columns.json")

    return model, metrics


if __name__ == "__main__":
    _, metrics = run_training("data/raw/telco_customer_churn.csv")
    print(metrics)
