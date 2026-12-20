-- 원천별 stg 모델을 합친다. source로 어느 원천의 행인지 구분한다.
select 'initial_csv' as source, * from {{ ref('base_raw__initial_csv') }}
union all by name
select 'initial_api' as source, * from {{ ref('base_raw__initial_api') }}
union all by name
select 'incremental_api' as source, * from {{ ref('base_raw__incremental_api') }}
