select
    c.business_id,
    c.change_date,
    c.business_state_code,
    s.business_state_name,
    case
        when c.business_state_code = '01' and c.prev_business_state_code is null then '개업'
        when c.business_state_code = '01' then '영업 재개'
        else s.business_state_name
    end as change_event_name
from {{ref('fact_state_change')}} as c
inner join {{ref('dim_state')}} as s 
    using(business_state_code)