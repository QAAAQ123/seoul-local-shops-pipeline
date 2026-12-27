from airflow.sdk import dag, task


@dag(schedule=None)
def hello():

    @task
    def make_message() -> str:
        return "hello airflow"

    @task
    def print_message(message: str) -> None:
        print(message)

    print_message(make_message())


hello()
