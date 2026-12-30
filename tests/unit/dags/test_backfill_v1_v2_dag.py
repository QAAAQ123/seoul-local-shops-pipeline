"""임시: 기존 URL 중지(2027-03-22쯤) 뒤 backfill_incremental_v1_v2.py와 함께 삭제한다."""

from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest
from airflow.dag_processing.dagbag import DagBag
from airflow.sdk.exceptions import AirflowFailException
from jinja2 import Template

from seoul_shops.common.industries import INDUSTRIES


@pytest.fixture(scope="module")
def dag():
    """임시 백필 DAG를 읽는다."""
    return DagBag("dags").dags["backfill_incremental_v1_v2"]


def run(dag, monkeypatch, errors):
    """errors를 돌려주는 가짜 적재로 task를 실행하고, 적재에 넘긴 인자를 반환한다."""
    load = dag.get_task("load_incremental").python_callable
    calls = []
    monkeypatch.setitem(load.__globals__, "get_client", lambda: None)
    monkeypatch.setitem(
        load.__globals__,
        "run_history_v1_v2",
        lambda client, *args: calls.append(args) or errors,
    )
    load("clinic", logical_date=datetime(2026, 1, 2, tzinfo=UTC))
    return calls


def test_dag(dag):
    """기존 백필과 같은 기간이고, 과거 날짜를 스스로 실행하지 않으며, 업종마다 task를 만든다."""
    assert dag.schedule == "0 9 * * *"
    assert dag.start_date == datetime(2026, 1, 2, tzinfo=dag.timezone)
    assert dag.end_date == datetime(2026, 12, 26, 9, tzinfo=dag.timezone)
    assert dag.catchup is False
    load = dag.get_task("load_incremental")
    assert load.op_kwargs_expand_input.value == {"industry": list(INDUSTRIES)}


def test_map_index_shows_industry(dag):
    """Airflow 화면에 task 번호 대신 업종 키를 표시한다."""
    load = dag.get_task("load_incremental")
    template = load.partial_kwargs["map_index_template"]
    task = SimpleNamespace(op_kwargs={"industry": "clinic"})
    assert Template(template).render(task=task) == "clinic"


def test_args(dag, monkeypatch):
    """실행 기준일의 전날과 맡은 업종을 넘긴다."""
    assert run(dag, monkeypatch, {}) == [(date(2026, 1, 1), "clinic")]


def test_daily_limit_is_not_retried(dag, monkeypatch):
    """두 URL 모두 한도를 넘으면 Airflow가 재시도하지 않는 오류를 낸다."""
    with pytest.raises(AirflowFailException, match="clinic"):
        run(dag, monkeypatch, {"clinic": RuntimeError("resultCode=22")})


def test_other_failure(dag, monkeypatch):
    """다른 실패는 재시도할 수 있는 오류를 낸다."""
    with pytest.raises(RuntimeError, match="clinic"):
        run(dag, monkeypatch, {"clinic": ValueError("실패")})
