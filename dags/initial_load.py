from airflow.sdk import dag, task
from seoul_shops.extract.runner import run_csv, run_api
from seoul_shops.common.storage import get_client


@dag(
    schedule=None,
    max_active_runs=1,
)
def initial_load():

    @task(retries=2)
    def load_csv():
        errors = run_csv(get_client())
        if errors:
            raise RuntimeError(f"CSV 적재 실패: {errors}")

    @task(retries=2)
    def load_api():
        errors = run_api(get_client())
        if errors:
            raise RuntimeError(f"API 적재 실패: {errors}")

    load_csv()
    load_api()


initial_load()
