from src.serving.app import app


def client():
    return app.test_client()


def test_health():
    resp = client().get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_predict_requires_json():
    resp = client().post("/predict")
    assert resp.status_code == 400
