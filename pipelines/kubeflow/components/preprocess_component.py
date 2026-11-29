from kfp import dsl
from kfp.dsl import Dataset, Input, Output


# mirrors src.data.ingestion.load_raw_data + src.data.validation.ChurnRecord/validate_schema,
# reimplemented inline since lightweight components can't import the project's src package
@dsl.component(base_image="python:3.11-slim", packages_to_install=["pandas==2.3.3", "pydantic==2.14.4"])
def ingest_and_validate(raw_path: str, valid_data: Output[Dataset]):
    from typing import Literal

    import pandas as pd
    from pydantic import BaseModel, ValidationError

    class ChurnRecord(BaseModel):
        customerID: str
        gender: Literal["Male", "Female"]
        SeniorCitizen: Literal[0, 1]
        Partner: Literal["Yes", "No"]
        Dependents: Literal["Yes", "No"]
        tenure: int
        PhoneService: Literal["Yes", "No"]
        MultipleLines: str
        InternetService: str
        OnlineSecurity: str
        OnlineBackup: str
        DeviceProtection: str
        TechSupport: str
        StreamingTV: str
        StreamingMovies: str
        Contract: str
        PaperlessBilling: Literal["Yes", "No"]
        PaymentMethod: str
        MonthlyCharges: float
        TotalCharges: float
        Churn: Literal["Yes", "No"]

    df = pd.read_csv(raw_path)
    valid_rows = []
    error_count = 0
    for _, row in df.iterrows():
        try:
            valid_rows.append(ChurnRecord(**row.to_dict()).model_dump())
        except ValidationError:
            error_count += 1

    valid_df = pd.DataFrame(valid_rows)
    print(f"ingest_and_validate: {len(valid_df)} valid rows, {error_count} rejected")
    valid_df.to_csv(valid_data.path, index=False)


# mirrors src.features.preprocessing.transform
@dsl.component(base_image="python:3.11-slim", packages_to_install=["pandas==2.3.3"])
def preprocess(valid_data: Input[Dataset], X_out: Output[Dataset], y_out: Output[Dataset]):
    import pandas as pd

    TARGET_COL = "Churn"
    DROP_COLS = ["customerID"]

    df = pd.read_csv(valid_data.path).drop(columns=DROP_COLS)
    y = (df[TARGET_COL] == "Yes").astype(int)
    X = pd.get_dummies(df.drop(columns=[TARGET_COL]), drop_first=True)

    print(f"preprocess: X shape {X.shape}, churn rate {y.mean():.3f}")
    X.to_csv(X_out.path, index=False)
    y.to_csv(y_out.path, index=False, header=["Churn"])
