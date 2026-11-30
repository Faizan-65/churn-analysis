import pandas as pd

TARGET_COL = "Churn"
DROP_COLS = ["customerID"]


def transform(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    df = df.drop(columns=DROP_COLS)
    y = (df[TARGET_COL] == "Yes").astype(int)
    X = pd.get_dummies(df.drop(columns=[TARGET_COL]), drop_first=True)
    return X, y


def transform_single(record: dict, feature_columns: list[str]) -> pd.DataFrame:
    row = {k: v for k, v in record.items() if k not in DROP_COLS and k != TARGET_COL}
    df = pd.get_dummies(pd.DataFrame([row]), drop_first=True)
    return df.reindex(columns=feature_columns, fill_value=0)
