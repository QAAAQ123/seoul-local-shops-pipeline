from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest
from airflow.dag_processing.dagbag import DagBag
from airflow.sdk.exceptions import AirflowFailException
from jinja2 import Template

from seoul_shops.common.industries import INDUSTRIES


# --------- 공통 ---------


@pytest.fixture(scope="module")
def dagbag():
    """dags/의 DAG를 읽는다."""
    return DagBag("dags")


def test_import(dagbag):
    """모든 DAG 파일이 오류 없이 import 된다"""
    assert dagbag.import_errors == {}


# --------- initial_load ---------


def test_initial_load(dagbag):
    """initial_load는 수동 실행이고 CSV·API 적재 task가 있다."""
    dag = dagbag.dags["initial_load"]
    assert dag.schedule is None
    assert set(dag.task_ids) == {"load_csv", "load_api"}


# --------- daily_pipeline ---------


def test_daily_pipeline(dagbag):
    """daily_pipeline은 매일 한국 시간 9시에 실행되고, 밀린 날짜도 실행하며, 수집부터 내보내기까지 순서대로 잇는다."""
    dag = dagbag.dags["daily_pipeline"]
    assert dag.schedule == "0 9 * * *"
    assert dag.timezone.name == "Asia/Seoul"
    assert dag.catchup is True
    assert {t.task_id: t.upstream_task_ids for t in dag.tasks} == {
        "load_incremental": set(),
        "dbt_staging_before_geocoding": {"load_incremental"},
        "geocoding": {"dbt_staging_before_geocoding"},
        "dbt_staging_after_geocoding": {"geocoding"},
        "dbt_cleansed": {"dbt_staging_after_geocoding"},
        "dbt_mart": {"dbt_cleansed"},
        "export_mart": {"dbt_mart"},
    }


def test_load_incremental_industries(dagbag):
    """load_incremental은 업종마다 task를 하나씩 만든다."""
    load = dagbag.dags["daily_pipeline"].get_task("load_incremental")
    assert load.op_kwargs_expand_input.value == {"industry": list(INDUSTRIES)}


def test_load_incremental_args(dagbag, monkeypatch):
    """load_incremental은 실행 기준일의 전날과 맡은 업종 하나만 넘긴다."""
    load = dagbag.dags["daily_pipeline"].get_task("load_incremental").python_callable
    calls = []
    monkeypatch.setitem(load.__globals__, "get_client", lambda: None)
    monkeypatch.setitem(
        load.__globals__,
        "run_history",
        lambda client, *args: calls.append(args) or {},
    )
    load("pharmacy", logical_date=datetime(2026, 12, 28, tzinfo=UTC))
    assert calls == [(date(2026, 12, 27), ["pharmacy"])]


def test_geocoding_args(dagbag, monkeypatch):
    """geocoding은 DW 파일 연결과 SGIS 클라이언트를 run_geocoding에 넘긴다."""
    geocoding = dagbag.dags["daily_pipeline"].get_task("geocoding").python_callable
    calls = []
    monkeypatch.setattr("duckdb.connect", lambda path: path)
    monkeypatch.setitem(geocoding.__globals__, "SGISClient", lambda: "client")
    monkeypatch.setitem(
        geocoding.__globals__, "run_geocoding", lambda *args: calls.append(args)
    )
    geocoding()
    assert calls == [("/opt/airflow/dbt/seoul_shops.duckdb", "client")]


# --------- backfill_incremental ---------


def test_backfill_incremental(dagbag):
    """backfill_incremental은 실행일이 2026-01-02~2026-12-26이고, 과거 날짜를 스스로 실행하지 않는다."""
    dag = dagbag.dags["backfill_incremental"]
    assert dag.schedule == "0 9 * * *"
    assert dag.start_date == datetime(2026, 1, 2, tzinfo=dag.timezone)
    assert dag.end_date == datetime(2026, 12, 26, 9, tzinfo=dag.timezone)
    assert dag.catchup is False


def test_backfill_load_incremental_industries(dagbag):
    """backfill_incremental에는 적재 task만 있고, 업종마다 하나씩 만든다."""
    dag = dagbag.dags["backfill_incremental"]
    assert dag.task_ids == ["load_incremental"]
    load = dag.get_task("load_incremental")
    assert load.op_kwargs_expand_input.value == {"industry": list(INDUSTRIES)}


def test_backfill_load_incremental_args(dagbag, monkeypatch):
    """backfill_incremental의 적재 task는 실행 기준일의 전날과 맡은 업종 하나만 넘긴다."""
    load = (
        dagbag.dags["backfill_incremental"].get_task("load_incremental").python_callable
    )
    calls = []
    monkeypatch.setitem(load.__globals__, "get_client", lambda: None)
    monkeypatch.setitem(
        load.__globals__,
        "run_history",
        lambda client, *args: calls.append(args) or {},
    )
    load("pharmacy", logical_date=datetime(2026, 1, 2, tzinfo=UTC))
    assert calls == [(date(2026, 1, 1), ["pharmacy"])]


def test_backfill_daily_limit_is_not_retried(dagbag, monkeypatch):
    """일일 호출 한도 초과(22)면 Airflow가 재시도하지 않는 오류를 낸다."""
    load = (
        dagbag.dags["backfill_incremental"].get_task("load_incremental").python_callable
    )
    error = RuntimeError("API 오류 응답: pharmacy (HTTP 429, resultCode=22, ...)")
    monkeypatch.setitem(load.__globals__, "get_client", lambda: None)
    monkeypatch.setitem(
        load.__globals__, "run_history", lambda *args: {"pharmacy": error}
    )
    with pytest.raises(AirflowFailException, match="pharmacy"):
        load("pharmacy", logical_date=datetime(2026, 1, 2, tzinfo=UTC))


# --------- 업종 표시 (daily_pipeline, backfill_incremental) ---------


@pytest.mark.parametrize("dag_id", ["daily_pipeline", "backfill_incremental"])
def test_map_index_shows_industry(dagbag, dag_id):
    """Airflow 화면에 task 번호 대신 업종 키를 표시한다."""
    load = dagbag.dags[dag_id].get_task("load_incremental")
    template = load.partial_kwargs["map_index_template"]
    task = SimpleNamespace(op_kwargs={"industry": "clinic"})
    assert Template(template).render(task=task) == "clinic"


# --------- 적재 실패 (initial_load, daily_pipeline, backfill_incremental) ---------


@pytest.mark.parametrize(
    "dag_id, task_id, runner, kwargs",
    [
        ("initial_load", "load_csv", "run_csv", {}),
        ("initial_load", "load_api", "run_api", {}),
        (
            "daily_pipeline",
            "load_incremental",
            "run_history",
            {
                "industry": "pharmacy",
                "logical_date": datetime(2026, 12, 28, tzinfo=UTC),
            },
        ),
        (
            "backfill_incremental",
            "load_incremental",
            "run_history",
            {
                "industry": "pharmacy",
                "logical_date": datetime(2026, 1, 2, tzinfo=UTC),
            },
        ),
    ],
)
def test_load_failure(dagbag, monkeypatch, dag_id, task_id, runner, kwargs):
    """실패한 업종이 있으면 task가 오류를 낸다."""
    load = dagbag.dags[dag_id].get_task(task_id).python_callable
    monkeypatch.setitem(load.__globals__, "get_client", lambda: None)
    monkeypatch.setitem(
        load.__globals__, runner, lambda *args: {"pharmacy": ValueError("실패")}
    )
    with pytest.raises(RuntimeError, match="pharmacy"):
        load(**kwargs)
