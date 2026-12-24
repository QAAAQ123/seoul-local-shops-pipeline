-- Python(src/seoul_shops/geocoding)이 만든 지오코딩 결과를 dbt 모델로 옮긴다. 열 이름·타입은 원천 그대로다.
select
    normalized_lot_number_address,
    normalized_road_name_address,
    epsg_4326_x,
    epsg_4326_y,
    response_code,
    responded_at
from {{ source('geocoding', 'geocoding_results') }}

-- 출력 필드명
-- normalized_lot_number_address(정제한 지번 주소), normalized_road_name_address(정제한 도로명 주소),
-- epsg_4326_x(경도), epsg_4326_y(위도), response_code(SGIS 응답 코드), responded_at(응답 시각)
