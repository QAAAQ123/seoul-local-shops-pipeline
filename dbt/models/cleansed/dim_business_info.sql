with success_geo as(
    select
        normalized_lot_number_address,
        normalized_road_name_address,
        epsg_4326_x,
        epsg_4326_y
    from {{ref('stg_geocoding_results')}}
    where response_code = '0'
),
daily_last as (
    -- 사업체를 날짜별로 가장 늦게 수정된 행 1개만 남김(하루에 2개 이상 변경이 생긴다면 제일 마지막 버전만 남김)
    select
        local_government_code, permit_date, management_number,
        industry, business_name,
        normalized_lot_number_address, normalized_road_name_address,
        epsg_4326_x, epsg_4326_y, last_modified_at,
        row_number() over (
            partition by 
                -- 사업체(3키)·날짜별로 1행. 완전히 같은 중복 행도 함께 1행으로 줄어든다
                local_government_code, permit_date, 
                management_number, last_modified_at::date
            order by
                last_modified_at desc,
                data_updated_at desc,
                -- 두 시각이 모두 같으면 증분 API 우선: 초기 CSV는 사업장명이 ?로 깨지거나 좌표가 빈 행이 더 많음
                case when source = 'incremental_api' then 1 else 0 end desc
        ) as rn
    from {{ref('stg_businesses')}}
    where 
        business_name is not null
        and business_state_code is distinct from '05'
),
merged_biz_and_geo as(
    select
        biz.normalized_lot_number_address as lot_number_address,
        biz.normalized_road_name_address as road_name_address,
        biz.industry as industry,
        biz.business_name as business_name,
        coalesce(biz.epsg_4326_x, geo.epsg_4326_x) as x,
        coalesce(biz.epsg_4326_y, geo.epsg_4326_y) as y,
        last_modified_at,
        permit_date,
        -- data_updated_at(데이터 갱신 일자)는 실제 수정이 아니라서 사용하기에는 부적합
        md5(
        concat_ws('|', local_government_code, permit_date::varchar, management_number)
            ) as business_id
    from (select * from daily_last where rn = 1) as biz
    left join success_geo as geo
        on biz.epsg_4326_x is null
        and biz.epsg_4326_y is null
        and biz.normalized_lot_number_address is not distinct from geo.normalized_lot_number_address
        and biz.normalized_road_name_address is not distinct from geo.normalized_road_name_address
),
biz_with_prev as(
    select 
        lot_number_address,
        road_name_address,
        industry,
        business_name,
        last_modified_at,
        x,
        y,
        business_id,
        permit_date,
        lag(industry) over w as prev_industry,
        lag(business_name) over w as prev_business_name,
        lag(lot_number_address) over w as prev_lot_number_address,
        lag(road_name_address) over w as prev_road_name_address,
        lag(x) over w as prev_x,
        lag(y) over w as prev_y,
        lag(last_modified_at) over w as prev_last_modified_at
    from merged_biz_and_geo
    window w as(
        partition by business_id
        order by last_modified_at asc
    )
)

select 
    business_id,
    case 
        when prev_last_modified_at is null then permit_date 
        else last_modified_at::date
    end as start_effective_date,
    lead(last_modified_at) over(partition by business_id order by start_effective_date asc)::date as end_effective_date,
    industry,
    business_name,
    lot_number_address,
    road_name_address,
    x,
    y
from biz_with_prev
where 
    prev_last_modified_at is null -- 각 사업체의 첫 버전
    -- 유효 시작일, 종료일 판단 조건: docs/requirements/DATA_MODEL.md::dim_business_info 스키마 참고
    or industry is distinct from prev_industry
    or business_name is distinct from prev_business_name
    or 
    (
        lot_number_address is distinct from prev_lot_number_address 
        and road_name_address is distinct from prev_road_name_address
        and x is distinct from prev_x
        and y is distinct from prev_y
    )
    or (lot_number_address is not null and prev_lot_number_address is null)
    or (road_name_address is not null and prev_road_name_address is null)

-- 한계
-- 1. 직전 버전이 아니라 직전 행과 비교한다. 버전이 되지 못한 행(예: 좌표만 바뀐 행) 다음에 주소가 바뀌면,
--    버린 행과 좌표가 같아 4개 동시 변경 조건을 통과하지 못해 새 버전이 생기지 않을 수 있다.
-- 2. 버전 시작일은 실제 변경일이 아니라 최종수정일자(기관 처리 시점)다. 초기 CSV는 사업체별 마지막 상태만 있어
--    초기 적재 이전의 정보 변경 이력은 알 수 없다.
-- 3. 두 번째 버전이 인허가일자와 같은 날 시작하면 첫 버전(시작일 = 인허가일자)과 PK가 겹친다.
