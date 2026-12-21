{{ config(materialized='table') }}

-- 좌표가 둘 다 없고 주소가 하나라도 있는 행의 (지번, 도로명) 쌍을 중복 없이 고른다
select distinct
    normalized_lot_number_address,
    normalized_road_name_address
from {{ ref('stg_businesses') }}
where epsg_4326_x is null
    and epsg_4326_y is null
    and (normalized_lot_number_address is not null or normalized_road_name_address is not null)

-- 출력 필드명
-- normalized_lot_number_address(정제한 지번 주소), normalized_road_name_address(정제한 도로명 주소)
