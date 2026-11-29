from unittest.mock import patch

from serving.bentoml_service import ChurnService
from serving.model_loader import StubModel, load_model


def test_load_model_falls_back_to_stub_when_not_registered():
    with patch("mlflow.sklearn.load_model", side_effect=Exception("no registered model")):
        model = load_model()
    assert isinstance(model, StubModel)


def test_service_predict_uses_stub_fallback():
    with patch("mlflow.sklearn.load_model", side_effect=Exception("no registered model")):
        svc = ChurnService()
    result = svc.predict({"tenure": 1, "monthly_charges": 50})
    assert result == {"prediction": None, "stub": True}


def test_service_health():
    with patch("mlflow.sklearn.load_model", side_effect=Exception("no registered model")):
        svc = ChurnService()
    assert svc.health() == {"status": "ok"}
