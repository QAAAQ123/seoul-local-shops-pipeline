"""좌표 없는 주소를 SGIS로 지오코딩해 geocoding_results에 누적 저장한다."""

from datetime import datetime

import duckdb

from seoul_shops.geocoding.sgis_client import SGISClient

# 일시적 실패: 저장하지 않아 다음 실행에서 다시 요청한다
TRANSIENT_CODES = {"timeout", "server error", "unexpected error", "-401"}


def _geocode_pair(
    client: SGISClient, lot: str | None, road: str | None
) -> tuple[float | None, float | None, str, datetime]:
    """도로명을 먼저 요청하고, 실패하거나 없으면 지번을 요청한다.

    Args:
        client: SGIS 클라이언트.
        lot: 정규화 지번주소.
        road: 정규화 도로명주소.

    Returns:
        마지막으로 받은 (x, y, response_code)와 그 응답 시각. 도로명이 일시적
        실패이고 지번도 실패하면 다음 실행에서 다시 요청하도록 도로명 결과.
    """
    road_result = None
    if road is not None:
        road_result = (*client.geocode(road), datetime.now())
        if lot is None or road_result[2] == "0":
            return road_result
    lot_result = (*client.geocode(lot), datetime.now())
    if lot_result[2] != "0" and road_result and road_result[2] in TRANSIENT_CODES:
        return road_result
    return lot_result


def _save(con: duckdb.DuckDBPyConnection, results: list[tuple]) -> None:
    """결과 행 목록을 열별 리스트로 바꿔 쿼리 1번으로 저장한다.

    Args:
        con: DuckDB 연결.
        results: (지번, 도로명, x, y, response_code, responded_at) 행 목록.
    """
    if not results:
        return
    cols = [list(c) for c in zip(*results)]
    con.execute(
        """
        insert into geocoding_results
        select unnest(?), unnest(?), unnest(?), unnest(?), unnest(?), unnest(?)
        """,
        cols,
    )


def run_geocoding(
    con: duckdb.DuckDBPyConnection, client: SGISClient, batch_size: int = 5000
) -> int:
    """geocoding_results에 없는 요청 주소 쌍을 지오코딩해 누적 저장한다.

    결과가 있는 주소 쌍은 성공·실패와 관계없이 다시 요청하지 않는다.
    일시적 실패(TRANSIENT_CODES)는 저장하지 않아 다음 실행에서 다시 요청한다.
    예외가 나면 그 전까지의 결과를 저장한 뒤 예외를 그대로 전파한다.

    Args:
        con: stg_geocoding_requests가 있는 DuckDB 연결.
        client: SGIS 클라이언트.
        batch_size: 한 번에 저장할 결과 수.

    Returns:
        처리(저장)한 주소 쌍 수.
    """
    con.execute(
        """
        create table if not exists geocoding_results (
            normalized_lot_number_address varchar,
            normalized_road_name_address varchar,
            epsg_4326_x double,
            epsg_4326_y double,
            response_code varchar,
            responded_at timestamp
        )
        """
    )
    pairs = con.execute(
        """
        select r.normalized_lot_number_address, r.normalized_road_name_address
        from stg_geocoding_requests r
        where not exists (
            select 1 from geocoding_results g
            where g.normalized_lot_number_address is not distinct from r.normalized_lot_number_address
                and g.normalized_road_name_address is not distinct from r.normalized_road_name_address
        )
        """
    ).fetchall()
    results = []
    saved = 0
    try:
        for lot, road in pairs:
            result = _geocode_pair(client, lot, road)
            if result[2] in TRANSIENT_CODES:
                continue
            results.append((lot, road, *result))
            if len(results) >= batch_size:
                _save(con, results)
                saved += len(results)
                results = []
    finally:
        _save(con, results)
        saved += len(results)
    return saved
