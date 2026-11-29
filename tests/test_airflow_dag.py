import importlib.util
import os

import pytest

pytest.importorskip("airflow")  # apache-airflow lives in a separate venv, see pipelines/airflow/README.md

DAG_PATH = os.path.join(
    os.path.dirname(__file__), "..", "pipelines", "airflow", "dags", "ml_orchestrator_dag.py"
)


def _load_dag():
    spec = importlib.util.spec_from_file_location("ml_orchestrator_dag", DAG_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ml_orchestrator_dag()


def test_dag_builds_with_expected_tasks():
    dag = _load_dag()
    assert dag.dag_id == "ml_orchestrator_dag"
    assert set(dag.task_ids) == {"load_data", "validate_data", "trigger_kubeflow_pipeline"}


def test_dag_has_no_cycles():
    dag = _load_dag()
    dag.topological_sort()


def test_dag_task_order_and_retries():
    dag = _load_dag()
    load, validate, trigger = (
        dag.get_task("load_data"),
        dag.get_task("validate_data"),
        dag.get_task("trigger_kubeflow_pipeline"),
    )
    assert validate.upstream_task_ids == {"load_data"}
    assert trigger.upstream_task_ids == {"validate_data"}
    assert load.retries == 2
