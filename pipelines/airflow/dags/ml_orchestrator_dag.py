import logging
import os
import subprocess
from datetime import datetime, timedelta

from airflow.decorators import dag, task
from airflow.exceptions import AirflowSkipException

from src.data.ingestion import load_raw_data
from src.data.validation import validate_schema

RAW_DATA_PATH = "data/raw/telco_customer_churn.csv"
KUBEFLOW_PIPELINE_PATH = "pipelines/kubeflow/compiled_pipeline.yaml"
ERROR_RATE_THRESHOLD = 0.05

logger = logging.getLogger(__name__)

default_args = {
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}


@dag(
    dag_id="ml_orchestrator_dag",
    schedule="@weekly",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args=default_args,
)
def ml_orchestrator_dag():
    @task
    def load_data() -> int:
        df = load_raw_data(RAW_DATA_PATH)
        logger.info("loaded %d rows from %s", len(df), RAW_DATA_PATH)
        return len(df)

    @task
    def validate_data(row_count: int) -> int:
        # reload rather than pass the dataframe through XCom: XCom is meant for small values
        df = load_raw_data(RAW_DATA_PATH)
        assert len(df) == row_count, "raw data changed between load_data and validate_data"
        _, errors = validate_schema(df)
        error_rate = len(errors) / len(df) if len(df) else 0
        logger.info("validation: %d/%d rows failed (%.2f%%)", len(errors), len(df), error_rate * 100)
        if error_rate > ERROR_RATE_THRESHOLD:
            raise ValueError(f"validation error rate {error_rate:.2%} exceeds {ERROR_RATE_THRESHOLD:.0%} threshold")
        return len(errors)

    @task
    def trigger_kubeflow_pipeline(error_count: int) -> None:
        # integration point: pipelines/kubeflow/compiled_pipeline.yaml is built by a separate Kubeflow pipeline track
        if not os.path.exists(KUBEFLOW_PIPELINE_PATH):
            logger.warning("kubeflow pipeline package not found at %s, skipping trigger", KUBEFLOW_PIPELINE_PATH)
            raise AirflowSkipException(f"{KUBEFLOW_PIPELINE_PATH} not present yet")
        try:
            subprocess.run(
                ["kfp", "run", "create", "--package-file", KUBEFLOW_PIPELINE_PATH, "--experiment-name", "churn-orchestration"],
                check=True,
            )
        except FileNotFoundError:
            logger.warning("kfp CLI not installed in this environment, skipping trigger")
            raise AirflowSkipException("kfp CLI not available")

    trigger_kubeflow_pipeline(validate_data(load_data()))


ml_orchestrator_dag()
