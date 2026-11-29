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


def run_training(raw_path: str):
    df = load_raw_data(raw_path)
    valid_df, _ = validate_schema(df)
    X, y = transform(valid_df)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    model = train(X_train, y_train)
    metrics = evaluate(model, X_test, y_test)
    return model, metrics


if __name__ == "__main__":
    _, metrics = run_training("data/raw/telco_customer_churn.csv")
    print(metrics)
