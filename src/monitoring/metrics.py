import time

from flask import request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUEST_COUNT = Counter(
    "http_requests_total", "Total HTTP requests", ["endpoint", "status"]
)
ERROR_COUNT = Counter(
    "http_errors_total", "Total HTTP error responses (status >= 400)", ["endpoint", "status"]
)
REQUEST_LATENCY = Histogram(
    "http_request_latency_seconds", "Request latency in seconds", ["endpoint"]
)


def init_metrics(app):
    @app.before_request
    def _metrics_start_timer():
        request._metrics_start_time = time.time()

    @app.after_request
    def _metrics_record(response):
        endpoint = request.endpoint or request.path
        status = response.status_code
        REQUEST_COUNT.labels(endpoint=endpoint, status=status).inc()
        if status >= 400:
            ERROR_COUNT.labels(endpoint=endpoint, status=status).inc()
        start = getattr(request, "_metrics_start_time", None)
        if start is not None:
            REQUEST_LATENCY.labels(endpoint=endpoint).observe(time.time() - start)
        return response

    @app.get("/metrics")
    def metrics():
        return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    return app
