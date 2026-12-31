-- 열 이름·순서·타입은 base_raw__initial_csv와 같다.
-- source가 필요한 열만 VARCHAR로 읽는다. 날마다 JSON 타입 추론이 달라지고, 값이 없는 필드는 열이 빠지기 때문이다.
select
    industry,
    nullif(trim(OPN_ATMY_GRP_CD), '')             as local_government_code,
    nullif(trim(MNG_NO), '')                      as management_number,
    nullif(trim(LCPMT_YMD), '')::date             as permit_date,
    nullif(trim(BPLC_NM), '')                     as business_name,
    nullif(trim(SALS_STTS_CD), '')                as business_state_code,
    nullif(trim(SALS_STTS_NM), '')                as business_state_name,
    nullif(trim(DTL_SALS_STTS_CD), '')            as detail_business_state_code,
    nullif(trim(DTL_SALS_STTS_NM), '')            as detail_business_state_name,
    nullif(trim(LCPMT_RTRCN_YMD), '')::date       as permit_cancel_date,
    case
        when regexp_full_match(trim(CLSBIZ_YMD), '\d{4}0229')
            then last_day(make_date(left(trim(CLSBIZ_YMD), 4)::int, 2, 1))
        else nullif(trim(CLSBIZ_YMD), '')::date   
    end as closure_date,
    nullif(trim(TCBIZ_BGNG_YMD), '')::date        as suspension_start_date,
    nullif(trim(TCBIZ_END_YMD), '')::date         as suspension_end_date,
    nullif(trim(ROBIZ_YMD), '')::date             as reopen_date,
    nullif(trim(BZSTAT_SE_NM), '')                as business_type_name,
    nullif(trim(LOTNO_ADDR), '')                  as lot_number_address,
    nullif(trim(ROAD_NM_ADDR), '')                as road_name_address,
    nullif(trim(CRD_INFO_X), '')::double          as epsg_5174_x,
    nullif(trim(CRD_INFO_Y), '')::double          as epsg_5174_y,
    nullif(trim(LAST_MDFCN_PNT), '')::timestamp   as last_modified_at,
    nullif(trim(DAT_UPDT_PNT), '')::timestamp     as data_updated_at
from {{ source('raw', 'incremental_api') }}
