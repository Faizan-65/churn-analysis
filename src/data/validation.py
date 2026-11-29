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


def validate_schema(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    valid_rows = []
    errors = []
    for idx, row in df.iterrows():
        try:
            record = ChurnRecord(**row.to_dict())
            valid_rows.append(record.model_dump())
        except ValidationError as exc:
            errors.append({"index": idx, "errors": exc.errors()})
    return pd.DataFrame(valid_rows), errors
