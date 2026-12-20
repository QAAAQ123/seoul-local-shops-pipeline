-- 열 이름·순서·타입은 base_raw__initial_csv와 같다.
-- JSON은 값에 공백이 없고, 빈 값은 빈 문자열이다.
select
    industry,
    nullif(OPN_ATMY_GRP_CD, '')               as local_government_code,
    nullif(MNG_NO, '')                        as management_number,
    LCPMT_YMD::date                           as permit_date,
    nullif(BPLC_NM, '')                       as business_name,
    nullif(SALS_STTS_CD, '')                  as business_state_code,
    nullif(SALS_STTS_NM, '')                  as business_state_name,
    nullif(DTL_SALS_STTS_CD, '')              as detail_business_state_code,
    nullif(DTL_SALS_STTS_NM, '')              as detail_business_state_name,
    nullif(LCPMT_RTRCN_YMD, '')::date         as permit_cancel_date,
    nullif(CLSBIZ_YMD, '')::date              as closure_date,
    nullif(TCBIZ_BGNG_YMD, '')::date          as suspension_start_date,
    nullif(TCBIZ_END_YMD, '')::date           as suspension_end_date,
    nullif(ROBIZ_YMD, '')::date               as reopen_date,
    null::varchar                             as business_type_name,  -- 동물미용업 API에 없음
    nullif(LOTNO_ADDR, '')                    as lot_number_address,
    nullif(ROAD_NM_ADDR, '')                  as road_name_address,
    nullif(CRD_INFO_X, '')::double            as epsg_5174_x,
    nullif(CRD_INFO_Y, '')::double            as epsg_5174_y,
    LAST_MDFCN_PNT::timestamp                 as last_modified_at,
    DAT_UPDT_PNT::timestamp                   as data_updated_at
from {{ source('raw', 'initial_api') }}
