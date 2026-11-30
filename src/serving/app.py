from flask import Flask, jsonify, request

from serving.model_loader import MODEL_NAME, MODEL_STAGE, load_feature_columns, load_model
from src.features.preprocessing import transform_single
from src.monitoring.metrics import init_metrics

app = Flask(__name__)
init_metrics(app)
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024  # 1MB cap, rejects oversized bodies with 413

MODEL = load_model()
FEATURE_COLUMNS = load_feature_columns()
MODEL_VERSION = f"{MODEL_NAME}:{MODEL_STAGE}" if not MODEL.is_stub else "stub-unset"


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/model-info")
def model_info():
    return jsonify(version=MODEL_VERSION, is_stub=MODEL.is_stub)


@app.post("/predict")
def predict():
    if request.content_length and request.content_type and "application/json" not in request.content_type:
        return jsonify(error="Content-Type must be application/json"), 415
    payload = request.get_json(silent=True)
    if not payload:
        return jsonify(error="invalid or missing JSON body"), 400

    if MODEL.is_stub or FEATURE_COLUMNS is None:
        return jsonify(prediction=None, model_version=MODEL_VERSION)

    X = transform_single(payload, FEATURE_COLUMNS)
    prediction = int(MODEL.predict(X)[0])
    return jsonify(prediction=prediction, model_version=MODEL_VERSION)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
