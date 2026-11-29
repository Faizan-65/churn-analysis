import bentoml

from serving.model_loader import load_model


@bentoml.service
class ChurnService:
    def __init__(self):
        self.model = load_model()

    @bentoml.api
    def predict(self, data: dict) -> dict:
        features = list(data.values())
        prediction = self.model.predict([features])[0]
        return {"prediction": prediction, "stub": getattr(self.model, "is_stub", False)}

    @bentoml.api
    def health(self) -> dict:
        return {"status": "ok"}
