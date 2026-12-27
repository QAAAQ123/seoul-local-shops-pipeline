import pytest
from airflow.dag_processing.dagbag import DagBag


@pytest.fixture(scope="module")
def dagbag():
    """dags/의 DAG를 읽는다."""
    return DagBag("dags")


def test_import(dagbag):
    """모든 DAG 파일이 오류 없이 import 된다"""
    assert dagbag.import_errors == {}


def test_hello(dagbag):
    dag = dagbag.dags["hello"]
    assert dag.schedule is None
    assert set(dag.task_ids) == {"make_message", "print_message"}
    assert dag.get_task("print_message").upstream_task_ids == {"make_message"}
