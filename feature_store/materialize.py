import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from feast import FeatureStore

REPO_ROOT = Path(__file__).resolve().parent.parent
FEATURE_REPO = Path(__file__).resolve().parent / "feature_repo"
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(FEATURE_REPO))

from src.data.ingestion import load_raw_data
from src.data.validation import validate_schema
from entities import customer
from feature_views import churn_features_view

FEATURE_COLUMNS = ["customerID", "tenure", "MonthlyCharges", "TotalCharges", "Contract", "InternetService"]
PARQUET_PATH = FEATURE_REPO / "data" / "churn_features.parquet"
RAW_PATH = REPO_ROOT / "data" / "raw" / "telco_customer_churn.csv"


def build_feature_df(raw_path=str(RAW_PATH)):
    df = load_raw_data(raw_path)
    valid_df, _ = validate_schema(df)
    features = valid_df[FEATURE_COLUMNS].copy()
    features["event_timestamp"] = pd.Timestamp.now(tz="UTC")  # raw data has no real timestamp, see README
    return features


def materialize(raw_path=str(RAW_PATH)):
    features = build_feature_df(raw_path)
    features.to_parquet(PARQUET_PATH)
    store = FeatureStore(repo_path=str(FEATURE_REPO))
    store.apply([customer, churn_features_view])
    store.materialize_incremental(end_date=datetime.now(timezone.utc))
    return store


if __name__ == "__main__":
    materialize()
