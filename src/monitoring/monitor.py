import json
import logging

from evidently import Dataset, Report
from evidently.metrics import ValueDrift

logger = logging.getLogger("monitor")

_SENSITIVE_KEYS = {"customerid", "ssn", "email", "phone", "name", "password"}


def _sanitize(data):
    if not isinstance(data, dict):
        return data
    return {k: ("REDACTED" if k.lower() in _SENSITIVE_KEYS else v) for k, v in data.items()}


def log_prediction(request_data, prediction):
    logger.info(json.dumps({"request": _sanitize(request_data), "prediction": prediction}, default=str))


def check_drift(reference_df, current_df, columns=("tenure", "MonthlyCharges")):
    columns = list(columns)
    reference_ds = Dataset.from_pandas(reference_df[columns])
    current_ds = Dataset.from_pandas(current_df[columns])
    report = Report([ValueDrift(column=c) for c in columns])
    result = report.run(current_ds, reference_ds).dict()
    return {
        m["config"]["column"]: bool(m["value"] < m["config"]["threshold"])
        for m in result["metrics"]
    }
