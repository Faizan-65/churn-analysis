from datetime import timedelta

from feast import FeatureView, Field, FileSource
from feast.types import Float32, Int64, String

from entities import customer

churn_features_source = FileSource(
    name="churn_features_source",
    path="data/churn_features.parquet",
    timestamp_field="event_timestamp",
)

churn_features_view = FeatureView(
    name="churn_features",
    entities=[customer],
    ttl=timedelta(days=36500),
    schema=[
        Field(name="tenure", dtype=Int64),
        Field(name="MonthlyCharges", dtype=Float32),
        Field(name="TotalCharges", dtype=Float32),
        Field(name="Contract", dtype=String),
        Field(name="InternetService", dtype=String),
    ],
    source=churn_features_source,
)
