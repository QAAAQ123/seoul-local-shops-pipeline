from airflow.sdk import dag, task
from seoul_shops.extract.runner import run_history
from seoul_shops.common.storage import get_client
from datetime import timedelta

import pendulum


@dag(
    schedule="0 9 * * *",
    start_date=pendulum.datetime(2026, 12, 27, tz="Asia/Seoul"),
    catchup=False,
    max_active_runs=1,
)
def incremental_load():

    @task(retries=2)
    def load_incremental(logical_date=None):
        collected_date = (logical_date - timedelta(days=1)).date()
        errors = run_history(get_client(), collected_date)
        if errors:
            raise RuntimeError(f"증분 적재 실패: {errors}")

    load_incremental()


incremental_load()
