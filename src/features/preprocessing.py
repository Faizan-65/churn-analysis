import pandas as pd

TARGET_COL = "Churn"
DROP_COLS = ["customerID"]


def transform(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    df = df.drop(columns=DROP_COLS)
    y = (df[TARGET_COL] == "Yes").astype(int)
    X = pd.get_dummies(df.drop(columns=[TARGET_COL]), drop_first=True)
    return X, y
