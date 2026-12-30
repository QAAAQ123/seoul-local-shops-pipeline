import json
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
import requests

from seoul_shops.extract.extract_api import (
    RETRY_WAITS,
    extract_api,
    extract_history,
)

SECRET = "SECRET-KEY-123"
KEY = "businesses/initial/industry=pharmacy/data.json"
MANIFEST_KEY = "businesses/initial/industry=pharmacy/_manifest.json"
D = date(2026, 12, 12)
HISTORY_KEY = "businesses/incremental/industry=pharmacy/date=2026-12-12/data.json"
HISTORY_MANIFEST_KEY = (
    "businesses/incremental/industry=pharmacy/date=2026-12-12/_manifest.json"
)


class FakeClient:
    """put_object 호출 시점의 본문을 바이트로 저장하는 가짜 S3 클라이언트."""

    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body):  # noqa: N803
        self.objects[Key] = Body if isinstance(Body, bytes) else Body.read()


def page(total, items, code="0"):
    """API 응답 mock을 만든다."""
    body = {"totalCount": total}
    if items is not None:
        body["items"] = {"item": items}
    return response({"response": {"header": {"resultCode": code}, "body": body}})


def response(data, status=200):
    """HTTP 응답 mock을 만든다. data가 예외면 json()이 그 예외를 던진다."""
    resp = MagicMock(status_code=status, ok=status < 400)
    if isinstance(data, Exception):
        resp.json.side_effect = data
    else:
        resp.json.return_value = data
    return resp


ROWS = [{"MNG_NO": str(i)} for i in range(250)]
PAGES = [page(250, ROWS[i : i + 100]) for i in (0, 100, 200)]
NOT_JSON = requests.JSONDecodeError("Expecting value", f"<xml>{SECRET}</xml>", 0)
GATEWAY = {
    "OpenAPI_ServiceResponse": {
        "cmmMsgHeader": {
            "errMsg": "SERVICE_KEY_IS_NOT_REGISTERED_ERROR",
            "returnAuthMsg": "등록되지 않은 서비스키",
            "returnReasonCode": "30",
        }
    }
}


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_API_KEY", SECRET)


@pytest.fixture(autouse=True)
def sleep():
    """재시도 대기를 실제로 기다리지 않게 한다."""
    with patch("time.sleep") as mock:
        yield mock


def test_pages_merged_into_one_array():
    """여러 페이지를 순서대로 받아 하나의 배열로 저장하고, manifest에 행 수·바이트·페이지 수를 기록한다."""
    client = FakeClient()
    with patch("requests.get", side_effect=PAGES) as get:
        key = extract_api(client, "pharmacy")
    assert key == KEY
    assert get.call_count == 3
    assert [c.kwargs["params"]["pageNo"] for c in get.call_args_list] == [1, 2, 3]
    assert json.loads(client.objects[KEY]) == ROWS
    manifest = json.loads(client.objects[MANIFEST_KEY])
    assert manifest["row_count"] == 250
    assert manifest["bytes"] == len(client.objects[KEY])
    assert manifest["pages"] == 3


def test_single_item_dict_becomes_list_and_korean_kept():
    """item이 1건이라 dict로 와도 배열로 저장하고, 한글을 이스케이프 없이 유지한다."""
    client = FakeClient()
    with patch("requests.get", return_value=page(1, {"BPLC_NM": "약국"})):
        extract_api(client, "pharmacy")
    assert "약국" in client.objects[KEY].decode("utf-8")
    assert json.loads(client.objects[KEY]) == [{"BPLC_NM": "약국"}]


def test_info_queries_seoul_all_without_date_condition():
    """/info는 날짜 없이 서울 전체 조건만 걸어 100건씩 JSON으로 요청하고, 조건·URL을 manifest에 키 노출 없이 저장한다."""
    client = FakeClient()
    with patch("requests.get", return_value=page(1, [{"a": 1}])) as get:
        extract_api(client, "pharmacy")
    params = get.call_args.kwargs["params"]
    assert params["cond[OPN_ATMY_GRP_CD::EQ]"] == "6110000_ALL"
    assert not any("DAT_UPDT_PNT" in k or "BASE_DATE" in k for k in params)
    assert params["numOfRows"] == 100
    assert params["returnType"] == "json"
    assert get.call_args.kwargs["timeout"]
    assert get.call_args.args[0].endswith("/1741000/pharmacies/info")
    manifest = json.loads(client.objects[MANIFEST_KEY])
    assert manifest["conditions"] == {"OPN_ATMY_GRP_CD::EQ": "6110000_ALL"}
    assert manifest["source_url"].endswith("/pharmacies/info")
    assert all(SECRET.encode() not in v for v in client.objects.values())


def test_history_queries_collected_date_and_stores_incremental_key():
    """/history는 수집일자 기준 날짜 조건으로 요청하고, 증분 키에 데이터와 manifest를 키 노출 없이 저장한다."""
    client = FakeClient()
    with patch("requests.get", return_value=page(1, [{"MNG_NO": "1"}])) as get:
        key = extract_history(client, "pharmacy", D)
    params = get.call_args.kwargs["params"]
    assert params["cond[BASE_DATE::EQ]"] == "20261213"
    assert params["cond[OPN_ATMY_GRP_CD::EQ]"] == "6110000_ALL"
    assert params["cond[DAT_UPDT_PNT::GTE]"] == "20261212000000"
    assert params["cond[DAT_UPDT_PNT::LT]"] == "20261213000000"
    assert get.call_args.args[0].endswith("/1741000/pharmacies/history")
    assert key == HISTORY_KEY
    assert json.loads(client.objects[HISTORY_KEY]) == [{"MNG_NO": "1"}]
    manifest = json.loads(client.objects[HISTORY_MANIFEST_KEY])
    assert manifest["conditions"]["BASE_DATE::EQ"] == "20261213"
    assert manifest["source_url"].endswith("/pharmacies/history")
    assert all(SECRET.encode() not in v for v in client.objects.values())


@pytest.mark.parametrize(
    "failure",
    [
        requests.ConnectionError("끊김"),
        response({"response": {"header": {"resultCode": "05"}}}, status=503),
        response(NOT_JSON, status=502),
        response({"response": {"header": {"resultCode": "23"}}}, status=429),
    ],
    ids=["connection_error", "service_timeout", "non_json_5xx", "per_second_limit"],
)
def test_retries_only_failed_page(sleep, failure):
    """일시적인 오류가 난 페이지만 다시 요청하고, 이미 받은 페이지는 다시 받지 않는다."""
    client = FakeClient()
    responses = [PAGES[0], failure, failure, *PAGES[1:]]
    with patch("requests.get", side_effect=responses) as get:
        extract_api(client, "pharmacy")
    assert [c.kwargs["params"]["pageNo"] for c in get.call_args_list] == [1, 2, 2, 2, 3]
    assert [c.args[0] for c in sleep.call_args_list] == list(RETRY_WAITS[:2])
    assert json.loads(client.objects[KEY]) == ROWS


@pytest.mark.parametrize(
    ("responses", "message"),
    [
        ([PAGES[0]] + [requests.ConnectionError("끊김")] * 4, "ConnectionError"),
        ([response(NOT_JSON, 500)] * 4, "응답 형식 오류: pharmacy (HTTP 500)"),
        ([response(NOT_JSON, 403)], "응답 형식 오류: pharmacy (HTTP 403)"),
        ([PAGES[0], page(250, None), PAGES[2]], "150/250"),
        (
            [response(GATEWAY, 403)],
            "HTTP 403, resultCode=30, SERVICE_KEY_IS_NOT_REGISTERED_ERROR",
        ),
        (
            [page(0, None, code="22")],
            "HTTP 200, resultCode=22, LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR"
            ") API 서비스의 일일 호출 허용량을 초과",
        ),
        (
            [page(0, None, code="99")],
            "HTTP 200, resultCode=99, UNKNOWN_ERROR) 알 수 없는 코드",
        ),
        ([response({})], "API 오류 응답: pharmacy"),
        (
            [response({"response": {"body": {"totalCount": 0}}})],
            "API 오류 응답: pharmacy",
        ),
        (
            [response({"response": {"header": {"resultCode": "0"}}})],
            "API 오류 응답: pharmacy",
        ),
    ],
    ids=[
        "midway_connection_error",
        "non_json_5xx",
        "non_json_4xx",
        "missing_rows",
        "gateway_error",
        "daily_limit",
        "unknown_code",
        "no_response",
        "no_header",
        "no_body",
    ],
)
def test_failure_raises_and_writes_nothing(responses, message):
    """실패하면 정해진 횟수만 요청하고, 키 노출 없이 원인을 담은 RuntimeError를 내며, 아무것도 저장하지 않는다."""
    client = FakeClient()
    with (
        patch("requests.get", side_effect=responses) as get,
        pytest.raises(RuntimeError) as exc,
    ):
        extract_api(client, "pharmacy")
    assert get.call_count == len(responses)
    assert message in str(exc.value)
    assert SECRET not in str(exc.value)
    assert exc.value.__cause__ is None
    assert client.objects == {}


def test_missing_api_key_raises(monkeypatch):
    """API 키 환경변수가 없으면 요청하지 않고 RuntimeError를 낸다."""
    monkeypatch.delenv("DATA_GO_KR_API_KEY")
    with patch("requests.get") as get, pytest.raises(RuntimeError):
        extract_api(FakeClient(), "pharmacy")
    get.assert_not_called()


def test_v2_industry_uses_new_url():
    """새 URL을 쓰는 업종은 /info와 /history 모두 경로와 엔드포인트에 _v2를 붙여 요청한다."""
    with patch("requests.get", return_value=page(1, [{"a": 1}])) as get:
        extract_api(FakeClient(), "clinic")
        extract_history(FakeClient(), "clinic", D)
    assert [c.args[0].split("/1741000/")[1] for c in get.call_args_list] == [
        "clinics_v2/info_v2",
        "clinics_v2/history_v2",
    ]
