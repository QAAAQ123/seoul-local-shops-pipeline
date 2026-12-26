select
    nullif(split_part(법정동명, ' ', 2), '') as gu,
    nullif(split_part(법정동명, ' ', 3), '') as dong,
    bool_and(폐지여부 = '폐지') as is_abolished
from {{ source('raw', 'legal_dong') }}
where 법정동코드.starts_with('11')
group by gu, dong
-- 법정동코드, 법정동명, 폐지여부(is_abolished)