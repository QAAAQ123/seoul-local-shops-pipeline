FROM apache/airflow:3.4.1-python3.11
RUN pip install --no-cache-dir "apache-airflow==3.4.1" \
    "boto3>=1.44.23" "dbt-duckdb>=1.12.0" "duckdb>=2.0.1" "requests>=2.34.2"