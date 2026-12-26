with unioned as(
    -- 원천별 stg 모델을 합친다. source로 어느 원천의 행인지 구분한다.
    select 'initial_csv' as source, * from {{ ref('base_raw__initial_csv') }}
    union all by name
    select 'initial_api' as source, * from {{ ref('base_raw__initial_api') }}
    union all by name
    select 'incremental_api' as source, * from {{ ref('base_raw__incremental_api') }}
),
latest as (
    select *, concat_ws('|', lot_number_address, road_name_address) as addr
    from unioned
    qualify row_number() over (
        partition by local_government_code, management_number, permit_date
        order by last_modified_at desc
    ) = 1
),
seoul_biz as (
    -- 최신 행의 원본 주소가 서울이고 미분류(05)가 아닌 사업체의 모든 행
    select *
    from unioned
    where (local_government_code, management_number, permit_date) in (
        select (local_government_code, management_number, permit_date)
        from latest
        where
            business_state_code is distinct from '05'
            and not regexp_matches(addr, '(^|\|)(경기|충청|충북|충남|인천|부산|대구|대전|광주|울산|세종|강원|경상|경북|경남|전라|전북|전남|제주)')
            and (
                addr like '%서울%'
                -- '서울'이 없는 주소만 구·동 이름과 비교
                or addr in (
                    select addr
                    from latest
                    inner join {{ ref('stg_legal_dong') }}
                        on addr like '%' || gu || '%' or addr like '%' || dong || '%'
                    where addr not like '%서울%'
                )
            )
    )
),
address_parsed as (
    -- 지번 주소를 공백 정리 → "N번지 M호"를 "N-M"으로 바꾼 뒤 시·구·동·번지로 나눈다. 각 부분은 없어도 된다.
    --   시: "시"로 끝나는 덩어리(또는 "서울"), 구: "구"로 끝나는 덩어리
    --   동: "동·로(+N가)·가·리"로 끝나는 덩어리, 번지: [산] 본번[-부번]
    --   번지가 동 없이 바로 오면 san2·bunji2에 담긴다
    -- 도로명 주소도 공백 정리 뒤 시·구·도로명·[지하/공중]건물번호로 나눈다. 각 부분은 없어도 된다.
    --   도로명: "로·길"로 끝나는 덩어리. 건물번호가 도로명 없이 바로 오면 ug2·no2에 담긴다
    --   번호 끝에 붙은 "-"(예: "344- ,")는 버린다
    select
        *,
        regexp_extract(
            regexp_replace(regexp_replace(regexp_replace(trim(lot_number_address), '\s+', ' ', 'g'),
                '(\d+)번지 ?(\d+)호', '\1-\2'), '(\d+)번지', '\1'),
            '^(?:([가-힣]+?시|서울),? ?)?(?:([가-힣]+?구) ?)?'
            || '(?:([가-힣0-9.]+?(?:동|로)(?:\d+가)?|[가-힣0-9.]+?(?:가|리))'
            || '(?: ?(산 ?)?(\d+(?:-\d+)?)-?(?:[^0-9가동-]|$)|[ (,]|$)'
            || '|(산 ?)?(\d+(?:-\d+)?)-?(?:[^0-9가동-]|$))?',
            ['si', 'gu', 'dong', 'san', 'bunji', 'san2', 'bunji2']
        ) as lot_parts,
        regexp_extract(
            regexp_replace(trim(road_name_address), '\s+', ' ', 'g'),
            '^(?:([가-힣]+?시|서울),? ?)?(?:([가-힣]+?구) ?)?'
            || '(?:([가-힣0-9.]+?(?:로|길))'
            || '(?: ?(지하 ?|공중 ?)?(\d+(?:-\d+)?)-?(?:[ ,(]|$)|[ ,(]|$)'
            || '|(지하 ?|공중 ?)?(\d+(?:-\d+)?)-?(?:[ ,(]|$))?',
            ['si', 'gu', 'road', 'ug', 'no', 'ug2', 'no2']
        ) as road_parts
    from seoul_biz
)


select
    * exclude (lot_parts, road_parts), -- 전체 필드
    -- 정제한 지번 주소(층, 동/호 수 등 상세 주소 제거): 시·구·동·번지 중 있는 것만 이어 붙임. 하나도 없으면 NULL
    nullif(concat_ws(' ',
        nullif(lot_parts.si, ''),
        nullif(lot_parts.gu, ''),
        nullif(lot_parts.dong, ''),
        nullif(trim(coalesce(nullif(lot_parts.san, ''), lot_parts.san2)), ''),
        nullif(coalesce(nullif(lot_parts.bunji, ''), lot_parts.bunji2), '')
    ), '')
        as normalized_lot_number_address,
    -- 정제한 도로명 주소(층, 동/호 수 등 상세 주소 제거)
    -- 시·구·도로명·[지하/공중]건물번호 중 있는 것만 이어 붙임. 하나도 없으면 NULL
    nullif(concat_ws(' ',
        nullif(road_parts.si, ''),
        nullif(road_parts.gu, ''),
        nullif(road_parts.road, ''),
        nullif(trim(coalesce(nullif(road_parts.ug, ''), road_parts.ug2)), ''),
        nullif(coalesce(nullif(road_parts.no, ''), road_parts.no2), '')
    ), '')
        as normalized_road_name_address,
    -- 좌표계 변환 EPSG:5174 → EPSG:4326. true: x를 경도, y를 위도 순서로 다룬다
    -- 원본 좌표는 base 모델에서 이미 DOUBLE이고 빈 값은 NULL이다. NULL이면 결과도 NULL
    ST_X(ST_Transform(ST_Point(epsg_5174_x, epsg_5174_y), 'EPSG:5174', 'EPSG:4326', true))
        as epsg_4326_x, -- EPSG:4326로 변환한 x 좌표(경도)
    ST_Y(ST_Transform(ST_Point(epsg_5174_x, epsg_5174_y), 'EPSG:5174', 'EPSG:4326', true))
        as epsg_4326_y -- EPSG:4326로 변환한 y 좌표(위도)
from address_parsed

-- base 필드명
-- source(원천), industry(업종), local_government_code(개방자치단체코드), management_number(관리번호),
-- permit_date(인허가일자), business_name(사업장명), business_state_code(영업상태코드), business_state_name(영업상태명),
-- detail_business_state_code(상세영업상태코드), detail_business_state_name(상세영업상태명),
-- permit_cancel_date(인허가취소일자), closure_date(폐업일자), suspension_start_date(휴업시작일자),
-- suspension_end_date(휴업종료일자), reopen_date(재개업일자), business_type_name(업태구분명),
-- lot_number_address(지번주소), road_name_address(도로명주소), epsg_5174_x(좌표정보(X)), epsg_5174_y(좌표정보(Y)),
-- last_modified_at(최종수정일자), data_updated_at(데이터갱신일자)
