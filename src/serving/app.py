from flask import Flask, jsonify, request

from src.monitoring.metrics import init_metrics

app = Flask(__name__)
init_metrics(app)
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024  # 1MB cap, rejects oversized bodies with 413

MODEL_VERSION = "v0.0.0-unset"


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/model-info")
def model_info():
    return jsonify(version=MODEL_VERSION)


@app.post("/predict")
def predict():
    if request.content_length and request.content_type and "application/json" not in request.content_type:
        return jsonify(error="Content-Type must be application/json"), 415
    payload = request.get_json(silent=True)
    if not payload:
        return jsonify(error="invalid or missing JSON body"), 400
    return jsonify(prediction=None, model_version=MODEL_VERSION)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
