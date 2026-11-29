from kfp import dsl
from kfp.dsl import Dataset, Input, Metrics, Model, Output


# mirrors src.models.evaluate.evaluate, plus the accuracy gate the pipeline must enforce
@dsl.component(base_image="python:3.11-slim", packages_to_install=["pandas==2.3.3", "scikit-learn==1.9.1"])
def evaluate(
    model: Input[Model],
    X_test: Input[Dataset],
    y_test: Input[Dataset],
    metrics: Output[Metrics],
):
    import pickle

    import pandas as pd
    from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

    # module-level constants aren't captured by KFP lightweight components, only the function body is
    ACCURACY_THRESHOLD = 0.7

    with open(model.path, "rb") as f:
        clf = pickle.load(f)

    X_df = pd.read_csv(X_test.path)
    y_df = pd.read_csv(y_test.path)["Churn"]
    preds = clf.predict(X_df)

    result = {
        "accuracy": accuracy_score(y_df, preds),
        "precision": precision_score(y_df, preds),
        "recall": recall_score(y_df, preds),
        "f1": f1_score(y_df, preds),
    }
    for key, value in result.items():
        metrics.log_metric(key, value)
    print(f"evaluate: {result}")

    if result["accuracy"] < ACCURACY_THRESHOLD:
        raise ValueError(f"model accuracy {result['accuracy']:.3f} below threshold {ACCURACY_THRESHOLD}")
