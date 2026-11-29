import sys
from pathlib import Path

# components/ is a sibling of this file, not an importable top-level package
sys.path.insert(0, str(Path(__file__).parent))

from kfp import compiler, dsl
from components.evaluate_component import evaluate
from components.preprocess_component import ingest_and_validate, preprocess
from components.train_component import train

COMPILED_PATH = Path(__file__).parent / "compiled_pipeline.yaml"


@dsl.pipeline(name="churn-prediction-pipeline")
def churn_pipeline(raw_path: str = "data/raw/telco_customer_churn.csv"):
    ingest_task = ingest_and_validate(raw_path=raw_path)
    preprocess_task = preprocess(valid_data=ingest_task.outputs["valid_data"])
    train_task = train(X=preprocess_task.outputs["X_out"], y=preprocess_task.outputs["y_out"])
    evaluate(
        model=train_task.outputs["model"],
        X_test=train_task.outputs["X_test_out"],
        y_test=train_task.outputs["y_test_out"],
    )


if __name__ == "__main__":
    compiler.Compiler().compile(churn_pipeline, str(COMPILED_PATH))
    print(f"compiled to {COMPILED_PATH}")
