import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "feature_store"))

from materialize import FEATURE_COLUMNS, build_feature_df, materialize


def test_feature_df_schema():
    features = build_feature_df()
    assert "event_timestamp" in features.columns
    assert all(col in features.columns for col in FEATURE_COLUMNS)
    assert not features[FEATURE_COLUMNS + ["event_timestamp"]].isnull().any().any()


def test_materialize_and_online_lookup():
    store = materialize()
    sample_id = build_feature_df()["customerID"].iloc[0]
    response = store.get_online_features(
        features=["churn_features:tenure", "churn_features:MonthlyCharges"],
        entity_rows=[{"customerID": sample_id}],
    ).to_dict()
    assert response["tenure"][0] is not None
    assert response["MonthlyCharges"][0] is not None
