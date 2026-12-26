-- 전체 덮어쓰기
-- 실행: dbt build && dbt run-operation export_to_parquet
-- 실패 확인: airflow 기록과 _manifest.json의 다운로드 기록으로 확인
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

    {% do run_query("copy (select now() as exported_at) to '" ~ bucket ~ "/_manifest.json' (format json)") %}
{% endmacro %}
