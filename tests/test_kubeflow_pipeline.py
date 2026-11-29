import pickle
import sys
import tempfile
from pathlib import Path

import pandas as pd
import pytest
import yaml
from kfp import compiler
from sklearn.ensemble import RandomForestClassifier

KUBEFLOW_DIR = Path(__file__).resolve().parents[1] / "pipelines" / "kubeflow"
sys.path.insert(0, str(KUBEFLOW_DIR))

from components.evaluate_component import evaluate  # noqa: E402
from pipeline_definition import churn_pipeline  # noqa: E402

EXPECTED_COMPONENTS = {"comp-ingest-and-validate", "comp-preprocess", "comp-train", "comp-evaluate"}


def test_pipeline_compiles_to_valid_ir(tmp_path):
    out_path = tmp_path / "compiled.yaml"
    compiler.Compiler().compile(churn_pipeline, str(out_path))
    spec = yaml.safe_load(out_path.read_text())
    assert set(spec["components"].keys()) == EXPECTED_COMPONENTS
    assert spec["pipelineInfo"]["name"] == "churn-prediction-pipeline"


def test_checked_in_compiled_pipeline_matches_definition():
    checked_in = yaml.safe_load((KUBEFLOW_DIR / "compiled_pipeline.yaml").read_text())
    assert set(checked_in["components"].keys()) == EXPECTED_COMPONENTS


class FakeArtifact:
    def __init__(self, path):
        self.path = path


class FakeMetrics(FakeArtifact):
    def __init__(self, path):
        super().__init__(path)
        self.logged = {}

    def log_metric(self, key, value):
        self.logged[key] = value


def _run_evaluate(accuracy_should_pass: bool, tmp_path):
    X = pd.DataFrame({"a": [0, 1, 0, 1, 0, 1, 0, 1], "b": [1, 1, 0, 0, 1, 1, 0, 0]})
    y_true = pd.Series([0, 1, 0, 1, 0, 1, 0, 1], name="Churn")

    clf = RandomForestClassifier(random_state=0).fit(X, y_true)
    model_path = tmp_path / "model.pkl"
    with open(model_path, "wb") as f:
        pickle.dump(clf, f)
    X_path = tmp_path / "X.csv"
    X.to_csv(X_path, index=False)
    y_path = tmp_path / "y.csv"
    # clf predicts y_true on X; feeding the flipped labels as "ground truth" forces near-zero accuracy
    (y_true if accuracy_should_pass else 1 - y_true).to_csv(y_path, index=False, header=["Churn"])

    metrics = FakeMetrics(str(tmp_path / "metrics.json"))
    evaluate.python_func(
        model=FakeArtifact(str(model_path)),
        X_test=FakeArtifact(str(X_path)),
        y_test=FakeArtifact(str(y_path)),
        metrics=metrics,
    )
    return metrics


def test_evaluate_passes_above_threshold(tmp_path):
    metrics = _run_evaluate(accuracy_should_pass=True, tmp_path=tmp_path)
    assert metrics.logged["accuracy"] == 1.0


def test_evaluate_raises_below_threshold(tmp_path):
    with pytest.raises(ValueError, match="below threshold"):
        _run_evaluate(accuracy_should_pass=False, tmp_path=tmp_path)
