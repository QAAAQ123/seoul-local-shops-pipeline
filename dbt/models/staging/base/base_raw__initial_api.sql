-- 열 이름·순서·타입은 base_raw__initial_csv와 같다.
-- JSON은 빈 값이 빈 문자열이다. 날짜(LCPMT_YMD)·시각은 read_json이 타입을 정해 읽어 trim하지 않는다.
select
    industry,
    nullif(trim(OPN_ATMY_GRP_CD), '')         as local_government_code,
    nullif(trim(MNG_NO), '')                  as management_number,
    LCPMT_YMD::date                           as permit_date,
    nullif(trim(BPLC_NM), '')                 as business_name,
    nullif(trim(SALS_STTS_CD), '')            as business_state_code,
    nullif(trim(SALS_STTS_NM), '')            as business_state_name,
    nullif(trim(DTL_SALS_STTS_CD), '')        as detail_business_state_code,
    nullif(trim(DTL_SALS_STTS_NM), '')        as detail_business_state_name,
    nullif(trim(LCPMT_RTRCN_YMD), '')::date   as permit_cancel_date,
    case
        when regexp_full_match(trim(CLSBIZ_YMD), '\d{4}0229')
            then last_day(make_date(left(trim(CLSBIZ_YMD), 4)::int, 2, 1))
        else nullif(trim(CLSBIZ_YMD), '')::date       
    end as closure_date,
    nullif(trim(TCBIZ_BGNG_YMD), '')::date    as suspension_start_date,
    nullif(trim(TCBIZ_END_YMD), '')::date     as suspension_end_date,
    nullif(trim(ROBIZ_YMD), '')::date         as reopen_date,
    null::varchar                             as business_type_name,  -- 동물미용업 API에 없음
    nullif(trim(LOTNO_ADDR), '')              as lot_number_address,
    nullif(trim(ROAD_NM_ADDR), '')            as road_name_address,
    nullif(trim(CRD_INFO_X), '')::double      as epsg_5174_x,
    nullif(trim(CRD_INFO_Y), '')::double      as epsg_5174_y,
    LAST_MDFCN_PNT::timestamp                 as last_modified_at,
    DAT_UPDT_PNT::timestamp                   as data_updated_at
from {{ source('raw', 'initial_api') }}
