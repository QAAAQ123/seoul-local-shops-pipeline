from airflow.sdk import dag, task
from seoul_shops.extract.runner import run_history
from seoul_shops.common.industries import INDUSTRIES
from seoul_shops.common.storage import get_client
from seoul_shops.geocoding.runner import run_geocoding

from datetime import timedelta
import duckdb
import pendulum

from seoul_shops.geocoding.sgis_client import SGISClient


@dag(
    schedule="0 9 * * *",
    start_date=pendulum.datetime(2027, 1, 3, tz="Asia/Seoul"),  # 수집일자 2027-01-02
    catchup=True,  # 밀린 날짜의 변동분도 빠짐없이 적재
    max_active_runs=1,
)
def daily_pipeline():

    @task(
        retries=2,
        max_active_tis_per_dagrun=4,  # 포털 동시 요청 제한
        map_index_template="{{ task.op_kwargs['industry'] }}",
    )
    def load_incremental(industry, logical_date=None):
        collected_date = (logical_date - timedelta(days=1)).date()
        errors = run_history(get_client(), collected_date, [industry])
        if errors:
            raise RuntimeError(f"증분 적재 실패: {errors}")

    @task.bash(retries=2, retry_delay=timedelta(minutes=1), cwd="/opt/airflow/dbt")
    def dbt_staging_before_geocoding():
        return "dbt build --profiles-dir . -s +stg_geocoding_requests"

    @task(retries=2)
    def geocoding():
        sgis_client = SGISClient()
        run_geocoding(
            duckdb.connect("/opt/airflow/dbt/seoul_shops.duckdb"), sgis_client
        )

    @task.bash(retries=2, retry_delay=timedelta(minutes=1), cwd="/opt/airflow/dbt")
    def dbt_staging_after_geocoding():
        return "dbt build --profiles-dir . -s stg_geocoding_results"

    @task.bash(retries=2, retry_delay=timedelta(minutes=1), cwd="/opt/airflow/dbt")
    def dbt_cleansed():
        # mart가 필요한 테스트를 mart를 만들기 전에 돌리지 않기 위해 --indirect-selection buildable 추가
        return "dbt build --profiles-dir . -s dim_state cleansed --indirect-selection buildable"

    @task.bash(retries=2, retry_delay=timedelta(minutes=1), cwd="/opt/airflow/dbt")
    def dbt_mart():
        return "dbt build --profiles-dir . -s mart"

    @task.bash(retries=2, retry_delay=timedelta(minutes=1), cwd="/opt/airflow/dbt")
    def export_mart():
        return "dbt run-operation export_to_parquet"

    (
        load_incremental.expand(industry=list(INDUSTRIES))
        >> dbt_staging_before_geocoding()
        >> geocoding()
        >> dbt_staging_after_geocoding()
        >> dbt_cleansed()
        >> dbt_mart()
        >> export_mart()
    )


daily_pipeline()
