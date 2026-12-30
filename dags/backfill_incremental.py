from airflow.sdk import dag, task
from airflow.sdk.exceptions import AirflowFailException
from seoul_shops.extract.runner import run_history
from seoul_shops.common.industries import INDUSTRIES
from seoul_shops.common.storage import get_client

from datetime import timedelta
import pendulum


@dag(
    schedule="0 9 * * *",
    start_date=pendulum.datetime(2026, 1, 2, tz="Asia/Seoul"),  # 수집일자 2026-01-01
    end_date=pendulum.datetime(
        2026, 12, 26, 9, tz="Asia/Seoul"
    ),  # 수집일자 2026-12-25. 이후는 daily_pipeline이 수집
    catchup=False,  # 스케줄러가 과거 날짜를 한꺼번에 실행하지 않음
)
def backfill_incremental():

    @task(
        retries=2,
        max_active_tis_per_dag=4,  # 포털 동시 요청 제한(모든 날짜 합계)
        map_index_template="{{ task.op_kwargs['industry'] }}",
    )
    def load_incremental(industry, logical_date=None):
        collected_date = (logical_date - timedelta(days=1)).date()
        errors = run_history(get_client(), collected_date, [industry])
        if "resultCode=22" in str(errors):  # 일일 한도 초과는 재시도해도 실패
            raise AirflowFailException(f"일일 호출 한도 초과: {errors}")
        if errors:
            raise RuntimeError(f"증분 적재 실패: {errors}")

    load_incremental.expand(industry=list(INDUSTRIES))


backfill_incremental()
