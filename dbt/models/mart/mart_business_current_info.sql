with latest_state_change as (
    select
        business_id,
        change_date as latest_change_date,
        business_state_code latest_business_state_code,
    from {{ref('fact_state_change')}}
    qualify(
        row_number() 
        over(
            partition by business_id 
            order by change_date desc, business_state_code desc
            )
        ) = 1
)
select 
    i.business_id as business_id,
    k.local_government_code as local_government_code,
    k.permit_date as permit_date,
    k.management_number as management_number,
    i.industry as industry,
    i.business_name as business_name,
    i.lot_number_address as lot_number_address,
    i.road_name_address as road_name_address,
    i.x as x,
    i.y as y,
    s.business_state_code as business_state_code,
    s.business_state_name as business_state_name,
    case 
        when c.latest_business_state_code in ('01', '02') then ('{{ var("as_of_date", run_started_at.strftime("%Y-%m-%d")) }}'::date - k.permit_date)::integer
        when c.latest_business_state_code in ('03', '04') then (c.latest_change_date - k.permit_date)::integer
    end as survival_days
    -- 영업중(중도절단): 오늘 - 허가일자
    -- 생존기간: 폐업,말소,취소 날짜 - 허가일자
from (
    select 
        business_id,
        start_effective_date,
        end_effective_date,
        industry,
        business_name,
        lot_number_address,
        road_name_address,
        x,
        y
    from {{ref('dim_business_info')}}
    where 
        end_effective_date is null
) as i
inner join {{ref('dim_business_key')}} as k
    using(business_id)
inner join latest_state_change as c
    using(business_id)
inner join {{ref('dim_state')}} as s
    on c.latest_business_state_code = s.business_state_code