from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score


def evaluate(model, X, y) -> dict:
    preds = model.predict(X)
    return {
        "accuracy": accuracy_score(y, preds),
        "precision": precision_score(y, preds),
        "recall": recall_score(y, preds),
        "f1": f1_score(y, preds),
    }
