-- view로 두면 select한 열만 파싱해 ignore_errors로 버려지는 행이 모델마다 달라진다. table로 모든 열을 한 번에 파싱해 항상 같은 행을 버린다.
{{ config(materialized='table') }}

select
    industry,
    nullif(trim("개방자치단체코드"), '')           as local_government_code,
    nullif(trim("관리번호"), '')                   as management_number,
    nullif(trim("인허가일자"), '')::date           as permit_date,
    nullif(trim("사업장명"), '')                   as business_name,
    nullif(trim("영업상태코드"), '')               as business_state_code,
    nullif(trim("영업상태명"), '')                 as business_state_name,
    nullif(trim("상세영업상태코드"), '')           as detail_business_state_code,
    nullif(trim("상세영업상태명"), '')             as detail_business_state_name,
    nullif(trim("인허가취소일자"), '')::date       as permit_cancel_date,
    case
        -- 원천 오류: 평년 2월 29일이 YYYYMMDD로 들어 있음 → 그해 2월 말일로 보정
        when regexp_full_match(trim("폐업일자"), '\d{4}0229')
            then last_day(make_date(left(trim("폐업일자"), 4)::int, 2, 1))
        else nullif(trim("폐업일자"), '')::date
    end                                            as closure_date,
    nullif(trim("휴업시작일자"), '')::date         as suspension_start_date,
    nullif(trim("휴업종료일자"), '')::date         as suspension_end_date,
    nullif(trim("재개업일자"), '')::date           as reopen_date,
    nullif(trim("업태구분명"), '')                 as business_type_name,
    nullif(trim("지번주소"), '')                   as lot_number_address,
    nullif(trim("도로명주소"), '')                 as road_name_address,
    nullif(trim("좌표정보(X)"), '')::double        as epsg_5174_x,
    nullif(trim("좌표정보(Y)"), '')::double        as epsg_5174_y,
    nullif(trim("최종수정일자"), '')::timestamp    as last_modified_at,
    nullif(trim("데이터갱신일자"), '')::timestamp  as data_updated_at
from {{ source('raw', 'initial_csv') }}
