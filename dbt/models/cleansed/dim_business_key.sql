select 
    md5(
        concat_ws('|', local_government_code, permit_date::varchar, management_number)
    ) as business_id,
    local_government_code, 
    permit_date, 
    management_number
from (
    select distinct local_government_code, permit_date, management_number
    from {{ ref('stg_businesses') }}
    where 
        business_name is not null
        and business_state_code is distinct from '05'
)