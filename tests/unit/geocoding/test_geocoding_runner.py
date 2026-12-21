import duckdb
import pytest

from seoul_shops.geocoding.runner import run_geocoding

OK = (127.0, 37.5, "0")
FAIL = (None, None, "-200")


class FakeClient:
    """주소 → 정해진 결과를 돌려주는 가짜 SGISClient. 요청한 주소를 기록한다."""

    def __init__(self, results=None, raise_after=None):
        """가짜 client를 만든다.

        Args:
            results: 주소 → (x, y, response_code). 없는 주소는 OK.
            raise_after: 이 횟수만큼 응답한 뒤의 요청에서 RuntimeError를 낸다.
        """
        self.results = results or {}
        self.raise_after = raise_after
        self.calls = []

    def geocode(self, address):
        """기록 후 정해진 결과를 돌려준다."""
        if len(self.calls) == self.raise_after:
            raise RuntimeError("토큰 발급 실패")
        self.calls.append(address)
        return self.results.get(address, OK)


def make_con(pairs):
    """(지번, 도로명) 쌍으로 stg_geocoding_requests를 만든 메모리 DB를 돌려준다."""
    con = duckdb.connect()
    con.execute(
        "create table stg_geocoding_requests "
        "(normalized_lot_number_address varchar, normalized_road_name_address varchar)"
    )
    for pair in pairs:
        con.execute("insert into stg_geocoding_requests values (?, ?)", pair)
    return con


def results(con):
    """geocoding_results를 응답 시각 없이 정렬해 돌려준다."""
    return con.execute(
        "select normalized_lot_number_address, normalized_road_name_address, "
        "epsg_4326_x, epsg_4326_y, response_code from geocoding_results order by all"
    ).fetchall()


def test_creates_table_with_schema():
    """결과 테이블이 없으면 6개 열(이름·타입)로 만들고, 요청 주소가 없으면 0을 돌려준다."""
    con = make_con([])
    assert run_geocoding(con, FakeClient()) == 0
    cols = con.execute("describe geocoding_results").fetchall()
    assert [(c[0], c[1]) for c in cols] == [
        ("normalized_lot_number_address", "VARCHAR"),
        ("normalized_road_name_address", "VARCHAR"),
        ("epsg_4326_x", "DOUBLE"),
        ("epsg_4326_y", "DOUBLE"),
        ("response_code", "VARCHAR"),
        ("responded_at", "TIMESTAMP"),
    ]


def test_keeps_existing_rows_and_skips_done_pairs():
    """기존 결과 행은 유지하고, 결과가 있는 주소 쌍(실패·NULL 주소 포함)은 다시 요청하지 않는다."""
    con = make_con(
        [("지번1", "도로1"), ("지번2", None), (None, "도로3"), ("지번4", None)]
    )
    con.execute(
        "create table geocoding_results (normalized_lot_number_address varchar, "
        "normalized_road_name_address varchar, epsg_4326_x double, epsg_4326_y double, "
        "response_code varchar, responded_at timestamp)"
    )
    con.execute(
        "insert into geocoding_results values "
        "('지번1', '도로1', null, null, '-200', now()), "
        "('지번2', null, 1, 2, '0', now()), "
        "(null, '도로3', null, null, 'timeout', now())"
    )
    client = FakeClient()
    assert run_geocoding(con, client) == 1
    assert client.calls == ["지번4"]
    assert len(results(con)) == 4


def test_road_success_skips_lot():
    """도로명주소가 성공하면 지번주소는 요청하지 않고 도로명 결과를 저장한다."""
    con = make_con([("지번", "도로")])
    client = FakeClient()
    run_geocoding(con, client)
    assert client.calls == ["도로"]
    assert results(con) == [("지번", "도로", 127.0, 37.5, "0")]


def test_road_failure_falls_back_to_lot():
    """도로명주소가 실패하면 지번주소로 요청하고 지번 결과를 저장한다."""
    con = make_con([("지번", "도로")])
    client = FakeClient({"도로": FAIL, "지번": (126.9, 37.4, "0")})
    run_geocoding(con, client)
    assert client.calls == ["도로", "지번"]
    assert results(con) == [("지번", "도로", 126.9, 37.4, "0")]


def test_both_fail_stores_lot_result():
    """도로명이 영구 실패하고 지번도 실패하면 마지막 응답(지번)의 실패 코드를 저장한다."""
    con = make_con([("지번", "도로")])
    client = FakeClient({"도로": FAIL, "지번": (None, None, "-100")})
    run_geocoding(con, client)
    assert results(con) == [("지번", "도로", None, None, "-100")]


def test_road_transient_and_lot_fail_not_saved():
    """도로명이 일시적 실패이고 지번이 실패하면 저장하지 않아 다음 실행에서 쌍 전체를 다시 요청한다."""
    con = make_con([("지번", "도로")])
    client = FakeClient({"도로": (None, None, "timeout"), "지번": FAIL})
    assert run_geocoding(con, client) == 0
    assert results(con) == []
    retry = FakeClient()
    run_geocoding(con, retry)
    assert retry.calls == ["도로"]


def test_road_transient_and_lot_success_saved():
    """도로명이 일시적 실패여도 지번이 성공하면 지번 결과를 저장한다."""
    con = make_con([("지번", "도로")])
    client = FakeClient({"도로": (None, None, "timeout"), "지번": (126.9, 37.4, "0")})
    run_geocoding(con, client)
    assert results(con) == [("지번", "도로", 126.9, 37.4, "0")]


def test_no_road_requests_lot_only():
    """도로명주소가 없으면 지번주소만 요청한다."""
    con = make_con([("지번", None)])
    client = FakeClient()
    run_geocoding(con, client)
    assert client.calls == ["지번"]
    assert results(con) == [("지번", None, 127.0, 37.5, "0")]


def test_no_lot_stores_road_failure():
    """지번주소가 없으면 도로명 실패 결과를 그대로 저장한다."""
    con = make_con([(None, "도로")])
    client = FakeClient({"도로": FAIL})
    run_geocoding(con, client)
    assert client.calls == ["도로"]
    assert results(con) == [(None, "도로", None, None, "-200")]


def test_saves_in_batches():
    """batch_size보다 주소가 많으면 여러 번 나눠 모두 저장하고 저장 건수를 돌려준다."""
    con = make_con([(f"지번{i}", None) for i in range(5)])
    assert run_geocoding(con, FakeClient(), batch_size=2) == 5
    assert len(results(con)) == 5


def test_saves_before_exception_and_reraises():
    """처리 중 예외가 나면 그 전까지의 결과를 저장한 뒤 예외를 전파한다."""
    con = make_con([(f"지번{i}", None) for i in range(5)])
    client = FakeClient(raise_after=3)
    with pytest.raises(RuntimeError):
        run_geocoding(con, client, batch_size=2)
    assert sorted(r[0] for r in results(con)) == sorted(client.calls)
    assert len(client.calls) == 3


def test_idempotent():
    """두 번 실행하면 두 번째는 요청 없이 0을 돌려주고 결과 테이블이 바뀌지 않는다."""
    con = make_con([("지번", "도로"), ("지번2", None), (None, "도로3")])
    assert run_geocoding(con, FakeClient()) == 3
    before = con.execute("select * from geocoding_results order by all").fetchall()
    client = FakeClient()
    assert run_geocoding(con, client) == 0
    assert client.calls == []
    assert (
        con.execute("select * from geocoding_results order by all").fetchall() == before
    )


@pytest.mark.parametrize(
    "code", ["timeout", "server error", "unexpected error", "-401"]
)
def test_transient_failure_not_saved_and_retried_next_run(code):
    """일시적 실패(timeout, 서버 에러, 기타 에러, 토큰 오류)는 저장하지 않아 다음 실행에서 다시 요청한다."""
    con = make_con([("지번", None), ("지번2", None)])
    client = FakeClient({"지번": (None, None, code)})
    assert run_geocoding(con, client) == 1
    assert results(con) == [("지번2", None, 127.0, 37.5, "0")]
    retry = FakeClient()
    assert run_geocoding(con, retry) == 1
    assert retry.calls == ["지번"]
