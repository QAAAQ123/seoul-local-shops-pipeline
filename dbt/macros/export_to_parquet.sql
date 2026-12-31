-- 전체 덮어쓰기
-- 실행: dbt build && dbt run-operation export_to_parquet
-- 실패 확인: airflow 기록과 _manifest/의 실행별 기록으로 확인
{% macro export_to_parquet() %}
    {% set bucket = var('mart_bucket', 's3://seoul-shops-mart') %}
    {% set info = ref('mart_business_current_info') %}
    {% set state_history = ref('mart_business_state_change_history') %}
    {% set info_history = ref('mart_business_info_change_history') %}

    -- 지도: 좌표가 있는 영업·휴업 사업체
    {% set map_sql %}
        copy (
            select business_id, industry, business_state_code, business_name,
                x::float as x, y::float as y
            from {{ info }}
            where business_state_code in ('01', '02') and x is not null
            order by industry, business_id
        ) to '{{ bucket }}/map.parquet' (format parquet, compression zstd)
    {% endset %}
    {% do run_query(map_sql) %}

    -- 좌표 없는 영업·휴업 사업체
    {% set no_coords_sql %}
        copy (
            select business_id, industry, business_state_code, business_name,
                lot_number_address, road_name_address
            from {{ info }}
            where business_state_code in ('01', '02') and x is null
            order by industry, business_id
        ) to '{{ bucket }}/no_coords.parquet' (format parquet, compression zstd)
    {% endset %}
    {% do run_query(no_coords_sql) %}

    -- 정보 변경 이력: 사업체 ID 앞 2글자로 나눔
    {% set info_history_sql %}
        copy (
            select business_id, start_effective_date, end_effective_date,
                industry, business_name, lot_number_address, road_name_address,
                substr(business_id, 1, 2) as id_prefix
            from {{ info_history }}
            order by id_prefix, business_id, start_effective_date
        ) to '{{ bucket }}/info_history'
        (format parquet, compression zstd, partition_by (id_prefix), overwrite)
    {% endset %}
    {% do run_query(info_history_sql) %}

    -- 상태 변경 이력(생존기간 포함): 사업체 ID 앞 2글자로 나눔
    {% set state_history_sql %}
        copy (
            select h.business_id, h.change_date, h.change_event_name, i.survival_days,
                substr(h.business_id, 1, 2) as id_prefix
            from {{ state_history }} as h
            inner join {{ info }} as i using (business_id)
            order by id_prefix, h.business_id, h.change_date
        ) to '{{ bucket }}/state_history'
        (format parquet, compression zstd, partition_by (id_prefix), overwrite)
    {% endset %}
    {% do run_query(state_history_sql) %}

    -- 폐업·말소 목록: 업종 + 자치구로 나눔
    {% set closed_sql %}
        copy (
            select business_id, business_name, business_state_code, survival_days,
                lot_number_address, road_name_address,
                industry, local_government_code
            from {{ info }}
            where business_state_code not in ('01', '02')
            order by industry, local_government_code, business_name
        ) to '{{ bucket }}/closed'
        (format parquet, compression zstd,
            partition_by (industry, local_government_code), overwrite)
    {% endset %}
    {% do run_query(closed_sql) %}

    -- 실행마다 새 파일로 남긴다. 파일 이름은 dbt 실행 시작 시각(UTC)
    {% set manifest = bucket ~ "/_manifest/" ~ run_started_at.strftime('%Y%m%dT%H%M%SZ') ~ ".json" %}
    {% do run_query("copy (select now() as exported_at) to '" ~ manifest ~ "' (format json)") %}
{% endmacro %}
