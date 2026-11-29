from kfp import dsl
from kfp.dsl import Dataset, Input, Model, Output


# mirrors src.models.train.train (plus the train/test split run_training does before calling it)
@dsl.component(base_image="python:3.11-slim", packages_to_install=["pandas==2.3.3", "scikit-learn==1.9.1"])
def train(
    X: Input[Dataset],
    y: Input[Dataset],
    model: Output[Model],
    X_test_out: Output[Dataset],
    y_test_out: Output[Dataset],
):
    import pickle

    import pandas as pd
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split

    X_df = pd.read_csv(X.path)
    y_df = pd.read_csv(y.path)["Churn"]

    X_train, X_test, y_train, y_test = train_test_split(
        X_df, y_df, test_size=0.2, random_state=42, stratify=y_df
    )

    clf = RandomForestClassifier(random_state=42)
    clf.fit(X_train, y_train)

    print(f"train: fit RandomForestClassifier on {len(X_train)} rows, {X_train.shape[1]} features")
    with open(model.path, "wb") as f:
        pickle.dump(clf, f)
    X_test.to_csv(X_test_out.path, index=False)
    y_test.to_csv(y_test_out.path, index=False, header=["Churn"])
