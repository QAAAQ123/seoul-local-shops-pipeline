import json
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
import requests

from seoul_shops.extract.extract_api import extract_api, extract_history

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


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_API_KEY", SECRET)


def test_pages_merged_into_one_array():
    """여러 페이지를 순서대로 받아 하나의 배열로 저장하고, manifest에 행 수·바이트·페이지 수를 기록한다."""
    client = FakeClient()
    pages = [
        page(250, [{"MNG_NO": str(i)} for i in range(100)]),
        page(250, [{"MNG_NO": str(i)} for i in range(100, 200)]),
        page(250, [{"MNG_NO": str(i)} for i in range(200, 250)]),
    ]
    with patch("requests.get", side_effect=pages) as get:
        key = extract_api(client, "pharmacy")
    assert key == KEY
    assert get.call_count == 3
    assert [c.kwargs["params"]["pageNo"] for c in get.call_args_list] == [1, 2, 3]
    rows = json.loads(client.objects[KEY])
    assert [r["MNG_NO"] for r in rows] == [str(i) for i in range(250)]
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
    """/info는 서울 전체 조건(6110000_ALL)만 걸고 날짜 조건 없이 100건씩 JSON으로 요청한다."""
    with patch("requests.get", return_value=page(0, None)) as get:
        extract_api(FakeClient(), "pharmacy")
    params = get.call_args.kwargs["params"]
    assert params["cond[OPN_ATMY_GRP_CD::EQ]"] == "6110000_ALL"
    assert not any("DAT_UPDT_PNT" in k or "BASE_DATE" in k for k in params)
    assert params["numOfRows"] == 100
    assert params["returnType"] == "json"
    assert get.call_args.kwargs["timeout"]
    assert get.call_args.args[0].endswith("/1741000/pharmacies/info")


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


def test_secret_not_in_stored_objects():
    """저장한 데이터·manifest에 API 키가 들어가지 않고, manifest에 조건과 원천 URL을 기록한다."""
    client = FakeClient()
    with patch("requests.get", return_value=page(1, [{"a": 1}])):
        extract_api(client, "pharmacy")
    assert all(SECRET.encode() not in v for v in client.objects.values())
    manifest = json.loads(client.objects[MANIFEST_KEY])
    assert manifest["conditions"] == {"OPN_ATMY_GRP_CD::EQ": "6110000_ALL"}
    assert manifest["source_url"].endswith("/pharmacies/info")


def test_midway_failure_writes_nothing():
    """페이지 수집 중간에 실패하면 아무것도 저장하지 않고 RuntimeError를 낸다."""
    client = FakeClient()
    first = page(250, [{"a": 1}] * 100)
    with (
        patch("requests.get", side_effect=[first, requests.ConnectionError("끊김")]),
        pytest.raises(RuntimeError),
    ):
        extract_api(client, "pharmacy")
    assert client.objects == {}


def test_non_json_response_raises_with_http_status_without_secret():
    """JSON이 아닌 응답이면 HTTP 상태를 담고 키는 노출하지 않는 RuntimeError를 낸다."""
    err = requests.JSONDecodeError("Expecting value", f"<xml>{SECRET}</xml>", 0)
    resp = response(err, status=500)
    with patch("requests.get", return_value=resp), pytest.raises(RuntimeError) as exc:
        extract_api(FakeClient(), "pharmacy")
    assert "응답 형식 오류" in str(exc.value)
    assert "HTTP 500" in str(exc.value)
    assert SECRET not in str(exc.value)
    assert exc.value.__cause__ is None


def test_gateway_error_shows_http_status_and_code():
    """게이트웨이 에러 응답이면 HTTP 상태·사유 코드·에러명을 담은 RuntimeError를 내고 아무것도 저장하지 않는다."""
    gateway = {
        "OpenAPI_ServiceResponse": {
            "cmmMsgHeader": {
                "errMsg": "SERVICE_KEY_IS_NOT_REGISTERED_ERROR",
                "returnAuthMsg": "등록되지 않은 서비스키",
                "returnReasonCode": "30",
            }
        }
    }
    client = FakeClient()
    with (
        patch("requests.get", return_value=response(gateway, status=403)),
        pytest.raises(RuntimeError) as exc,
    ):
        extract_api(client, "pharmacy")
    msg = str(exc.value)
    assert "HTTP 403" in msg
    assert "resultCode=30" in msg
    assert "SERVICE_KEY_IS_NOT_REGISTERED_ERROR" in msg
    assert client.objects == {}


@pytest.mark.parametrize(
    ("code", "name", "desc"),
    [
        (
            "22",
            "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR",
            "일일 호출 허용량을 초과",
        ),
        ("99", "UNKNOWN_ERROR", "알 수 없는 코드"),
    ],
)
def test_api_error_code_message_and_description(code, name, desc):
    """API 결과 코드가 오류면 코드·이름·설명을 담은 RuntimeError를 낸다(모르는 코드 포함)."""
    with (
        patch("requests.get", return_value=page(0, None, code=code)),
        pytest.raises(RuntimeError) as exc,
    ):
        extract_api(FakeClient(), "pharmacy")
    msg = str(exc.value)
    assert "HTTP 200" in msg
    assert f"resultCode={code}" in msg
    assert name in msg
    assert desc in msg


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"response": {"body": {"totalCount": 0}}},
        {"response": {"header": {"resultCode": "0"}}},
    ],
    ids=["no_response", "no_header", "no_body"],
)
def test_malformed_response_raises(data):
    """응답에 response·header·body가 없으면 RuntimeError를 내고 아무것도 저장하지 않는다."""
    client = FakeClient()
    with (
        patch("requests.get", return_value=response(data)),
        pytest.raises(RuntimeError, match="API 오류 응답: pharmacy"),
    ):
        extract_api(client, "pharmacy")
    assert client.objects == {}


def test_missing_api_key_raises(monkeypatch):
    """API 키 환경변수가 없으면 요청하지 않고 RuntimeError를 낸다."""
    monkeypatch.delenv("DATA_GO_KR_API_KEY")
    with patch("requests.get") as get, pytest.raises(RuntimeError):
        extract_api(FakeClient(), "pharmacy")
    get.assert_not_called()
