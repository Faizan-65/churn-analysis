from flask import Flask

from src.monitoring.metrics import init_metrics


def _make_app():
    app = Flask(__name__)
    init_metrics(app)

    @app.get("/ping")
    def ping():
        return "pong"

    return app


def test_metrics_endpoint_tracks_requests():
    client = _make_app().test_client()
    client.get("/ping")
    resp = client.get("/metrics")
    body = resp.get_data(as_text=True)
    assert "http_requests_total" in body
    assert "http_request_latency_seconds" in body
