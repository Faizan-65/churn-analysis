from src.models.train import run_training

RAW_PATH = "data/raw/telco_customer_churn.csv"


def test_run_training_produces_working_model_above_baseline():
    model, metrics = run_training(RAW_PATH)
    assert hasattr(model, "predict")
    # majority-class baseline accuracy is ~0.735; f1 > 0 rules out a model
    # that just predicts "No" for everyone
    assert metrics["accuracy"] > 0.75
    assert metrics["f1"] > 0.4
