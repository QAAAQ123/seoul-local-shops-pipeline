-- 전체 덮어쓰기
-- 실행: dbt build && dbt run-operation export_to_parquet
-- 실패 확인: airflow 기록과 _manifest/의 실행별 기록으로 확인
{% macro export_to_parquet() %}
    {% set bucket = 's3://seoul-shops-mart' %}
    {% set marts = [
        'mart_business_current_info',
        'mart_business_state_change_history',
        'mart_business_info_change_history'
    ] %}

    {% for mart in marts %}
        {% do run_query("copy (from " ~ ref(mart) ~ ") to '" ~ bucket ~ "/" ~ mart ~ ".parquet' (format parquet)") %}
    {% endfor %}

    -- 실행마다 새 파일로 남긴다. 파일 이름은 dbt 실행 시작 시각(UTC)
    {% set manifest = bucket ~ "/_manifest/" ~ run_started_at.strftime('%Y%m%dT%H%M%SZ') ~ ".json" %}
    {% do run_query("copy (select now() as exported_at) to '" ~ manifest ~ "' (format json)") %}
{% endmacro %}
