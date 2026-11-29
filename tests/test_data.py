from src.data.ingestion import load_raw_data
from src.data.validation import validate_schema

RAW_PATH = "data/raw/telco_customer_churn.csv"


def test_load_raw_data():
    df = load_raw_data(RAW_PATH)
    assert df.shape == (7043, 21)


def test_validate_schema_catches_blank_total_charges():
    df = load_raw_data(RAW_PATH)
    _, errors = validate_schema(df)
    assert len(errors) == 11
    assert all("TotalCharges" in str(e["errors"]) for e in errors)


def test_validate_schema_keeps_valid_rows():
    df = load_raw_data(RAW_PATH)
    valid_df, errors = validate_schema(df)
    assert len(valid_df) + len(errors) == len(df)
