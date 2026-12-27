from datetime import UTC, date, datetime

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


def test_initial_load(dagbag):
    """initial_load는 수동 실행이고 CSV·API 적재 task가 있다."""
    dag = dagbag.dags["initial_load"]
    assert dag.schedule is None
    assert set(dag.task_ids) == {"load_csv", "load_api"}


def test_incremental_load(dagbag):
    """incremental_load는 매일 한국 시간 9시에 실행되고 증분 적재 task가 있다."""
    dag = dagbag.dags["incremental_load"]
    assert dag.schedule == "0 9 * * *"
    assert dag.timezone.name == "Asia/Seoul"
    assert dag.catchup is False
    assert dag.task_ids == ["load_incremental"]


def test_incremental_load_collected_date(dagbag, monkeypatch):
    """load_incremental은 실행 기준일의 전날을 수집일자로 넘긴다."""
    load = dagbag.dags["incremental_load"].get_task("load_incremental").python_callable
    dates = []
    monkeypatch.setitem(load.__globals__, "get_client", lambda: None)
    monkeypatch.setitem(
        load.__globals__, "run_history", lambda client, d: dates.append(d) or {}
    )
    load(logical_date=datetime(2026, 12, 28, tzinfo=UTC))
    assert dates == [date(2026, 12, 27)]


@pytest.mark.parametrize(
    "dag_id, task_id, runner",
    [
        ("initial_load", "load_csv", "run_csv"),
        ("initial_load", "load_api", "run_api"),
        ("incremental_load", "load_incremental", "run_history"),
    ],
)
def test_load_failure(dagbag, monkeypatch, dag_id, task_id, runner):
    """실패한 업종이 있으면 task가 오류를 낸다."""
    load = dagbag.dags[dag_id].get_task(task_id).python_callable
    monkeypatch.setitem(load.__globals__, "get_client", lambda: None)
    monkeypatch.setitem(
        load.__globals__, runner, lambda *args: {"pharmacy": ValueError("실패")}
    )
    kwargs = (
        {"logical_date": datetime(2026, 12, 28, tzinfo=UTC)}
        if task_id == "load_incremental"
        else {}
    )
    with pytest.raises(RuntimeError, match="pharmacy"):
        load(**kwargs)
