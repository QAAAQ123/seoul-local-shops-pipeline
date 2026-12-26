with observed_biz as (
    select 
        md5(
            concat_ws('|', local_government_code, permit_date::varchar, management_number)
        ) as business_id,
        permit_date,
        -- 상태는 바뀌었는데 날짜가 비어 있으면 감지일(최종수정일자)로 대체(docs/domain/3_data_source.md)
        -- 말소(04) 행은 말소일이 대부분 폐업일자에 있어 폐업일자 → 인허가취소일자 → 감지일 순으로 쓰고, 폐업 사건은 만들지 않는다
        case
            when business_state_code = '04' then coalesce(closure_date, permit_cancel_date, last_modified_at::date)
            else permit_cancel_date
        end as permit_cancel_date,
        case
            when business_state_code = '03' then coalesce(closure_date, last_modified_at::date)
            when business_state_code = '04' then null
            else closure_date
        end as closure_date,
        case
            when business_state_code = '02' then coalesce(suspension_start_date, last_modified_at::date)
            else suspension_start_date
        end as suspension_start_date,
        -- 직전 행이 영업(01)이 아니었던 영업 행만 영업 재개로 본다. 직전 행이 없으면 휴업시작일자가 있을 때 휴업이었던 것으로 본다
        case
            when business_state_code = '01'
                and coalesce(
                    lag(business_state_code) over (
                        partition by local_government_code, permit_date, management_number
                        order by last_modified_at
                    ),
                    case when suspension_start_date is not null then '02' end
                ) <> '01'
                then coalesce(reopen_date, last_modified_at::date)
            else reopen_date
        end as reopen_date
    from {{ ref('stg_businesses') }}
    where 
        business_name is not null
        and business_state_code is distinct from '05'
        -- 미분류(05) 행은 관찰 대상에서 제외
),
state_events as (
    -- 행마다 날짜 필드를 상태별 사건으로 펼친다. 초기 CSV는 마지막 상태만 있어 이전 사건을 날짜로 되살린다.
    -- union(distinct)으로 여러 행에 반복된 같은 사건은 하나로 합친다.
    select business_id, permit_date, permit_date as change_date, '01' as business_state_code from observed_biz -- 개업
    union
    select business_id, permit_date, suspension_start_date as change_date, '02' as business_state_code from observed_biz -- 휴업
    union
    select business_id, permit_date, reopen_date as change_date, '01' as business_state_code from observed_biz -- 영업 재개
    union
    select business_id, permit_date, closure_date as change_date, '03' as business_state_code from observed_biz -- 폐업
    union
    select business_id, permit_date, permit_cancel_date as change_date, '04' as business_state_code from observed_biz -- 말소
),
state_events_with_prev as (
    select
        business_id,
        change_date,
        business_state_code,
        lag(business_state_code) over (
            partition by business_id
            -- 상태 전이는 개업(01)→휴업(02)→폐업(03)·말소(04)처럼 코드가 커지는 방향으로 일어난다.
            -- 한계: 영업 재개(02→01)는 코드가 작아지는 방향이라, 같은 날 휴업과 영업 재개가 함께 들어오면 순서가 거꾸로 잡힌다.
            -- 다만, 같은 날 영업->휴업, 휴업->영업이 들어오는 사건은 거의 발생하지 않을 것으로 예상한다.
            order by change_date asc, business_state_code asc
        ) as prev_business_state_code
    from state_events
    where 
        change_date is not null
        and change_date >= permit_date
        -- 인허가일자보다 이른 사건은 원천 오류로 보고 제외
)

select
    e.business_id as business_id,
    e.change_date as change_date,
    e.business_state_code as business_state_code,
    e.prev_business_state_code as prev_business_state_code,
    info.start_effective_date as start_effective_date
from state_events_with_prev as e
left join {{ ref('dim_business_info') }} as info
    on e.business_id = info.business_id
    -- change_date 조건: [start_effective_date, end_effective_date)
    and e.change_date >= info.start_effective_date
    and (info.end_effective_date is null or e.change_date < info.end_effective_date)
-- 직전과 같은 상태(예: 휴업 없이 들어온 재개업)는 상태 변경이 아니다
where e.business_state_code is distinct from e.prev_business_state_code
