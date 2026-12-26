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